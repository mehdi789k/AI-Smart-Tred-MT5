from __future__ import annotations

import random
from datetime import UTC, datetime, timedelta

import numpy as np
import pandas as pd
import pytest
from app.api.routes import ml as ml_router
from app.core.db import get_db
from app.main import app
from app.models import Base, MlTrainingRun
from app.models.bar import Bar
from app.models.paper import PaperTrade
from app.models.strategy import Strategy
from app.models.symbol import Symbol
from app.services.auth import create_user
from app.services.ml.train import (
    MAX_MODEL_BYTES,
    InsufficientTrainingDataError,
    ModelTooLargeError,
    build_trade_training_set,
    build_training_set,
    compute_training_fingerprint,
    deserialize_model,
    serialize_model,
    train_and_persist,
    train_model,
    train_model_from_trades,
)
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from ml.features import add_features, causal_feature_check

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


def _timed_bars(n_rows: int = 300) -> list[dict[str, object]]:
    bars = _bars(n_rows)
    start = datetime(2026, 1, 1, tzinfo=UTC)
    return [
        {**bar, "utc_time": start + timedelta(minutes=index)}
        for index, bar in enumerate(bars)
    ]


def _seed_closed_trades(
    db,
    *,
    symbol: str = "EURUSD",
    timeframe: str = "M1",
    n_trades: int = 40,
) -> None:
    symbol_row = Symbol(mt5_symbol=symbol, is_whitelist=True)
    db.add(symbol_row)
    db.flush()
    for index, bar in enumerate(_bars(300)):
        db.add(
            Bar(
                symbol_id=symbol_row.id,
                timeframe=timeframe,
                utc_time=datetime(2026, 1, 1, tzinfo=UTC)
                + timedelta(minutes=index),
                open=float(bar["open"]),
                high=float(bar["high"]),
                low=float(bar["low"]),
                close=float(bar["close"]),
                volume=float(bar["volume"]),
            )
        )
    strategy = Strategy(
        name="test-strategy",
        type="sma",
        symbol=symbol,
        timeframe=timeframe,
        parameters={},
        enabled=True,
    )
    db.add(strategy)
    db.flush()
    start = datetime(2026, 1, 1, tzinfo=UTC) + timedelta(minutes=50)
    for index in range(n_trades):
        entry = start + timedelta(minutes=index * 5)
        db.add(
            PaperTrade(
                order_id=index + 1,
                strategy_id=strategy.id,
                symbol=symbol,
                side="buy",
                volume=1.0,
                entry_time=entry,
                entry_price=1.0,
                exit_time=entry + timedelta(minutes=5),
                exit_price=1.01 if index % 2 == 0 else 0.99,
                net_pnl=1.0 if index % 2 == 0 else -1.0,
                status="closed",
                created_at=entry,
            )
        )
    db.commit()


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


@pytest.mark.parametrize(
    "model_type",
    ["logistic_regression", "random_forest", "gradient_boosting"],
)
def test_model_variants_train_and_serialize(model_type: str) -> None:
    trained = train_model(_bars(300), model_type=model_type)

    assert trained.metadata["model_type"] == model_type
    assert len(trained.artifact) <= MAX_MODEL_BYTES
    restored = deserialize_model(trained.artifact)
    assert restored["metadata"]["model_type"] == model_type
    assert restored["metadata"]["feature_columns"] == trained.feature_columns


def test_unsupported_model_type_is_rejected() -> None:
    with pytest.raises(ValueError, match="unsupported model_type"):
        train_model(_bars(120), model_type="svm")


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


def test_trade_training_set_uses_entry_times_and_labels() -> None:
    bars = _timed_bars(300)
    trades = [
        {
            "entry_time": bars[index]["utc_time"],
            "exit_time": bars[index + 5]["utc_time"],
            "net_pnl": 1.0 if index % 2 == 0 else -1.0,
        }
        for index in range(50, 250, 5)
    ]

    matrix, targets, feature_columns = build_trade_training_set(bars, trades)

    assert len(matrix) == len(trades)
    assert len(feature_columns) > 0
    assert set(targets.unique()) == {0, 1}
    assert not matrix.isna().any().any()


def test_trade_training_set_uses_signal_bar_before_entry() -> None:
    bars = _timed_bars(300)
    trades = [
        {
            "entry_time": bars[index]["utc_time"],
            "exit_time": bars[index + 5]["utc_time"],
            "net_pnl": 1.0 if index % 2 == 0 else -1.0,
        }
        for index in range(50, 100, 5)
    ]

    matrix, _targets, feature_columns = build_trade_training_set(bars, trades)
    features = add_features(pd.DataFrame(bars))
    expected = features.iloc[49][feature_columns].astype(float)

    assert len(matrix) == len(trades)
    pd.testing.assert_series_equal(matrix.iloc[0], expected, check_names=False)

def test_train_model_from_trades_persists_trade_sample_kind() -> None:
    bars = _timed_bars(300)
    trades = [
        {
            "entry_time": bars[index]["utc_time"],
            "exit_time": bars[index + 5]["utc_time"],
            "net_pnl": 1.0 if index % 2 == 0 else -1.0,
        }
        for index in range(50, 250, 5)
    ]

    trained = train_model_from_trades(bars, trades, model_type="random_forest")

    assert trained.metadata["sample_kind"] == "trades"
    assert trained.metadata["model_type"] == "random_forest"
    assert len(trained.artifact) <= MAX_MODEL_BYTES
    restored = deserialize_model(trained.artifact)
    assert restored["metadata"]["sample_kind"] == "trades"


