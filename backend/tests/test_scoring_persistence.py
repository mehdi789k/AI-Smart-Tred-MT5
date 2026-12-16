from __future__ import annotations

import pytest
from app.api.routes import scoring as scoring_router
from app.core.db import get_db
from app.main import app
from app.models import Base
from app.services.auth import create_user
from app.services.scoring import DEFAULT_WEIGHTS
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


def _weights_payload(
    strategy_total: float = 0.75,
    ml_total: float = 0.25,
) -> dict:
    return {
        "strategy_total": strategy_total,
        "ml_total": ml_total,
        "strategy_shares": dict(DEFAULT_WEIGHTS.strategy_shares),
        "ml_shares": dict(DEFAULT_WEIGHTS.ml_shares),
    }


def _snapshot_payload(weights: dict | None = None) -> dict:
    return {
        "symbol": "EURUSD",
        "timeframe": "M1",
        "strategy": {
            "expectancy_r": 0.40,
            "profit_factor": 2.0,
            "max_drawdown_pct": 0.10,
            "win_rate": 0.55,
            "sharpe": 1.2,
            "sortino": 1.5,
            "trade_count": 200,
            "cost_sensitivity": 0.70,
            "freshness_days": 2.0,
        },
        "ml": {
            "confidence": 0.70,
            "precision": 0.65,
            "recall": 0.60,
            "calibration_error": 0.05,
            "drift": 0.05,
            "sample_size": 500,
            "freshness_days": 2.0,
        },
        **({"weights": weights} if weights is not None else {}),
    }


def _create(client: TestClient, weights: dict | None = None) -> dict:
    response = client.post("/api/scores", json=_snapshot_payload(weights))
    assert response.status_code == 201, response.text
    return response.json()


def test_snapshot_is_immutable_after_weight_change(client: TestClient) -> None:
    original = _create(client)
    assert set(original["components"]) >= {"expectancy_r", "ml_confidence"}
    assert 0.0 <= original["score_total"] <= 1.0

    changed = client.post(
        "/api/scores/weights",
        json={"weights": _weights_payload(0.60, 0.40), "reason": "tilt to ML"},
    )
    assert changed.status_code == 201, changed.text

    snapshots = client.get("/api/scores", params={"symbol": "EURUSD"}).json()
    assert len(snapshots) == 1
    stored = snapshots[0]
    assert stored["id"] == original["id"]
    assert stored["score_total"] == pytest.approx(original["score_total"])
    assert stored["weights"] == original["weights"]
    assert stored["components"] == original["components"]
    assert stored["strategy_score"] == pytest.approx(original["strategy_score"])
    assert stored["ml_score"] == pytest.approx(original["ml_score"])


def test_weight_change_affects_new_snapshots_only(client: TestClient) -> None:
    old = _create(client)
    updated = client.post(
        "/api/scores/weights",
        json={"weights": _weights_payload(0.60, 0.40), "reason": "tilt to ML"},
    )
    assert updated.status_code == 201

    new = _create(client, weights=_weights_payload(0.60, 0.40))
    assert new["id"] != old["id"]
    assert new["score_total"] != pytest.approx(old["score_total"])
    assert new["weights"]["expectancy_r"] != pytest.approx(old["weights"]["expectancy_r"])

    still_old = client.get("/api/scores", params={"symbol": "EURUSD"}).json()
    by_id = {item["id"]: item for item in still_old}
    assert by_id[old["id"]]["score_total"] == pytest.approx(old["score_total"])
    assert by_id[new["id"]]["score_total"] == pytest.approx(new["score_total"])


def test_weight_change_audit_records_previous_weights(client: TestClient) -> None:
    first = client.post(
        "/api/scores/weights",
        json={"weights": _weights_payload(0.70, 0.30), "reason": "first change"},
    )
    assert first.status_code == 201
    body = first.json()
    assert body["last_change"] is not None
    assert body["last_change"]["reason"] == "first change"
    assert body["last_change"]["previous_weights"] == {}
    assert abs(sum(body["flat_weights"].values()) - 1.0) < 1e-9

    second = client.post(
        "/api/scores/weights",
        json={"weights": _weights_payload(0.50, 0.50), "reason": "second change"},
    )
    assert second.status_code == 201
    previous = second.json()["last_change"]["previous_weights"]
    assert previous["expectancy_r"] == pytest.approx(
        body["flat_weights"]["expectancy_r"]
    )


def test_api_validates_weights_and_limit(client: TestClient) -> None:
    bad = client.post(
        "/api/scores/weights",
        json={"weights": _weights_payload(0.80, 0.10)},
    )
    assert bad.status_code == 422

    bad_shares = client.post(
        "/api/scores/weights",
        json={
            "weights": {
                "strategy_total": 0.75,
                "ml_total": 0.25,
                "strategy_shares": {**DEFAULT_WEIGHTS.strategy_shares, "freshness": 0.5},
                "ml_shares": dict(DEFAULT_WEIGHTS.ml_shares),
            }
        },
    )
    assert bad_shares.status_code == 422

    assert client.get("/api/scores", params={"limit": 1000}).status_code == 422
    assert client.get("/api/scores", params={"limit": 0}).status_code == 422
    assert client.get("/api/scores", params={"limit": 200}).status_code == 200