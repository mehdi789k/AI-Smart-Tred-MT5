from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from app.api.routes import ops as ops_route
from app.core.config import Settings
from app.core.db import get_db
from app.main import app
from app.models import ApiError, Base, DataSyncState, Symbol, WorkerRun
from app.services import ops as ops_service
from app.services.auth import create_user
from app.services.backup import BackupManifest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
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


def _seed_baseline(db, settings: Settings) -> None:
    now = datetime.now(UTC)
    symbol = Symbol(mt5_symbol="XAUUSD_l", display_name="XAUUSD_l", is_whitelist=True)
    db.add(symbol)
    db.commit()
    db.add(
        DataSyncState(
            symbol_id=symbol.id,
            timeframe="H1",
            last_success_at=now - timedelta(minutes=5),
            last_utc=now - timedelta(minutes=5),
            bars_fetched=10,
            status="ok",
            error=None,
        )
    )
    db.add(
        WorkerRun(
            lock_key="paper-runtime",
            owner="test-owner",
            started_at=now - timedelta(minutes=10),
            finished_at=now - timedelta(minutes=5),
            status="ok",
            exit_code=0,
            equity=10_000.0,
            strategies=1,
            signals=1,
            filled=1,
            rejected=0,
            skipped=0,
            errors=0,
            interval_seconds=60,
            mt5_ready=True,
            sync_error=None,
            details={"report": []},
        )
    )
    db.commit()
    backup_dir = settings.backup_dir
    backup_dir.mkdir(parents=True, exist_ok=True)
    _write_manifest(
        backup_dir,
        "baseline",
        age_hours=0,
    )


def _write_manifest(directory: Path, backup_id: str, *, age_hours: float) -> None:
    created = (datetime.now(UTC) - timedelta(hours=age_hours)).isoformat()
    backup_file = directory / f"{backup_id}.sqlite"
    backup_file.write_bytes(b"dummy")
    manifest = BackupManifest(
        id=backup_id,
        created_at=created,
        source="sqlite",
        file=backup_file.name,
        sha256="0" * 64,
        size_bytes=1,
        engine="sqlite",
        retention_days=14,
    )
    (directory / f"manifest-{backup_id}.json").write_text(
        json.dumps(
            {
                "id": manifest.id,
                "created_at": manifest.created_at,
                "source": manifest.source,
                "file": manifest.file,
                "sha256": manifest.sha256,
                "size_bytes": manifest.size_bytes,
                "engine": manifest.engine,
                "retention_days": manifest.retention_days,
            }
        ),
        encoding="utf-8",
    )


def _seed_data(db, symbol: str, timeframe: str, minutes_ago: float, status: str = "ok") -> None:
    now = datetime.now(UTC)
    row = db.scalar(select(Symbol).where(Symbol.mt5_symbol == symbol))
    if row is None:
        row = Symbol(mt5_symbol=symbol, display_name=symbol, is_whitelist=True)
        db.add(row)
        db.commit()
    db.add(
        DataSyncState(
            symbol_id=row.id,
            timeframe=timeframe,
            last_success_at=now - timedelta(minutes=minutes_ago),
            last_utc=now - timedelta(minutes=minutes_ago),
            bars_fetched=10,
            status=status,
            error=None,
        )
    )
    db.commit()


@pytest.fixture()
def ops_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    db = TestingSession()
    try:
        create_user(db, username="desk", password="correct horse")
    finally:
        db.close()

    global _SETTINGS
    _SETTINGS = Settings(
        database_url="sqlite://",
        backup_dir=tmp_path / "backups",
        environment="dev",
        log_dir=tmp_path / "logs",
        log_json=False,
        backup_retention_days=14,
        backup_staging_database="ai_smart_trading_restore_test",
    )
    monkeypatch.setattr(ops_route, "get_settings", lambda: _SETTINGS)
    monkeypatch.setattr(ops_service, "_terminal_running", lambda: True)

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
            with TestingSession() as db:
                _seed_baseline(db, _SETTINGS)
            yield client, _SETTINGS, TestingSession
    finally:
        if previous is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous


