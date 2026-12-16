from __future__ import annotations

from pathlib import Path

import pytest
from app.api.routes import backtests as backtests_router
from app.api.routes import backup as backup_router
from app.api.routes import scoring as scoring_router
from app.api.routes import strategies as strategies_router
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
TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def _override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture()
def client(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    db = TestingSessionLocal()
    try:
        create_user(db, username="desk", password="correct horse")
    finally:
        db.close()

    previous_auth = app.dependency_overrides.get(get_db)
    previous_scoring = app.dependency_overrides.get(scoring_router.get_scoring_db)
    previous_strategies = app.dependency_overrides.get(strategies_router.get_db)
    previous_backtests = app.dependency_overrides.get(backtests_router.get_backtest_db)
    previous_export = app.dependency_overrides.get(backtests_router.get_export_db)
    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[scoring_router.get_scoring_db] = _override_get_db
    app.dependency_overrides[strategies_router.get_db] = _override_get_db
    app.dependency_overrides[backtests_router.get_backtest_db] = _override_get_db
    app.dependency_overrides[backtests_router.get_export_db] = _override_get_db
    monkeypatch.setattr(
        backup_router,
        "get_settings",
        lambda: Settings(
            database_url="sqlite://",
            backup_dir=tmp_path / "backups",
            environment="dev",
            backup_retention_days=14,
            backup_staging_database="ai_smart_trading_restore_test",
        ),
    )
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
        if previous_auth is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous_auth
        if previous_scoring is None:
            app.dependency_overrides.pop(scoring_router.get_scoring_db, None)
        else:
            app.dependency_overrides[scoring_router.get_scoring_db] = previous_scoring
        if previous_strategies is None:
            app.dependency_overrides.pop(strategies_router.get_db, None)
        else:
            app.dependency_overrides[strategies_router.get_db] = previous_strategies
        if previous_backtests is None:
            app.dependency_overrides.pop(backtests_router.get_backtest_db, None)
        else:
            app.dependency_overrides[backtests_router.get_backtest_db] = previous_backtests
        if previous_export is None:
            app.dependency_overrides.pop(backtests_router.get_export_db, None)
        else:
            app.dependency_overrides[backtests_router.get_export_db] = previous_export


def test_frontend_api_contract_smoke(client: TestClient) -> None:
    me = client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.json()["username"] == "desk"

    approvals = client.get("/api/live/approvals")
    assert approvals.status_code == 200
    assert approvals.json() == []

    kill_switch = client.get("/api/live/kill-switch")
    assert kill_switch.status_code == 200
    assert kill_switch.json()["active"] is False

    attempts = client.get("/api/live/attempts")
    assert attempts.status_code == 200
    assert attempts.json() == []

    scores = client.get("/api/scores?limit=20")
    assert scores.status_code == 200
    assert scores.json() == []

    weights = client.get("/api/scores/weights")
    assert weights.status_code == 200
    assert weights.json()["strategy_total"] > 0
    assert weights.json()["ml_total"] > 0

    symbols = client.get("/api/symbols")
    assert symbols.status_code == 200
    assert symbols.json() == []

    backups = client.get("/api/backups")
    assert backups.status_code == 200
    assert backups.json() == []

    strategies = client.get("/api/strategies")
    assert strategies.status_code == 200
    assert strategies.json() == []

    backtests = client.get("/api/backtests")
    assert backtests.status_code == 200
    assert backtests.json() == []

    orders = client.get("/api/orders?limit=50")
    assert orders.status_code == 200
    assert orders.json() == []

    positions = client.get("/api/positions?limit=50")
    assert positions.status_code == 200
    assert positions.json() == []

    equity = client.get("/api/equity")
    assert equity.status_code == 200
    assert isinstance(equity.json(), dict)

    bars = client.get("/api/bars?symbol=EURUSD&timeframe=M1&limit=10")
    assert bars.status_code == 200
    assert bars.json() == []

    models = client.get("/api/ml/models")
    assert models.status_code == 200
    assert models.json() == []

    runs = client.get("/api/ml/training/runs")
    assert runs.status_code == 200
    assert runs.json() == []
