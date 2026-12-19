from __future__ import annotations

from datetime import UTC, date, datetime

import pytest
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
)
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
            name="dash",
            type="builtin",
            symbol="EURUSD",
            timeframe="M1",
            parameters={},
        )
        db.add(strategy)
        db.commit()
        symbol_row = Symbol(mt5_symbol="EURUSD", display_name="EURUSD", is_whitelist=True)
        db.add(symbol_row)
        db.commit()
        for index in range(3):
            db.add(
                Bar(
                    symbol_id=symbol_row.id,
                    timeframe="M1",
                    utc_time=datetime(2026, 12, 16, 9, index, tzinfo=UTC),
                    open=1.10,
                    high=1.11,
                    low=1.09,
                    close=1.10 + index * 0.001,
                    volume=10,
                )
            )
        db.commit()
        now = datetime(2026, 12, 16, 10, 0, tzinfo=UTC)
        db.add(
            RiskState(
                strategy_id=strategy.id,
                account_login="test",
                account_server="test",
                day_key=date.today().isoformat(),
                day_start_equity=10_000.0,
                daily_peak_equity=10_050.0,
                total_peak_equity=10_100.0,
                reset_count=0,
            )
        )
        order = PaperOrder(
            strategy_id=strategy.id,
            symbol="EURUSD",
            side="buy",
            order_type="market",
            volume=0.5,
            request_price=1.10,
            status="filled",
            created_at=now,
        )
        db.add(order)
        db.commit()
        db.refresh(order)
        db.add(
            PaperTrade(
                order_id=order.id,
                strategy_id=strategy.id,
                symbol="EURUSD",
                side="buy",
                volume=0.5,
                entry_time=now,
                created_at=now,
                entry_price=1.10,
                stop_loss=1.09,
                take_profit=1.12,
                bars_held=3,
                contract_size=100.0,
                exit_time=now,
                exit_price=1.12,
                net_pnl=42.5,
                status="closed",
            )
        )
        db.add(
            PaperTrade(
                order_id=order.id + 1,
                strategy_id=strategy.id,
                symbol="GBPUSD",
                side="sell",
                volume=0.2,
                entry_time=now,
                created_at=now,
                entry_price=1.27,
                status="open",
            )
        )
        db.commit()
    finally:
        db.close()


@pytest.fixture()
def client():
    previous = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = _override_get_db
    _seed()
    try:
        db = TestingSessionLocal()
        try:
            create_user(db, username="tester", password="correct horse")
        finally:
            db.close()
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


def test_positions_and_orders_endpoints(client: TestClient) -> None:
    positions = client.get("/api/positions")
    assert positions.status_code == 200
    payload = positions.json()
    assert len(payload) == 1
    assert payload[0]["symbol"] == "GBPUSD"
    assert payload[0]["status"] == "open"
    assert payload[0]["volume"] == 0.2

    orders = client.get("/api/orders", params={"symbol": "EURUSD", "status": "filled"})
    assert orders.status_code == 200
    assert len(orders.json()) == 1
    assert orders.json()[0]["symbol"] == "EURUSD"
    assert orders.json()[0]["status"] == "filled"

    rejected = client.get("/api/orders", params={"status": "rejected"})
    assert rejected.status_code == 200
    assert rejected.json() == []


def test_equity_endpoint_aggregates_risk_state(client: TestClient) -> None:
    response = client.get("/api/equity")
    assert response.status_code == 200
    body = response.json()
    assert body["day_key"] == date.today().isoformat()
    assert body["day_start_total"] == 10_000.0
    assert body["daily_peak_max"] == 10_050.0
    assert body["total_peak_max"] == 10_100.0
    assert body["open_positions"] == 1
    assert body["closed_pnl_total"] == 42.5
    assert body["as_of"].endswith("+00:00")
    assert len(body["equity_curve"]) >= 1
    assert all("time" in point and "equity" in point for point in body["equity_curve"])


def test_bars_endpoint_returns_ohlcv(client: TestClient) -> None:
    response = client.get("/api/bars", params={"symbol": "EURUSD", "timeframe": "M1"})
    assert response.status_code == 200
    bars = response.json()
    assert len(bars) == 3
    assert bars[0]["close"] == 1.102
    assert {"open", "high", "low", "close", "volume"} <= set(bars[0])


def test_dashboard_routes_require_auth(anon_client: TestClient) -> None:
    assert anon_client.get("/api/positions").status_code == 401
    assert anon_client.get("/api/orders").status_code == 401
    assert anon_client.get("/api/equity").status_code == 401
    assert anon_client.get("/api/bars", params={"symbol": "EURUSD"}).status_code == 401