def test_ops_status_baseline(ops_client) -> None:
    client, settings, session = ops_client
    response = client.get("/api/ops/status")
    assert response.status_code == 200
    payload = response.json()

    assert payload["worker"]["status"] == "ok"
    assert payload["worker"]["filled"] == 1
    assert payload["worker"]["stale"] is False
    assert payload["worker"]["next_run_at"] is not None
    assert payload["backup"]["count"] == 1
    assert payload["backup"]["ok"] is True
    assert payload["api_errors"]["last_hour"] == 0
    assert payload["mt5_terminal"]["running"] is True
    assert any(
        row["symbol"] == "XAUUSD_l" and row["timeframe"] == "H1" and not row["stale"]
        for row in payload["data"]
    )
    assert payload["disk"]["total_bytes"] > 0
    assert settings.backup_retention_days == 14


def test_ops_alerts_data_stale_api_errors_terminal(
    ops_client, monkeypatch: pytest.MonkeyPatch
) -> None:
    client, _settings, session = ops_client
    now = datetime.now(UTC)
    with session() as db:
        _seed_data(db, "OLD", "H1", 3 * 24 * 60)
        db.add_all(
            [
                ApiError(
                    method="GET",
                    path="/api/ops/status",
                    status=500,
                    correlation_id="recent-1",
                    created_at=now - timedelta(minutes=5),
                ),
                ApiError(
                    method="GET",
                    path="/api/ops/status",
                    status=503,
                    correlation_id="recent-2",
                    created_at=now - timedelta(minutes=10),
                ),
                ApiError(
                    method="GET",
                    path="/api/ops/status",
                    status=500,
                    correlation_id="old",
                    created_at=now - timedelta(hours=2),
                ),
            ]
        )
        db.commit()
    monkeypatch.setattr(ops_service, "_terminal_running", lambda: False)

    payload = client.get("/api/ops/status").json()
    codes = [alert["code"] for alert in payload["alerts"]]
    assert "data_stale" in codes
    assert "api_errors" in codes
    assert "mt5_terminal_stopped" in codes
    old = next(row for row in payload["data"] if row["symbol"] == "OLD")
    assert old["stale"] is True
    assert old["age_seconds"] is not None and old["age_seconds"] > 100000
    assert payload["api_errors"]["last_hour"] == 2
    assert payload["api_errors"]["total"] == 3
    assert payload["mt5_terminal"]["running"] is False


def test_ops_worker_stale_and_disk_high(
    ops_client, monkeypatch: pytest.MonkeyPatch
) -> None:
    client, _settings, session = ops_client
    now = datetime.now(UTC)
    with session() as db:
        run = db.scalar(
            select(WorkerRun).order_by(WorkerRun.started_at.desc()).limit(1)
        )
        assert run is not None
        run.finished_at = now - timedelta(hours=2)
        db.commit()
    monkeypatch.setattr(
        ops_service,
        "_disk_usage",
        lambda path: (
            1_000_000_000_000,
            100_000_000_000,
            900_000_000_000,
        ),
    )

    payload = client.get("/api/ops/status").json()
    codes = [alert["code"] for alert in payload["alerts"]]
    assert "worker_stale" in codes
    assert "disk_high" in codes
    assert payload["worker"]["stale"] is True
    assert payload["worker"]["next_run_at"] is None
    assert payload["disk"]["used_percent"] == 90.0
    assert payload["disk"]["ok"] is False


def test_ops_missing_backup_and_never_run(
    ops_client, monkeypatch: pytest.MonkeyPatch
) -> None:
    client, settings, session = ops_client
    with session() as db:
        db.query(WorkerRun).delete()
        db.commit()
    for path in settings.backup_dir.iterdir():
        path.unlink()

    payload = client.get("/api/ops/status").json()
    codes = [alert["code"] for alert in payload["alerts"]]
    assert "backup_missing" in codes
    assert "worker_never_run" in codes
    assert payload["worker"] is None
    assert payload["backup"]["count"] == 0
    assert payload["backup"]["ok"] is False