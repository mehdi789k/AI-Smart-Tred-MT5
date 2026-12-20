from __future__ import annotations

import numpy as np
import pytest
from app.api.routes import ml as ml_router
from app.core.db import get_db
from app.main import app
from app.models import Base, MlModel, MlTrainingRun
from app.services.auth import create_user
from app.services.ml.registry import (
    FeatureSchemaMismatchError,
    PromotionError,
    list_models,
    promote_model,
    register_model,
    register_model_from_run,
)
from app.services.ml.train import deserialize_model, train_and_persist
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


app.dependency_overrides[get_db] = _override_get_db
app.dependency_overrides[ml_router.get_db] = _override_get_db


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


def _bars(n_rows: int, seed: int) -> list[dict[str, float]]:
    rng = np.random.default_rng(seed)
    close = 100 + np.cumsum(rng.normal(0, 1, n_rows))
    return [
        {
            "open": float(close[i] - rng.uniform(0, 0.5)),
            "high": float(close[i] + rng.uniform(0.1, 1.0)),
            "low": float(close[i] - rng.uniform(0.1, 1.0)),
            "close": float(close[i]),
            "volume": float(rng.integers(100, 1000)),
            "spread": float(rng.uniform(0.0001, 0.001)),
        }
        for i in range(n_rows)
    ]


def _make_run(symbol: str = "EURUSD", timeframe: str = "M1", seed: int = 1) -> MlTrainingRun:
    db = TestingSessionLocal()
    try:
        run, _artifact = train_and_persist(
            db,
            symbol=symbol,
            timeframe=timeframe,
            bars=_bars(300, seed),
        )
        return run
    finally:
        db.close()


def _count_active(symbol: str, timeframe: str) -> int:
    db = TestingSessionLocal()
    try:
        return (
            db.execute(
                select(func.count())
                .select_from(MlModel)
                .where(
                    MlModel.symbol == symbol,
                    MlModel.timeframe == timeframe,
                    MlModel.is_active.is_(True),
                )
            )
            .scalar_one()
        )
    finally:
        db.close()


def _snapshot(model: MlModel) -> dict[str, object]:
    return {
        "version": model.version,
        "feature_columns": list(model.feature_columns),
        "metrics": dict(model.metrics),
        "artifact_sha256": model.artifact_sha256,
        "artifact_bytes": model.artifact_bytes,
    }


def test_register_then_promote_keeps_single_active_per_key() -> None:
    first = _make_run(seed=1)
    second = _make_run(seed=2)

    db = TestingSessionLocal()
    try:
        model_first = register_model_from_run(db, first)
        model_second = register_model_from_run(db, second)
        assert model_first.version == 1
        assert model_second.version == 2
        assert model_first.is_active is False

        promote_model(db, model_first.id)
        assert model_first.is_active is True
        assert _count_active("EURUSD", "M1") == 1

        promote_model(db, model_second.id)
        assert model_second.is_active is True
        assert model_first.is_active is False
        assert model_first.status == "archived"
        assert _count_active("EURUSD", "M1") == 1
    finally:
        db.close()


def test_promote_already_active_is_rejected() -> None:
    run = _make_run(seed=3)
    db = TestingSessionLocal()
    try:
        model = register_model_from_run(db, run)
        promote_model(db, model.id)
        with pytest.raises(PromotionError):
            promote_model(db, model.id)
    finally:
        db.close()


def test_feature_schema_mismatch_is_rejected_without_row() -> None:
    run = _make_run(seed=4)
    db = TestingSessionLocal()
    try:
        with pytest.raises(FeatureSchemaMismatchError):
            register_model(
                db,
                symbol=run.symbol,
                timeframe=run.timeframe,
                model_type=run.model_type,
                feature_columns=[*run.feature_columns, "not_a_feature"],
                metrics=dict(run.metrics),
                artifact=run.artifact,
                artifact_sha256=run.artifact_sha256,
                artifact_bytes=run.artifact_bytes,
            )
        db.rollback()
        assert db.execute(select(func.count()).select_from(MlModel)).scalar_one() == 0
    finally:
        db.close()


def test_history_is_immutable_after_promotion() -> None:
    first = _make_run(seed=5)
    second = _make_run(seed=6)

    db = TestingSessionLocal()
    try:
        model_first = register_model_from_run(db, first)
        model_second = register_model_from_run(db, second)
        promote_model(db, model_first.id)
        before = _snapshot(model_first)

        promote_model(db, model_second.id)

        after = _snapshot(model_first)
        assert after == before
        assert model_first.status == "archived"
        assert model_second.version == 2
        assert model_second.promoted_at is not None
    finally:
        db.close()


def test_list_models_filters_by_key_and_active() -> None:
    first = _make_run(symbol="GBPUSD", seed=7)
    second = _make_run(symbol="EURUSD", seed=8)
    third = _make_run(symbol="EURUSD", seed=9)
    db = TestingSessionLocal()
    try:
        model_first = register_model_from_run(db, first)
        model_second = register_model_from_run(db, second)
        model_third = register_model_from_run(db, third)
        assert model_second.version == 1
        assert model_third.version == 2
        promote_model(db, model_first.id)
        promote_model(db, model_third.id)

        gbp = list_models(db, symbol="GBPUSD")
        assert [model.id for model in gbp] == [model_first.id]

        active_eur = list_models(db, symbol="EURUSD", active_only=True)
        assert [model.id for model in active_eur] == [model_third.id]

        all_eur = list_models(db, symbol="EURUSD")
        assert [model.version for model in all_eur] == [1, 2]
    finally:
        db.close()


def test_api_register_promote_and_list(client: TestClient) -> None:
    run = _make_run(seed=10)
    db = TestingSessionLocal()
    try:
        run_id = run.id
    finally:
        db.close()

    registered = client.post("/api/ml/models", json={"run_id": run_id})
    assert registered.status_code == 201, registered.text
    model = registered.json()
    assert model["version"] == 1
    assert model["is_active"] is False
    assert model["status"] == "candidate"

    promoted = client.post(f"/api/ml/models/{model['id']}/promote")
    assert promoted.status_code == 200, promoted.text
    assert promoted.json()["is_active"] is True
    assert promoted.json()["status"] == "active"
    assert promoted.json()["promoted_at"] is not None

    active = client.get("/api/ml/models", params={"active_only": True})
    assert active.status_code == 200
    assert [item["id"] for item in active.json()] == [model["id"]]

    conflict = client.post(f"/api/ml/models/{model['id']}/promote")
    assert conflict.status_code == 409


def test_api_register_unknown_run_returns_404(client: TestClient) -> None:
    response = client.post("/api/ml/models", json={"run_id": 999999})
    assert response.status_code == 404

def test_ml_requires_auth(client: TestClient) -> None:
    client.headers.pop("Authorization")
    assert client.get("/api/ml/models").status_code == 401
    assert client.get("/api/ml/training/runs").status_code == 401


def test_registered_model_metadata_has_oos_and_provenance() -> None:
    run = _make_run(seed=12)
    db = TestingSessionLocal()
    try:
        model = register_model_from_run(db, run)
        assert "test_accuracy" in model.metrics
        metadata = deserialize_model(model.artifact)["metadata"]
        assert metadata["data"]["source"] == "bars"
        assert metadata["data"]["fingerprint"] == run.data_fingerprint
        assert metadata["leakage"]["pass"] is True
        assert (
            metadata["split"]["test"][0]
            >= metadata["split"]["val"][1] + metadata["split"]["gap"]
        )
    finally:
        db.close()
