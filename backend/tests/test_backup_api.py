from __future__ import annotations

import base64
import sqlite3
from pathlib import Path

import pytest
from app.api.routes import backup as backup_route
from app.core.config import Settings
from app.core.db import get_db
from app.main import app
from app.models import Base
from app.services.auth import create_user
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
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    source = tmp_path / "source.sqlite"
    conn = sqlite3.connect(source)
    conn.execute("CREATE TABLE t (id INTEGER PRIMARY KEY, value TEXT)")
    conn.execute("INSERT INTO t (value) VALUES ('keep')")
    conn.commit()
    conn.close()

    settings = Settings(
        database_url=f"sqlite:///{source}",
        backup_dir=tmp_path / "backups",
        backup_offsite_dir=tmp_path / "offsite",
        backup_encryption_key_env="AI_SMART_TEST_BACKUP_KEY",
        environment="dev",
    )
    monkeypatch.setenv(
        "AI_SMART_TEST_BACKUP_KEY",
        base64.urlsafe_b64encode(b"0" * 32).decode("ascii"),
    )
    monkeypatch.setattr(backup_route, "get_settings", lambda: settings)

    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    db = TestingSession()
    try:
        create_user(db, username="desk", password="correct horse")
    finally:
        db.close()

    previous = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = _override_get_db
    try:
        with TestClient(app) as test_client:
            login = test_client.post(
                "/api/auth/login",
                json={"username": "desk", "password": "correct horse"},
            )
            assert login.status_code == 200
            test_client.headers["Authorization"] = f"Bearer {login.json()['token']}"
            yield test_client
    finally:
        if previous is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous


def test_backup_list_and_staging_restore(client: TestClient, tmp_path: Path) -> None:
    created = client.post("/api/backup")
    assert created.status_code == 200
    backup = created.json()
    assert backup["sha256"] and backup["size_bytes"] > 0
    assert (tmp_path / "backups" / backup["file"]).exists()

    listed = client.get("/api/backups")
    assert listed.status_code == 200
    assert any(item["id"] == backup["id"] for item in listed.json())

    restored = client.post("/api/restore", json={"backup_id": backup["id"]})
    assert restored.status_code == 200
    body = restored.json()
    assert body["warning"] == "staging_only"
    staging = Path(body["staging_path"])
    assert staging.exists()
    conn = sqlite3.connect(staging)
    try:
        assert conn.execute("SELECT value FROM t").fetchone() == ("keep",)
    finally:
        conn.close()


def test_restore_blocked_in_production(
    client: TestClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    created = client.post("/api/backup")
    backup_id = created.json()["id"]
    settings = Settings(
        database_url=f"sqlite:///{tmp_path / 'source.sqlite'}",
        backup_dir=tmp_path / "backups",
        environment="production",
    )
    monkeypatch.setattr(backup_route, "get_settings", lambda: settings)
    response = client.post("/api/restore", json={"backup_id": backup_id})
    assert response.status_code == 403


def test_restore_unknown_backup(client: TestClient) -> None:
    response = client.post("/api/restore", json={"backup_id": "missing"})
    assert response.status_code == 404


def test_offsite_create_list_and_staging_restore(
    client: TestClient,
    tmp_path: Path,
) -> None:
    created = client.post("/api/backup")
    assert created.status_code == 200
    backup = created.json()
    archived = client.post("/api/backup/offsite", json={"backup_id": backup["id"]})
    assert archived.status_code == 200
    manifest = archived.json()
    assert manifest["id"] == backup["id"]
    assert manifest["encrypted"] is True
    assert manifest["offsite"] is True
    assert manifest["sha256"] != backup["sha256"]
    assert manifest["plaintext_sha256"] == backup["sha256"]

    listed = client.get("/api/backups/offsite")
    assert listed.status_code == 200
    assert any(item["id"] == backup["id"] for item in listed.json())

    restored = client.post("/api/restore/offsite", json={"backup_id": backup["id"]})
    assert restored.status_code == 200
    body = restored.json()
    assert body["warning"] == "staging_only"
    staging = Path(body["staging_path"])
    assert staging.exists()
    conn = sqlite3.connect(staging)
    try:
        assert conn.execute("SELECT value FROM t").fetchone() == ("keep",)
    finally:
        conn.close()


def test_offsite_restore_blocked_in_production(
    client: TestClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    created = client.post("/api/backup")
    assert created.status_code == 200
    backup_id = created.json()["id"]
    archived = client.post("/api/backup/offsite", json={"backup_id": backup_id})
    assert archived.status_code == 200

    settings = Settings(
        database_url=f"sqlite:///{tmp_path / 'source.sqlite'}",
        backup_dir=tmp_path / "backups",
        backup_offsite_dir=tmp_path / "offsite",
        backup_encryption_key_env="AI_SMART_TEST_BACKUP_KEY",
        environment="production",
    )
    monkeypatch.setenv(
        "AI_SMART_TEST_BACKUP_KEY",
        base64.urlsafe_b64encode(b"0" * 32).decode("ascii"),
    )
    monkeypatch.setattr(backup_route, "get_settings", lambda: settings)
    response = client.post("/api/restore/offsite", json={"backup_id": backup_id})
    assert response.status_code == 403


def test_offsite_restore_unknown_backup(client: TestClient) -> None:
    response = client.post("/api/restore/offsite", json={"backup_id": "missing"})
    assert response.status_code == 404


def test_offsite_requires_auth(client: TestClient) -> None:
    client.headers.pop("Authorization")
    assert client.get("/api/backups/offsite").status_code == 401
    assert client.post("/api/backup/offsite", json={}).status_code == 401
    assert client.post("/api/restore/offsite", json={"backup_id": "x"}).status_code == 401


def test_backup_requires_auth(client: TestClient) -> None:
    client.headers.pop("Authorization")
    assert client.get("/api/backups").status_code == 401
    assert client.post("/api/backup").status_code == 401
    assert client.post("/api/restore", json={"backup_id": "x"}).status_code == 401