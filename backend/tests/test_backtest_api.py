from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from app.api.routes import backtests as backtests_router
from app.core.db import get_db
from app.main import app
from app.models import Bar, Base, Strategy, Symbol
from app.services.auth import create_user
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


app.dependency_overrides[backtests_router.get_backtest_db] = _override_get_db


@pytest.fixture()
def client():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    saved_overrides = dict(app.dependency_overrides)
    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[backtests_router.get_backtest_db] = _override_get_db
    app.dependency_overrides[backtests_router.get_export_db] = _override_get_db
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
        app.dependency_overrides.clear()
        app.dependency_overrides.update(saved_overrides)


@pytest.fixture()
def anon_client():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    saved_overrides = dict(app.dependency_overrides)
    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[backtests_router.get_backtest_db] = _override_get_db
    app.dependency_overrides[backtests_router.get_export_db] = _override_get_db
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(saved_overrides)


def _seed_bars(prices: list[float], symbol: str = "EURUSD") -> None:
    db = TestingSessionLocal()
    try:
        symbol_row = db.execute(
            select(Symbol).where(Symbol.mt5_symbol == symbol)
        ).scalar_one_or_none()
        if symbol_row is None:
            symbol_row = Symbol(mt5_symbol=symbol)
            db.add(symbol_row)
            db.flush()
        for index, price in enumerate(prices):
            db.add(
                Bar(
                    symbol_id=symbol_row.id,
                    timeframe="M1",
                    utc_time=datetime(2026, 1, 1, tzinfo=UTC) + timedelta(minutes=index),
                    open=price,
                    high=price + 1.0,
                    low=price - 1.0,
                    close=price,
                    volume=1.0,
                )
            )
        db.commit()
    finally:
        db.close()


def _strategy_id() -> int:
    db = TestingSessionLocal()
    try:
        strategy = Strategy(
            name="SMA backtest",
            type="sma",
            symbol="EURUSD",
            timeframe="M1",
            parameters={"fast": 2, "slow": 3, "allow_short": True},
            enabled=True,
            version=1,
        )
        db.add(strategy)
        db.commit()
        db.refresh(strategy)
        return strategy.id
    finally:
        db.close()


def _payload(strategy_id: int, **overrides: object) -> dict[str, object]:
    data: dict[str, object] = {
        "strategy_id": strategy_id,
        "symbol": "EURUSD",
        "timeframe": "M1",
        "start_time": "2026-01-01T00:00:00Z",
        "end_time": "2026-01-01T00:15:00Z",
        "contract_size": 1.0,
        "spread": 0.01,
        "signal_source": "strategy",
        "external_signals": [],
    }
    data.update(overrides)
    return data


def _external_signals(count: int, buy_index: int) -> list[dict[str, str]]:
    return [
        {
            "time": (
                datetime(2026, 1, 1, tzinfo=UTC) + timedelta(minutes=index)
            ).isoformat().replace("+00:00", "Z"),
            "signal": "buy" if index == buy_index else "none",
        }
        for index in range(count)
    ]


def test_backtest_run_persists_trades_curve_and_assumptions(client: TestClient) -> None:
    _seed_bars([100.0 + index for index in range(12)])
    strategy_id = _strategy_id()

    created = client.post("/api/backtests", json=_payload(strategy_id))
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["status"] == "succeeded"
    assert body["trade_count"] >= 1
    assert body["final_equity"] > 1.0
    assert body["assumptions"]["signal_source"] == "strategy"
    assert body["assumptions"]["external_signals"] == []
    assert len(body["trades"]) == body["trade_count"]
    assert len(body["equity_curve"]) == 12

    fetched = client.get(f"/api/backtests/{body['id']}").json()
    assert fetched["id"] == body["id"]
    assert fetched["trades"][0]["net_pnl"] == body["trades"][0]["net_pnl"]


def test_backtest_without_bars_is_an_explicit_error(client: TestClient) -> None:
    _seed_bars([], symbol="USDJPY")
    strategy_id = _strategy_id()

    response = client.post(
        "/api/backtests",
        json=_payload(strategy_id, symbol="USDJPY"),
    )

    assert response.status_code == 422, response.text
    assert "no bars" in response.json()["detail"].lower()


def test_external_signals_are_recorded_and_used(client: TestClient) -> None:
    _seed_bars([100.0 + index for index in range(12)])
    strategy_id = _strategy_id()

    response = client.post(
        "/api/backtests",
        json=_payload(
            strategy_id,
            signal_source="external",
            external_signals=_external_signals(12, buy_index=3),
        ),
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["status"] == "succeeded"
    assert body["trade_count"] >= 1
    assert len(body["assumptions"]["external_signals"]) == 12
    assert body["assumptions"]["signal_source"] == "external"


def test_invalid_cost_model_is_rejected(client: TestClient) -> None:
    _seed_bars([100.0 + index for index in range(12)])
    strategy_id = _strategy_id()

    response = client.post(
        "/api/backtests",
        json=_payload(strategy_id, contract_size=0),
    )

    assert response.status_code == 422, response.text


def test_missing_strategy_is_not_found(client: TestClient) -> None:
    _seed_bars([100.0 + index for index in range(12)])

    response = client.post("/api/backtests", json=_payload(999999))

    assert response.status_code == 404, response.text


def test_backtest_routes_require_auth(anon_client: TestClient) -> None:
    assert anon_client.get("/api/backtests").status_code == 401
    assert anon_client.post("/api/backtests", json=_payload(1)).status_code == 401
    assert anon_client.get("/api/backtests/1").status_code == 401
    assert anon_client.delete("/api/backtests/1").status_code == 401
    assert anon_client.get("/api/backtests/1/export").status_code == 401