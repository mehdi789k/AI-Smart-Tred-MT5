from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from app.api.routes import risk as risk_router
from app.core.db import get_db
from app.main import app
from app.models import (
    Bar,
    Base,
    PaperOrder,
    PaperTrade,
    RiskState,
    Strategy,
    Symbol,
    SymbolSettings,
)
from app.services.auth import create_user
from app.services.paper_e2e import run_paper_e2e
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
Base.metadata.create_all(engine)


def _override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture()
def client():
    previous_auth = app.dependency_overrides.get(get_db)
    previous_risk = app.dependency_overrides.get(risk_router.get_risk_db)
    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[risk_router.get_risk_db] = _override_get_db
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    db = TestingSessionLocal()
    try:
        create_user(db, username="desk", password="correct horse")
    finally:
        db.close()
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


def _setup() -> tuple[int, SymbolSettings, datetime]:
    db = TestingSessionLocal()
    try:
        symbol = Symbol(mt5_symbol="EURUSD", display_name="EURUSD", is_whitelist=True)
        db.add(symbol)
        db.commit()
        strategy = Strategy(
            name="e2e-strategy",
            type="builtin",
            symbol="EURUSD",
            timeframe="M1",
            parameters={},
        )
        db.add(strategy)
        db.commit()

        start = datetime(2026, 12, 14, 9, 0, tzinfo=UTC)
        for index in range(30):
            close = 1.10 + index * 0.001
            db.add(
                Bar(
                    symbol_id=symbol.id,
                    timeframe="M1",
                    utc_time=start + timedelta(minutes=index),
                    open=1.099,
                    high=close + 0.0005,
                    low=1.098,
                    close=close,
                    volume=10,
                )
            )
        db.commit()

        settings = SymbolSettings(
            symbol_id=symbol.id,
            is_enabled=True,
            fixed_volume=0.5,
            risk_percent=None,
            order_type="market",
            session_start="09:00",
            session_end="17:00",
            session_overnight=False,
            weekdays=[0],
            allow_short=True,
            contract_size=100.0,
            volume_min=0.01,
            volume_max=10.0,
            volume_step=0.01,
        )
        db.add(settings)
        db.commit()
        db.refresh(settings)
        return strategy.id, settings, start + timedelta(minutes=30)
    finally:
        db.close()


def test_full_paper_cycle_from_seed_to_closed_trade(client: TestClient) -> None:
    strategy_id, settings, now = _setup()
    db = TestingSessionLocal()
    try:
        result = run_paper_e2e(
            db,
            symbol="EURUSD",
            strategy_id=strategy_id,
            settings=settings,
            equity=10_000.0,
            now=now,
        )
        assert result.whitelist is True
        assert result.bars_used == 30
        assert result.net_pnl > 0
        assert result.open_positions == 0
        assert result.bars_held == 30

        order = db.get(PaperOrder, result.order_id)
        assert order is not None
        assert order.status == "closed"
        assert order.filled_at is not None
        trade = db.get(PaperTrade, result.trade_id)
        assert trade is not None
        assert trade.status == "closed"
        assert trade.exit_price is not None
        assert trade.exit_price > trade.entry_price
        assert trade.net_pnl == pytest.approx(result.net_pnl)

        risk_state = db.get(RiskState, result.risk_state_id)
        assert risk_state is not None
        assert risk_state.day_key == now.date().isoformat()
        assert risk_state.total_peak_equity >= 10_000.0 + result.net_pnl
    finally:
        db.close()

    # Dashboard API reflects the risk state after the cycle.
    response = client.get(
        "/api/risk/state",
        params={"strategy_id": strategy_id, "account_login": "paper", "account_server": "paper"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["id"] == result.risk_state_id
    assert body["total_peak_equity"] >= 10_000.0