def test_train_model_from_trades_shuffled_is_chronological() -> None:
    bars = _timed_bars(300)
    trades = [
        {
            "entry_time": bars[index]["utc_time"],
            "exit_time": bars[index + 5]["utc_time"],
            "net_pnl": 1.0 if index % 2 == 0 else -1.0,
        }
        for index in range(50, 250, 5)
    ]
    shuffled = list(trades)
    random.Random(7).shuffle(shuffled)

    sorted_trained = train_model_from_trades(bars, trades, model_type="random_forest")
    shuffled_trained = train_model_from_trades(bars, shuffled, model_type="random_forest")

    assert shuffled_trained.metadata["data"]["fingerprint"] == sorted_trained.metadata[
        "data"
    ]["fingerprint"]
    assert shuffled_trained.metadata["split"] == sorted_trained.metadata["split"]
    assert shuffled_trained.metrics == sorted_trained.metrics
    split = shuffled_trained.metadata["split"]
    assert split["test"][0] >= split["val"][1] + split["purge"] + split["embargo"]

def test_api_trains_from_closed_trades(client: TestClient) -> None:
    db = TestingSessionLocal()
    try:
        _seed_closed_trades(db)
    finally:
        db.close()

    response = client.post(
        "/api/ml/training/runs/from-trades",
        json={
            "symbol": "EURUSD",
            "timeframe": "M1",
            "model_type": "gradient_boosting",
        },
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["model_type"] == "gradient_boosting"
    assert body["status"] == "completed"
    assert "test_accuracy" in body["metrics"]
    assert body["metadata"]["data"]["source"] == "trades"
    assert body["metadata"]["leakage"]["pass"] is True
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

    variant = client.post(
        "/api/ml/training/runs",
        json={
            "symbol": "EURUSD",
            "timeframe": "M1",
            "bars": _bars(300),
            "model_type": "random_forest",
        },
    )
    assert variant.status_code == 201, variant.text
    assert variant.json()["model_type"] == "random_forest"
    assert _count_runs() == 2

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
    assert _count_runs() == 2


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


def test_bars_training_labels_are_binary() -> None:
    bars = _bars(200)
    bars[100]["close"] = bars[99]["close"]
    bars[100]["high"] = max(float(bars[99]["high"]), float(bars[100]["close"]))
    bars[100]["low"] = min(float(bars[99]["low"]), float(bars[100]["close"]))

    _matrix, targets, _features = build_training_set(bars)
    assert set(targets.unique()) == {0, 1}


def test_training_metrics_include_oos_and_provenance() -> None:
    bars = _bars(300)
    trained = train_model(bars)
    metrics = trained.metrics

    required = {
        "test_accuracy",
        "test_precision",
        "test_recall",
        "test_f1",
        "n_test",
        "test_positive_rate",
        "test_baseline_accuracy",
        "test_overfit_gap",
        "n_rows",
    }
    assert required <= set(metrics)
    assert metrics["n_test"] >= 2
    assert 0.0 <= metrics["test_accuracy"] <= 1.0

    metadata = trained.metadata
    assert metadata["sample_kind"] == "bars"
    assert metadata["data"]["source"] == "bars"
    assert metadata["data"]["rows"] == int(metrics["n_rows"])
    assert metadata["data"]["fingerprint"] == compute_training_fingerprint(
        bars, None, sample_kind="bars"
    )

    split = metadata["split"]
    gap = split["purge"] + split["embargo"]
    assert split["test"][0] >= split["val"][1] + gap
    assert split["n_test"] == int(metrics["n_test"])

    leakage = metadata["leakage"]
    assert leakage["causal_features"] is True
    assert leakage["test_after_val"] is True
    assert leakage["pass"] is True
    assert metadata["feature_config"]["fast"] == 10
    assert metadata["label_config"]["horizon"] == 1
    assert metadata["provenance"]["libraries"]["sklearn"]


def test_causal_feature_check_rejects_leaky_builder() -> None:
    frame = pd.DataFrame(_bars(120))

    def leaky(builder_frame: pd.DataFrame) -> pd.DataFrame:
        out = builder_frame.copy()
        out["future_close"] = builder_frame["close"].shift(-1)
        return out

    assert causal_feature_check(frame, 60) is True
    assert causal_feature_check(frame, 60, feature_builder=leaky) is False


def test_training_from_trades_metadata_includes_trade_provenance() -> None:
    bars = _timed_bars(300)
    trades = [
        {
            "entry_time": bars[index]["utc_time"],
            "exit_time": bars[index + 5]["utc_time"],
            "net_pnl": 1.0 if index % 2 == 0 else -1.0,
        }
        for index in range(50, 250, 5)
    ]

    trained = train_model_from_trades(bars, trades, model_type="random_forest")
    metrics = trained.metrics
    assert "test_accuracy" in metrics
    assert metrics["n_test"] >= 2

    metadata = trained.metadata
    assert metadata["sample_kind"] == "trades"
    assert metadata["data"]["source"] == "trades"
    assert metadata["data"]["rows"] == len(trades)
    assert metadata["data"]["trades_start_utc"] is not None
    assert metadata["data"]["trades_end_utc"] is not None
    assert metadata["data"]["fingerprint"] == compute_training_fingerprint(
        bars, trades, sample_kind="trades"
    )
    assert metadata["split"]["n_test"] == int(metrics["n_test"])
    assert metadata["leakage"]["pass"] is True


def test_api_training_run_response_includes_metadata(client: TestClient) -> None:
    response = client.post(
        "/api/ml/training/runs",
        json={
            "symbol": "EURUSD",
            "timeframe": "M1",
            "bars": _bars(300),
            "model_type": "random_forest",
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert "test_accuracy" in body["metrics"]
    assert body["metadata"]["data"]["source"] == "bars"
    assert body["metadata"]["leakage"]["pass"] is True
    split = body["metadata"]["split"]
    assert split["test"][0] >= split["val"][1] + split["gap"]