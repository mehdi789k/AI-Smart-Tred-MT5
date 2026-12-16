from __future__ import annotations

import pytest
from app.api.routes import scoring as scoring_router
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
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    db = TestingSessionLocal()
    try:
        create_user(db, username="desk", password="correct horse")
    finally:
        db.close()

    previous_auth = app.dependency_overrides.get(get_db)
    previous_scoring = app.dependency_overrides.get(scoring_router.get_scoring_db)
    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[scoring_router.get_scoring_db] = _override_get_db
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


def test_create_list_and_weights(client: TestClient) -> None:
    payload = {
        "symbol": "EURUSD",
        "timeframe": "M1",
        "strategy": {
            "expectancy_r": 0.2,
            "profit_factor": 1.5,
            "max_drawdown_pct": 0.1,
            "win_rate": 0.55,
            "sharpe": 1.0,
            "sortino": 1.2,
            "trade_count": 40,
            "cost_sensitivity": 0.1,
            "freshness_days": 2,
        },
        "ml": {
            "confidence": 0.7,
            "precision": 0.65,
            "recall": 0.6,
            "calibration_error": 0.05,
            "drift": 0.02,
            "sample_size": 500,
            "freshness_days": 1,
        },
    }
    created = client.post("/api/scores", json=payload)
    assert created.status_code == 201
    body = created.json()
    assert body["symbol"] == "EURUSD"
    assert 0.0 <= body["score_total"] <= 1.0
    assert body["components"]

    listed = client.get("/api/scores", params={"symbol": "EURUSD"})
    assert listed.status_code == 200
    assert len(listed.json()) == 1
    assert listed.json()[0]["id"] == body["id"]

    weights = client.get("/api/scores/weights")
    assert weights.status_code == 200
    assert weights.json()["strategy_total"] > 0
    assert weights.json()["ml_total"] > 0

    updated = client.post(
        "/api/scores/weights",
        json={
            "weights": {
                "strategy_total": 0.6,
                "ml_total": 0.4,
                "strategy_shares": weights.json()["strategy_shares"],
                "ml_shares": weights.json()["ml_shares"],
            },
            "reason": "test update",
        },
    )
    assert updated.status_code == 201
    assert updated.json()["strategy_total"] == 0.6
    assert updated.json()["ml_total"] == 0.4
    assert updated.json()["last_change"]["reason"] == "test update"
    fetched = client.get("/api/scores/weights").json()
    assert fetched["strategy_total"] == 0.6
    assert fetched["ml_total"] == 0.4


def test_scoring_requires_auth(client: TestClient) -> None:
    client.headers.pop("Authorization")
    assert client.get("/api/scores").status_code == 401
    assert client.post(
        "/api/scores",
        json={
            "symbol": "EURUSD",
            "timeframe": "M1",
            "strategy": {
                "expectancy_r": 0.2,
                "profit_factor": 1.5,
                "max_drawdown_pct": 0.1,
                "win_rate": 0.55,
                "sharpe": 1.0,
                "sortino": 1.2,
                "trade_count": 40,
                "cost_sensitivity": 0.1,
                "freshness_days": 2,
            },
            "ml": {
                "confidence": 0.7,
                "precision": 0.65,
                "recall": 0.6,
                "calibration_error": 0.05,
                "drift": 0.02,
                "sample_size": 500,
                "freshness_days": 1,
            },
        },
    ).status_code == 401
    assert client.get("/api/scores/weights").status_code == 401
