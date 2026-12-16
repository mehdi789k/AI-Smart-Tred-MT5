from __future__ import annotations

import numpy as np
import pytest
from app.api.routes import ml as ml_router
from app.core.db import get_db
from app.main import app
from app.models import Base, MlTrainingRun
from app.services.auth import create_user
from app.services.ml.train import (
    MAX_MODEL_BYTES,
    InsufficientTrainingDataError,
    ModelTooLargeError,
    deserialize_model,
    serialize_model,
    train_and_persist,
    train_model,
)
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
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
def client(_clean_db):
    previous_auth = app.dependency_overrides.get(get_db)
    previous_ml = app.dependency_overrides.get(ml_router.get_db)
    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[ml_router.get_db] = _override_get_db
    try:
        with TestClient(app) as test_client:
            db = TestingSessionLocal()
            try:
                create_user(db, username="desk", password="correct horse")
            finally:
                db.close()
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
        if previous_ml is None:
            app.dependency_overrides.pop(ml_router.get_db, None)
        else:
            app.dependency_overrides[ml_router.get_db] = previous_ml


def _bars(n_rows: int = 300) -> list[dict[str, float]]:
    rng = np.random.default_rng(11)
    close = 100 + np.cumsum(rng.normal(0, 1, n_rows))
    bars = []
    for index in range(n_rows):
        bars.append(
            {
                "open": float(close[index] - rng.uniform(0, 0.5)),
                "high": float(close[index] + rng.uniform(0.1, 1.0)),
                "low": float(close[index] - rng.uniform(0.1, 1.0)),
                "close": float(close[index]),
                "volume": float(rng.integers(100, 1000)),
                "spread": float(rng.uniform(0.0001, 0.001)),
            }
        )
    return bars


def _count_runs() -> int:
    db = TestingSessionLocal()
    try:
        return db.execute(select(func.count()).select_from(MlTrainingRun)).scalar_one()
    finally:
        db.close()


def test_train_persists_metrics_and_small_artifact() -> None:
    bars = _bars(300)
    trained = train_model(bars)

    assert set(["accuracy", "precision", "recall", "f1", "n_val"]) <= set(trained.metrics)
    assert trained.metrics["n_val"] > 0
    assert len(trained.artifact) <= MAX_MODEL_BYTES

    payload = serialize_model(trained.model, trained.metadata)
    restored = deserialize_model(payload)
    assert restored["metadata"]["schema_version"] == "1"
    assert restored["metadata"]["feature_columns"] == trained.feature_columns


def test_train_and_persist_writes_one_row() -> None:
    db = TestingSessionLocal()
    try:
        run, artifact = train_and_persist(
            db,
            symbol="EURUSD",
            timeframe="M1",
            bars=_bars(300),
        )
    finally:
        db.close()

    assert run.status == "completed"
    assert run.artifact_bytes == len(artifact)
    assert run.artifact_sha256 == __import__("hashlib").sha256(artifact).hexdigest()
    assert run.artifact_bytes <= MAX_MODEL_BYTES
    assert _count_runs() == 1


def test_oversized_artifact_is_rejected_without_row() -> None:
    bars = _bars(300)
    with pytest.raises(ModelTooLargeError):
        train_model(bars, max_model_bytes=64)

    assert _count_runs() == 0


def test_oversized_persist_does_not_create_row() -> None:
    db = TestingSessionLocal()
    try:
        with pytest.raises(ModelTooLargeError):
            train_and_persist(
                db,
                symbol="EURUSD",
                timeframe="M1",
                bars=_bars(300),
                max_model_bytes=64,
            )
        db.rollback()
    finally:
        db.close()

    assert _count_runs() == 0


def test_insufficient_data_is_rejected() -> None:
    with pytest.raises(InsufficientTrainingDataError):
        train_model(_bars(12), horizon=10)


def test_api_creates_run_and_rejects_oversize(client: TestClient) -> None:
    response = client.post(
        "/api/ml/training/runs",
        json={
            "symbol": "EURUSD",
            "timeframe": "M1",
            "bars": _bars(300),
            "horizon": 1,
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["status"] == "completed"
    assert body["artifact_bytes"] <= MAX_MODEL_BYTES
    assert body["metrics"]["n_val"] > 0
    assert _count_runs() == 1

    oversize = client.post(
        "/api/ml/training/runs",
        json={
            "symbol": "EURUSD",
            "timeframe": "M1",
            "bars": _bars(300),
            "max_model_bytes": 64,
        },
    )
    assert oversize.status_code == 422
    assert _count_runs() == 1


def test_api_rejects_insufficient_data(client: TestClient) -> None:
    response = client.post(
        "/api/ml/training/runs",
        json={
            "symbol": "EURUSD",
            "timeframe": "M1",
            "bars": _bars(12),
            "horizon": 10,
        },
    )

    assert response.status_code == 422
    assert _count_runs() == 0


def test_api_lists_and_fetches_runs(client: TestClient) -> None:
    created = client.post(
        "/api/ml/training/runs",
        json={
            "symbol": "EURUSD",
            "timeframe": "M1",
            "bars": _bars(300),
        },
    )
    assert created.status_code == 201
    run_id = created.json()["id"]

    listed = client.get("/api/ml/training/runs")
    assert listed.status_code == 200
    assert [run["id"] for run in listed.json()] == [run_id]

    fetched = client.get(f"/api/ml/training/runs/{run_id}")
    assert fetched.status_code == 200
    assert fetched.json()["symbol"] == "EURUSD"


def test_pandas_frame_helper_matches_training_set() -> None:
    from app.services.ml.train import build_training_set

    matrix, targets, feature_columns = build_training_set(_bars(200))
    assert len(matrix) == len(targets)
    assert len(feature_columns) > 0
    assert not matrix.isna().any().any()