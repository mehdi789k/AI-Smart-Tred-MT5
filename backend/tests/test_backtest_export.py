from __future__ import annotations

import csv
import io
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


@pytest.fixture(autouse=True)
def _clean_db():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield


@pytest.fixture()
def client():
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
            name="SMA export",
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


def _run(client: TestClient) -> dict[str, object]:
    _seed_bars([100.0 + index for index in range(12)])
    response = client.post("/api/backtests", json=_payload(_strategy_id()))
    assert response.status_code == 201, response.text
    return response.json()


def test_export_csv_has_required_columns_and_r_values(client: TestClient) -> None:
    run = _run(client)

    response = client.get(
        f"/api/backtests/{run['id']}/export",
        params={"format": "csv", "risk_per_trade": 100},
    )

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    rows = list(csv.DictReader(io.StringIO(response.text)))
    assert len(rows) == run["trade_count"]
    required = {
        "trade_index",
        "side",
        "entry_time",
        "exit_time",
        "entry_price",
        "exit_price",
        "bars_held",
        "size",
        "contract_size",
        "gross_pnl",
        "costs",
        "net_pnl",
        "r_multiple",
    }
    assert required <= set(rows[0])
    assert all(row["r_multiple"] for row in rows)


def test_export_json_includes_metrics_assumptions_and_curve(client: TestClient) -> None:
    run = _run(client)

    response = client.get(
        f"/api/backtests/{run['id']}/export",
        params={"format": "json", "risk_per_trade": 100},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["format"] == "ai-smart-trade/backtest-export/v1"
    assert payload["assumptions"]["signal_source"] == "strategy"
    assert payload["metrics"]["trade_count"] == run["trade_count"]
    assert len(payload["trades"]) == run["trade_count"]
    assert len(payload["equity_curve"]) == 12
    first_trade = payload["trades"][0]
    assert first_trade["r_multiple"] == pytest.approx(first_trade["net_pnl"] / 100)


def test_export_missing_run_is_not_found(client: TestClient) -> None:
    response = client.get("/api/backtests/999999/export", params={"format": "csv"})

    assert response.status_code == 404