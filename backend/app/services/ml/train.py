"""Model training with a hard artifact size guard (P5-T2).

The artifact (joblib blob with metadata) is serialized and size-checked BEFORE any
database row is written, so an oversized model can never leave a partial row.
"""

from __future__ import annotations

import hashlib
import io
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

import joblib
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score

from app.models.ml import MlTrainingRun
from ml.features import add_features
from ml.label import make_labels
from ml.split import time_series_split

MAX_MODEL_BYTES = 1024 * 1024  # 1 MiB
SCHEMA_VERSION = "1"

_REQUIRED_BAR_COLUMNS = ("open", "high", "low", "close")


class ModelTooLargeError(ValueError):
    pass


class InsufficientTrainingDataError(ValueError):
    pass


@dataclass
class TrainedModel:
    model: LogisticRegression
    metrics: dict[str, float]
    metadata: dict[str, Any]
    artifact: bytes
    feature_columns: list[str]


def _bars_to_frame(bars: list[dict[str, Any]]) -> pd.DataFrame:
    frame = pd.DataFrame(bars)
    missing = [column for column in _REQUIRED_BAR_COLUMNS if column not in frame.columns]
    if missing:
        raise InsufficientTrainingDataError(f"bars missing columns: {missing}")
    return frame


def build_training_set(
    bars: list[dict[str, Any]],
    *,
    horizon: int = 1,
    threshold: float = 0.0,
    cost_bps: float = 0.0,
) -> tuple[pd.DataFrame, pd.Series, list[str]]:
    frame = _bars_to_frame(bars)
    features = add_features(frame)
    labels = make_labels(
        features["close"],
        horizon=horizon,
        threshold=threshold,
        cost_bps=cost_bps,
    )
    feature_columns = [column for column in features.columns if column not in frame.columns]

    matrix = features[feature_columns].astype(float)
    mask = matrix.notna().all(axis=1) & labels.notna()
    matrix = matrix.loc[mask]
    targets = labels.loc[mask].astype(int)
    if len(matrix) < 10:
        raise InsufficientTrainingDataError(
            f"need at least 10 usable rows, got {len(matrix)}"
        )
    return matrix, targets, feature_columns


def _split_indices(n_rows: int, *, horizon: int) -> tuple[slice, slice]:
    splits = time_series_split(
        n_rows,
        train_frac=0.6,
        val_frac=0.2,
        test_frac=0.2,
        purge=horizon,
        embargo=1,
    )
    return splits["train"], splits["val"]


def _evaluate(
    model: LogisticRegression,
    matrix: pd.DataFrame,
    targets: pd.Series,
) -> dict[str, float]:
    predictions = model.predict(matrix)
    return {
        "accuracy": float(accuracy_score(targets, predictions)),
        "precision": float(precision_score(targets, predictions, zero_division=0)),
        "recall": float(recall_score(targets, predictions, zero_division=0)),
        "f1": float(f1_score(targets, predictions, zero_division=0)),
        "n_val": int(len(targets)),
        "positive_rate": float(targets.mean()),
    }


