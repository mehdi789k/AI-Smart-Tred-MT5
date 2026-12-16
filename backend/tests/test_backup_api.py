from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from app.api.routes import backup as backup_route
from app.core.config import Settings
from app.main import app
from fastapi.testclient import TestClient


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
        environment="dev",
    )
    monkeypatch.setattr(backup_route, "get_settings", lambda: settings)

    with TestClient(app) as test_client:
        yield test_client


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