from __future__ import annotations

import json
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path

import app.services.backup as backup_service
import pytest
from app.api.routes import backup as backup_route
from app.core.config import Settings
from app.core.db import get_db
from app.main import app
from app.models import Base
from app.services.auth import create_user
from app.services.backup import (
    BackupManifest,
    create_database_backup,
    prune_backups,
)
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def _override_get_db():
    db = TestingSession()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture()
def pg_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    db = TestingSession()
    try:
        create_user(db, username="desk", password="correct horse")
    finally:
        db.close()

    settings = Settings(
        database_url=(
            "postgresql+psycopg://user:secret@localhost:5432/ai_smart_trading"
        ),
        backup_dir=tmp_path / "backups",
        environment="dev",
        backup_retention_days=14,
        backup_staging_database="ai_smart_trading_restore_test",
    )
    monkeypatch.setattr(backup_route, "get_settings", lambda: settings)

    def fake_run(cmd, env=None):
        if cmd and cmd[0] == "pg_dump":
            target = Path(cmd[cmd.index("--file") + 1])
            target.write_bytes(b"fake pg dump")
            return subprocess.CompletedProcess(cmd, 0, "", "")
        if cmd and cmd[0] == "pg_restore":
            return subprocess.CompletedProcess(cmd, 0, "", "")
        raise AssertionError(cmd)

    monkeypatch.setattr(backup_service, "_run_command", fake_run)
    monkeypatch.setattr(backup_service, "_pg_scalar", lambda url, query: 3)
    monkeypatch.setattr(
        backup_service, "_create_staging_database", lambda url, name: None
    )
    monkeypatch.setattr(
        backup_service, "_validate_staging", lambda url, expected: 3
    )

    previous = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = _override_get_db
    try:
        with TestClient(app) as client:
            login = client.post(
                "/api/auth/login",
                json={"username": "desk", "password": "correct horse"},
            )
            assert login.status_code == 200
            client.headers["Authorization"] = f"Bearer {login.json()['token']}"
            yield client
    finally:
        if previous is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous


def test_postgres_backup_list_staging_restore_checksum(
    pg_client: TestClient, tmp_path: Path
) -> None:
    created = pg_client.post("/api/backup")
    assert created.status_code == 200
    body = created.json()
    assert body["engine"] == "postgresql"
    assert body["file"].endswith(".dump")
    assert body["table_count"] == 3
    assert "secret" not in body["source"]
    assert (tmp_path / "backups" / body["file"]).exists()

    listed = pg_client.get("/api/backups")
    assert listed.status_code == 200
    assert any(item["id"] == body["id"] for item in listed.json())

    restored = pg_client.post("/api/restore", json={"backup_id": body["id"]})
    assert restored.status_code == 200
    payload = restored.json()
    assert payload["warning"] == "staging_only"
    assert payload["staging_path"] == "ai_smart_trading_restore_test"

    dump = tmp_path / "backups" / body["file"]
    dump.write_bytes(b"tampered")
    bad = pg_client.post("/api/restore", json={"backup_id": body["id"]})
    assert bad.status_code == 422
    assert bad.json()["detail"] == "checksum_mismatch"


def test_postgres_restore_missing_file(pg_client: TestClient, tmp_path: Path) -> None:
    created = pg_client.post("/api/backup")
    assert created.status_code == 200
    backup_id = created.json()["id"]
    (tmp_path / "backups" / created.json()["file"]).unlink()
    response = pg_client.post("/api/restore", json={"backup_id": backup_id})
    assert response.status_code == 404
    assert response.json()["detail"] in {
        "backup_not_found",
        "backup_file_not_found",
    }


def test_postgres_restore_blocked_in_production(
    pg_client: TestClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    created = pg_client.post("/api/backup")
    assert created.status_code == 200
    backup_id = created.json()["id"]
    production = Settings(
        database_url=(
            "postgresql+psycopg://user:secret@localhost:5432/ai_smart_trading"
        ),
        backup_dir=tmp_path / "backups",
        environment="production",
        backup_retention_days=14,
        backup_staging_database="ai_smart_trading_restore_test",
    )
    monkeypatch.setattr(backup_route, "get_settings", lambda: production)
    response = pg_client.post("/api/restore", json={"backup_id": backup_id})
    assert response.status_code == 403


def test_retention_prunes_old_backup(tmp_path: Path) -> None:
    source = tmp_path / "source.sqlite"
    import sqlite3

    conn = sqlite3.connect(source)
    conn.execute("CREATE TABLE t (id INTEGER PRIMARY KEY, value TEXT)")
    conn.execute("INSERT INTO t (value) VALUES ('keep')")
    conn.commit()
    conn.close()

    settings = Settings(
        database_url=f"sqlite:///{source}",
        backup_dir=tmp_path / "backups",
        environment="dev",
        backup_retention_days=14,
    )
    backup = create_database_backup(settings, tmp_path / "backups")
    old = BackupManifest(
        id="old",
        created_at=(datetime.now(UTC) - timedelta(days=30)).isoformat(),
        source="old",
        file="old.sqlite",
        sha256="0" * 64,
        size_bytes=1,
        engine="sqlite",
        retention_days=14,
    )
    (tmp_path / "backups" / "old.sqlite").write_bytes(b"old")
    (tmp_path / "backups" / "manifest-old.json").write_text(
        json.dumps(
            {
                "id": "old",
                "created_at": old.created_at,
                "source": "old",
                "file": "old.sqlite",
                "sha256": "0" * 64,
                "size_bytes": 1,
                "engine": "sqlite",
                "retention_days": 14,
            }
        ),
        encoding="utf-8",
    )

    removed = prune_backups(tmp_path / "backups", 14, keep_ids={backup.id})
    assert "old" in removed
    assert backup.id not in removed
    assert (tmp_path / "backups" / f"{backup.id}.sqlite").exists()
    assert not (tmp_path / "backups" / "old.sqlite").exists()
    assert not (tmp_path / "backups" / "manifest-old.json").exists()


def test_unsupported_database_engine_422(
    pg_client: TestClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = Settings(
        database_url="mysql://user:pass@localhost:3306/ai_smart_trading",
        backup_dir=tmp_path / "backups",
        environment="dev",
        backup_retention_days=14,
    )
    monkeypatch.setattr(backup_route, "get_settings", lambda: settings)
    response = pg_client.post("/api/backup")
    assert response.status_code == 422
    assert response.json()["detail"] == "unsupported_database_engine"