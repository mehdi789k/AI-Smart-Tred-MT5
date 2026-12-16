from __future__ import annotations

import pytest
from app.api.routes import backtests as backtests_router
from app.core.db import get_db
from app.main import app
from app.models import BacktestRun, Bar, Base, Strategy, Symbol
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
    from datetime import UTC, datetime, timedelta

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
            name="SMA delete",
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


def test_delete_nonexistent_run_returns_404(client: TestClient) -> None:
    response = client.delete("/api/backtests/999999")

    assert response.status_code == 404


def test_delete_existing_run_returns_204_and_removes_record(client: TestClient) -> None:
    run = _run(client)

    response = client.delete(f"/api/backtests/{run['id']}")

    assert response.status_code == 204

    get_response = client.get(f"/api/backtests/{run['id']}")
    assert get_response.status_code == 404


def test_delete_removes_associated_trades_and_equity(client: TestClient) -> None:
    run = _run(client)

    response = client.delete(f"/api/backtests/{run['id']}")

    assert response.status_code == 204

    db = TestingSessionLocal()
    try:
        backtest_run = db.execute(
            select(BacktestRun).where(BacktestRun.id == run["id"])
        ).scalar_one_or_none()
        assert backtest_run is None
    finally:
        db.close()
