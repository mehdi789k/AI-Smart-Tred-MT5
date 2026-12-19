from __future__ import annotations

from datetime import UTC, datetime

import pytest
from app.api.routes import risk as risk_router
from app.core.db import get_db
from app.main import app
from app.models import Base, RiskEvent, RiskState, Strategy
from app.services.auth import create_user
from app.services.risk import reset as reset_service
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
Base.metadata.create_all(engine)


def _override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture()
def client():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    db = TestingSessionLocal()
    try:
        create_user(db, username="desk", password="correct horse")
    finally:
        db.close()

    previous_auth = app.dependency_overrides.get(get_db)
    previous_risk = app.dependency_overrides.get(risk_router.get_risk_db)
    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[risk_router.get_risk_db] = _override_get_db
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
        if previous_risk is None:
            app.dependency_overrides.pop(risk_router.get_risk_db, None)
        else:
            app.dependency_overrides[risk_router.get_risk_db] = previous_risk


def _strategy(name: str = "S1") -> int:
    db = TestingSessionLocal()
    try:
        strategy = Strategy(
            name=name,
            type="builtin",
            symbol="EURUSD",
            timeframe="M1",
            parameters={},
        )
        db.add(strategy)
        db.commit()
        return strategy.id
    finally:
        db.close()


def _seed_state(strategy_id: int, day_key: str, equity: float) -> None:
    db = TestingSessionLocal()
    try:
        db.add(
            RiskState(
                strategy_id=strategy_id,
                account_login="test",
                account_server="test",
                day_key=day_key,
                day_start_equity=equity,
                daily_peak_equity=equity + 100.0,
                total_peak_equity=equity + 200.0,
                reset_count=0,
            )
        )
        db.commit()
    finally:
        db.close()


def test_auto_reset_moves_daily_but_keeps_total_peak() -> None:
    strategy_id = _strategy()
    _seed_state(strategy_id, "2026-12-13", 1000.0)
    now = datetime(2026, 12, 14, 9, 0, tzinfo=UTC)

    db = TestingSessionLocal()
    try:
        state, reset = reset_service.auto_reset_daily(
            db,
            strategy_id=strategy_id,
            account_login="test",
            account_server="test",
            day_key="2026-12-14",
            equity=1050.0,
            now=now,
        )
        assert reset is True
        assert state.day_key == "2026-12-14"
        assert state.day_start_equity == pytest.approx(1050.0)
        assert state.daily_peak_equity == pytest.approx(1050.0)
        # Total peak and all-time drawdown baseline survive the daily reset.
        assert state.total_peak_equity == pytest.approx(1200.0)
        event = db.scalar(
            select(RiskEvent).where(
                RiskEvent.strategy_id == strategy_id,
                RiskEvent.event_type == "auto_reset_daily",
            )
        )
        assert event is not None
        assert event.actor == "system"
        assert event.before_json["daily_peak_equity"] == pytest.approx(1100.0)
        assert event.after_json["total_peak_equity"] == pytest.approx(1200.0)
    finally:
        db.close()


def test_manual_reset_requires_reason_and_actor(client: TestClient) -> None:
    strategy_id = _strategy()
    base = {
        "strategy_id": strategy_id,
        "account_login": "test",
        "account_server": "test",
        "mode": "daily",
        "day_key": "2026-12-14",
        "equity": 1000.0,
    }

    missing_reason = client.post("/api/risk/reset", json={**base, "actor": "desk"})
    assert missing_reason.status_code == 422

    missing_actor = client.post("/api/risk/reset", json={**base, "reason": "spread"})
    assert missing_actor.status_code == 422

    ok = client.post(
        "/api/risk/reset",
        json={**base, "reason": "spread spike", "actor": "desk"},
    )
    assert ok.status_code == 200, ok.text
    body = ok.json()
    assert body["accepted"] is True
    assert body["warning"] is False
    assert body["event"]["actor"] == "desk"
    assert body["event"]["reason"] == "spread spike"
    assert body["state"]["day_start_equity"] == pytest.approx(1000.0)


def test_two_consecutive_manual_resets_warn_and_audit(
    client: TestClient,
) -> None:
    strategy_id = _strategy()
    _seed_state(strategy_id, "2026-12-14", 1000.0)

    first = client.post(
        "/api/risk/reset",
        json={
            "strategy_id": strategy_id,
            "account_login": "test",
            "account_server": "test",
            "mode": "daily",
            "day_key": "2026-12-14",
            "equity": 1000.0,
            "reason": "start of day",
            "actor": "desk",
        },
    )
    assert first.status_code == 200
    assert first.json()["warning"] is False

    second = client.post(
        "/api/risk/reset",
        json={
            "strategy_id": strategy_id,
            "account_login": "test",
            "account_server": "test",
            "mode": "daily",
            "day_key": "2026-12-14",
            "equity": 1050.0,
            "reason": "rebalance after spread",
            "actor": "desk",
        },
    )
    assert second.status_code == 200
    body = second.json()
    assert body["warning"] is True
    assert body["state"]["daily_peak_equity"] == pytest.approx(1050.0)
    assert body["state"]["total_peak_equity"] == pytest.approx(1200.0)

    events = client.get(
        "/api/risk/state",
        params={"strategy_id": strategy_id, "account_login": "test", "account_server": "test"},
    )
    assert events.status_code == 200
    assert events.json()["reset_count"] == 2

    # Audit trail: both events carry actor, reason and before/after snapshots.
    db = TestingSessionLocal()
    try:
        rows = db.query(RiskEvent).order_by(RiskEvent.id).all()
        assert len(rows) == 2
        first_event, second_event = rows[-2], rows[-1]
        assert first_event.actor == "desk"
        assert first_event.reason == "start of day"
        assert second_event.actor == "desk"
        assert second_event.reason == "rebalance after spread"
        assert second_event.after_json["daily_peak_equity"] == pytest.approx(1050.0)
        assert second_event.before_json["daily_peak_equity"] == pytest.approx(1000.0)
    finally:
        db.close()


def test_risk_requires_auth(client: TestClient) -> None:
    client.headers.pop("Authorization")
    assert client.get("/api/risk/state", params={"strategy_id": 1}).status_code == 401
    assert (
        client.post(
            "/api/risk/reset",
            json={"strategy_id": 1, "mode": "daily", "day_key": "2026-12-14", "equity": 1000.0},
        ).status_code
        == 401
    )