def train_model(
    bars: list[dict[str, Any]],
    *,
    model_type: str = "logistic_regression",
    horizon: int = 1,
    threshold: float = 0.0,
    cost_bps: float = 0.0,
    max_model_bytes: int | None = None,
) -> TrainedModel:
    """Train a baseline model on a chronological train/val split.

    Raises
    ------
    InsufficientTrainingDataError
        If bars are malformed or too few rows remain after NaN masking.
    ValueError
        If ``model_type`` is unsupported.
    ModelTooLargeError
        If the serialized artifact exceeds ``max_model_bytes`` (or the default).
    """
    limit = MAX_MODEL_BYTES if max_model_bytes is None else max_model_bytes
    if model_type != "logistic_regression":
        raise ValueError(f"unsupported model_type: {model_type}")
    if horizon < 1:
        raise ValueError("horizon must be >= 1")

    matrix, targets, feature_columns = build_training_set(
        bars,
        horizon=horizon,
        threshold=threshold,
        cost_bps=cost_bps,
    )
    try:
        train_slice, val_slice = _split_indices(len(matrix), horizon=horizon)
    except ValueError as exc:
        raise InsufficientTrainingDataError(str(exc)) from exc

    X_train, y_train = matrix.iloc[train_slice], targets.iloc[train_slice]
    X_val, y_val = matrix.iloc[val_slice], targets.iloc[val_slice]
    if len(X_train) < 5 or len(X_val) < 2:
        raise InsufficientTrainingDataError("train/val split produced too few rows")

    model = LogisticRegression(max_iter=1000)
    model.fit(X_train, y_train)

    metrics = _evaluate(model, X_val, y_val)
    baseline = float(max(y_train.mean(), 1.0 - y_train.mean()))
    metrics["baseline_accuracy"] = baseline
    metrics["overfit_gap"] = metrics["accuracy"] - baseline

    metadata: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "model_type": model_type,
        "horizon": horizon,
        "threshold": threshold,
        "cost_bps": cost_bps,
        "feature_columns": feature_columns,
        "n_train": int(len(X_train)),
        "n_val": int(len(X_val)),
        "train_rows": [int(train_slice.start), int(train_slice.stop)],
        "val_rows": [int(val_slice.start), int(val_slice.stop)],
        "sklearn_version": __import__("sklearn").__version__,
        "trained_at": datetime.now(UTC).isoformat(),
    }

    artifact = serialize_model(model, metadata, max_model_bytes=limit)
    return TrainedModel(
        model=model,
        metrics=metrics,
        metadata=metadata,
        artifact=artifact,
        feature_columns=feature_columns,
    )


def serialize_model(
    model: LogisticRegression,
    metadata: dict[str, Any],
    *,
    max_model_bytes: int = MAX_MODEL_BYTES,
) -> bytes:
    buffer = io.BytesIO()
    joblib.dump({"model": model, "metadata": metadata}, buffer, protocol=5)
    blob = buffer.getvalue()
    if len(blob) > max_model_bytes:
        raise ModelTooLargeError(
            f"artifact size {len(blob)} bytes exceeds limit {max_model_bytes}"
        )
    return blob


def deserialize_model(
    blob: bytes,
    *,
    max_model_bytes: int = MAX_MODEL_BYTES,
) -> dict[str, Any]:
    if len(blob) > max_model_bytes:
        raise ModelTooLargeError(
            f"artifact size {len(blob)} bytes exceeds limit {max_model_bytes}"
        )
    payload = joblib.load(io.BytesIO(blob))
    if not isinstance(payload, dict) or "model" not in payload or "metadata" not in payload:
        raise ValueError("artifact is missing model/metadata")
    return payload


def sha256(blob: bytes) -> str:
    return hashlib.sha256(blob).hexdigest()


def train_and_persist(
    db,
    *,
    symbol: str,
    timeframe: str,
    bars: list[dict[str, Any]],
    model_type: str = "logistic_regression",
    horizon: int = 1,
    threshold: float = 0.0,
    cost_bps: float = 0.0,
    max_model_bytes: int | None = None,
    data_fingerprint: str | None = None,
) -> tuple[MlTrainingRun, bytes]:
    """Train, serialize, and persist a completed run. Returns (row, artifact)."""
    limit = MAX_MODEL_BYTES if max_model_bytes is None else max_model_bytes
    trained = train_model(
        bars,
        model_type=model_type,
        horizon=horizon,
        threshold=threshold,
        cost_bps=cost_bps,
        max_model_bytes=limit,
    )

    # Serialization happened above; only now is a row created.
    run = MlTrainingRun(
        symbol=symbol,
        timeframe=timeframe,
        model_type=model_type,
        feature_columns=trained.feature_columns,
        metrics=trained.metrics,
        artifact_sha256=sha256(trained.artifact),
        artifact_bytes=len(trained.artifact),
        artifact=trained.artifact,
        status="completed",
        error=None,
        data_fingerprint=data_fingerprint,
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    return run, trained.artifact