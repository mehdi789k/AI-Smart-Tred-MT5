from __future__ import annotations

from datetime import UTC, datetime

import pytest
from app.core.db import get_db
from app.main import app
from app.models import Base, Decision, Strategy, StrategyExecutionLog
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


def _seed() -> None:
    db = TestingSessionLocal()
    try:
        Base.metadata.drop_all(engine)
        Base.metadata.create_all(engine)
        strategy = Strategy(
            name="logs",
            type="builtin",
            symbol="EURUSD",
            timeframe="M1",
            parameters={},
        )
        db.add(strategy)
        db.commit()
        db.refresh(strategy)

        now = datetime(2026, 12, 20, 10, 0, tzinfo=UTC)
        db.add_all(
            [
                Decision(
                    strategy_id=strategy.id,
                    symbol="EURUSD",
                    timeframe="M1",
                    bar_time=now,
                    strategy_side="buy",
                    ml_side="buy",
                    ml_score=0.72,
                    ml_confidence=0.61,
                    ml_reason="test_buy",
                    ml_evaluated=True,
                    ml_filtered=False,
                ),
                Decision(
                    strategy_id=strategy.id,
                    symbol="GBPUSD",
                    timeframe="M1",
                    bar_time=now,
                    strategy_side="sell",
                    ml_side=None,
                    ml_score=None,
                    ml_confidence=None,
                    ml_reason="paper_runtime",
                    ml_evaluated=False,
                    ml_filtered=False,
                ),
                StrategyExecutionLog(
                    strategy_id=strategy.id,
                    strategy_version=1,
                    code_sha256="a" * 64,
                    allowed=True,
                    reason="ok",
                ),
            ]
        )
        db.commit()
        create_user(db, username="tester", password="correct horse")
    finally:
        db.close()


@pytest.fixture()
def client():
    previous = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = _override_get_db
    _seed()
    try:
        with TestClient(app) as test_client:
            login = test_client.post(
                "/api/auth/login",
                json={"username": "tester", "password": "correct horse"},
            )
            assert login.status_code == 200
            test_client.headers["Authorization"] = f"Bearer {login.json()['token']}"
            yield test_client
    finally:
        if previous is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous


@pytest.fixture()
def anon_client():
    previous = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = _override_get_db
    _seed()
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        if previous is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous


def test_logs_require_auth(anon_client: TestClient) -> None:
    assert anon_client.get("/api/logs/decisions").status_code == 401
    assert anon_client.get("/api/logs/execution").status_code == 401


def test_decisions_endpoint_returns_provenance(client: TestClient) -> None:
    response = client.get("/api/logs/decisions")
    assert response.status_code == 200
    rows = response.json()
    assert len(rows) == 2
    required = {
        "id",
        "strategy_id",
        "symbol",
        "timeframe",
        "bar_time",
        "strategy_side",
        "ml_side",
        "ml_score",
        "ml_confidence",
        "ml_reason",
        "ml_evaluated",
        "ml_filtered",
        "model_id",
        "model_version",
        "created_at",
    }
    assert required <= set(rows[0])
    gbp = [row for row in rows if row["symbol"] == "GBPUSD"]
    assert len(gbp) == 1
    assert gbp[0]["ml_side"] is None
    assert gbp[0]["ml_evaluated"] is False


def test_decisions_filter_by_symbol_and_limit(client: TestClient) -> None:
    filtered = client.get("/api/logs/decisions", params={"symbol": "EURUSD"})
    assert filtered.status_code == 200
    assert len(filtered.json()) == 1
    assert filtered.json()[0]["symbol"] == "EURUSD"

    limited = client.get("/api/logs/decisions", params={"limit": 1})
    assert limited.status_code == 200
    assert len(limited.json()) == 1


def test_execution_log_endpoint(client: TestClient) -> None:
    response = client.get("/api/logs/execution")
    assert response.status_code == 200
    rows = response.json()
    assert len(rows) == 1
    assert {
        "id",
        "strategy_id",
        "strategy_version",
        "code_sha256",
        "allowed",
        "reason",
        "created_at",
    } <= set(rows[0])
    assert rows[0]["allowed"] is True


def test_execution_log_filter_by_strategy(client: TestClient) -> None:
    rows = client.get("/api/logs/execution", params={"strategy_id": 999999}).json()
    assert rows == []
