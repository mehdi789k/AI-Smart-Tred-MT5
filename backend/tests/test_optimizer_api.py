from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from app.core.db import get_db
from app.main import app
from app.models import Bar, Base, Strategy, Symbol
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
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    db = TestingSessionLocal()
    try:
        strategy = Strategy(
            name="sma-opt",
            type="sma",
            symbol="EURUSD",
            timeframe="M1",
            parameters={"fast": 5, "slow": 10, "allow_short": True},
            enabled=True,
        )
        db.add(strategy)
        db.commit()
        symbol = Symbol(mt5_symbol="EURUSD", display_name="EURUSD", is_whitelist=True)
        db.add(symbol)
        db.commit()
        start = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)
        for index in range(120):
            close = 1.10 + 0.0005 * ((index % 17) - 8) + 0.0001 * index
            db.add(
                Bar(
                    symbol_id=symbol.id,
                    timeframe="M1",
                    utc_time=start + timedelta(minutes=index),
                    open=close - 0.0002,
                    high=close + 0.0003,
                    low=close - 0.0003,
                    close=close,
                    volume=10,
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


def test_optimizer_returns_best_params(client: TestClient) -> None:
    response = client.post(
        "/api/optimize",
        json={
            "strategy_id": 1,
            "symbol": "EURUSD",
            "timeframe": "M1",
            "start_time": "2026-12-01T09:00:00+00:00",
            "end_time": "2026-12-02T09:00:00+00:00",
            "parameter_grid": {"fast": [3, 5], "slow": [10, 20], "allow_short": [True]},
            "in_sample_size": 40,
            "out_of_sample_size": 30,
            "step": 1,
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert {"fast", "slow", "allow_short"} <= set(body["best_params"])
    assert body["windows"] >= 1
    assert len(body["window_results"]) >= 1


def test_optimizer_rejects_insufficient_bars(client: TestClient) -> None:
    response = client.post(
        "/api/optimize",
        json={
            "strategy_id": 1,
            "symbol": "EURUSD",
            "timeframe": "M1",
            "start_time": "2026-12-01T09:00:00+00:00",
            "end_time": "2026-12-01T09:05:00+00:00",
            "parameter_grid": {"fast": [3], "slow": [10], "allow_short": [True]},
            "in_sample_size": 100,
            "out_of_sample_size": 50,
        },
    )
    assert response.status_code == 422


def test_optimizer_requires_auth(anon_client: TestClient) -> None:
    response = anon_client.post(
        "/api/optimize",
        json={
            "strategy_id": 1,
            "symbol": "EURUSD",
            "timeframe": "M1",
            "start_time": "2026-12-01T09:00:00+00:00",
            "end_time": "2026-12-02T09:00:00+00:00",
            "parameter_grid": {"fast": [3], "slow": [10], "allow_short": [True]},
            "in_sample_size": 40,
            "out_of_sample_size": 30,
        },
    )
    assert response.status_code == 401