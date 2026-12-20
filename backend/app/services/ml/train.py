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
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score
from sqlalchemy import select

from app.models.backtest import BacktestRun, BacktestTrade
from app.models.bar import Bar
from app.models.ml import MlTrainingRun
from app.models.paper import PaperTrade
from app.models.strategy import Strategy
from app.models.symbol import Symbol
from ml.features import add_features
from ml.label import make_labels
from ml.split import time_series_split

MAX_MODEL_BYTES = 1024 * 1024  # 1 MiB
SCHEMA_VERSION = "1"
MODEL_TYPES = ("logistic_regression", "random_forest", "gradient_boosting")

_REQUIRED_BAR_COLUMNS = ("open", "high", "low", "close")


class ModelTooLargeError(ValueError):
    pass


class InsufficientTrainingDataError(ValueError):
    pass


@dataclass
class TrainedModel:
    model: Any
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


def _bars_to_frame_with_time(bars: list[dict[str, Any]]) -> pd.DataFrame:
    frame = _bars_to_frame(bars)
    if "utc_time" in frame.columns:
        frame["utc_time"] = pd.to_datetime(frame["utc_time"], utc=True, errors="coerce")
    return frame


def build_trade_training_set(
    bars: list[dict[str, Any]],
    trades: list[dict[str, Any]],
) -> tuple[pd.DataFrame, pd.Series, list[str]]:
    """Build a trade-level training set from closed trades and their bars.

    Each sample is the feature row at (or just before) a trade entry; the label
    is 1 when the trade's net PnL is positive and 0 otherwise. Features remain
    causal because ``add_features`` only reads trailing windows. Trades without
    a matching bar are skipped; the caller should treat a small sample as a
    data problem, not as a successful model.
    """
    frame = _bars_to_frame_with_time(bars)
    if "utc_time" not in frame.columns:
        raise InsufficientTrainingDataError(
            "trade training requires bars with utc_time timestamps"
        )
    times = frame["utc_time"]
    features = add_features(frame)
    feature_columns = [column for column in features.columns if column not in frame.columns]

    rows: list[dict[str, float]] = []
    targets: list[int] = []
    for trade in trades:
        entry = pd.Timestamp(trade["entry_time"])
        if entry.tzinfo is None:
            entry = entry.tz_localize("UTC")
        else:
            entry = entry.tz_convert("UTC")
        position = int(times.searchsorted(entry, side="right")) - 1
        if position < 0:
            continue
        rows.append(features.iloc[position][feature_columns].astype(float).to_dict())
        targets.append(1 if float(trade["net_pnl"]) > 0 else 0)

    matrix = pd.DataFrame(rows, columns=feature_columns)
    target = pd.Series(targets, dtype="int64")
    mask = matrix.notna().all(axis=1) & target.notna()
    matrix = matrix.loc[mask]
    targets = target.loc[mask]
    if len(matrix) < 10:
        raise InsufficientTrainingDataError(
            f"need at least 10 closed trades with bars, got {len(matrix)}"
        )
    if matrix[targets == 0].empty or matrix[targets == 1].empty:
        raise InsufficientTrainingDataError("trades must contain both winners and losers")
    return matrix, targets, feature_columns


def load_bars(
    db,
    *,
    symbol: str,
    timeframe: str,
) -> list[dict[str, Any]]:
    symbol_row = db.execute(
        select(Symbol).where(Symbol.mt5_symbol == symbol)
    ).scalar_one_or_none()
    if symbol_row is None:
        raise InsufficientTrainingDataError(f"symbol not found: {symbol}")
    rows = db.execute(
        select(Bar)
        .where(Bar.symbol_id == symbol_row.id, Bar.timeframe == timeframe)
        .order_by(Bar.utc_time)
    ).scalars().all()
    return [
        {
            "utc_time": row.utc_time,
            "open": row.open,
            "high": row.high,
            "low": row.low,
            "close": row.close,
            "volume": row.volume,
        }
        for row in rows
    ]


def load_closed_trades(
    db,
    *,
    symbol: str,
    timeframe: str,
) -> list[dict[str, Any]]:
    """Load closed paper and backtest trades for one symbol/timeframe."""
    records: list[dict[str, Any]] = []

    paper_stmt = (
        select(PaperTrade, Strategy)
        .join(Strategy, PaperTrade.strategy_id == Strategy.id)
        .where(
            PaperTrade.symbol == symbol,
            Strategy.timeframe == timeframe,
            PaperTrade.exit_time.is_not(None),
        )
    )
    for trade, _strategy in db.execute(paper_stmt).all():
        records.append(
            {
                "entry_time": trade.entry_time,
                "exit_time": trade.exit_time,
                "net_pnl": float(trade.net_pnl),
                "source": "paper",
            }
        )

    backtest_stmt = (
        select(BacktestTrade, BacktestRun)
        .join(BacktestRun, BacktestTrade.run_id == BacktestRun.id)
        .where(
            BacktestRun.symbol == symbol,
            BacktestRun.timeframe == timeframe,
        )
    )
    for trade, _run in db.execute(backtest_stmt).all():
        records.append(
            {
                "entry_time": trade.entry_time,
                "exit_time": trade.exit_time,
                "net_pnl": float(trade.net_pnl),
                "source": "backtest",
            }
        )
    return records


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
    model: Any,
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


def _fit_model(
    matrix: pd.DataFrame,
    targets: pd.Series,
    *,
    model_type: str,
    horizon: int,
    threshold: float,
    cost_bps: float,
    sample_kind: str,
    max_model_bytes: int,
) -> TrainedModel:
    if model_type not in MODEL_TYPES:
        raise ValueError(f"unsupported model_type: {model_type}")
    if horizon < 1:
        raise ValueError("horizon must be >= 1")

    try:
        train_slice, val_slice = _split_indices(len(matrix), horizon=horizon)
    except ValueError as exc:
        raise InsufficientTrainingDataError(str(exc)) from exc

    X_train, y_train = matrix.iloc[train_slice], targets.iloc[train_slice]
    X_val, y_val = matrix.iloc[val_slice], targets.iloc[val_slice]
    if len(X_train) < 5 or len(X_val) < 2:
        raise InsufficientTrainingDataError("train/val split produced too few rows")

    if model_type == "logistic_regression":
        model = LogisticRegression(max_iter=1000)
    elif model_type == "random_forest":
        model = RandomForestClassifier(
            n_estimators=200,
            max_depth=5,
            random_state=42,
            n_jobs=1,
        )
    else:
        model = GradientBoostingClassifier(
            n_estimators=100,
            max_depth=2,
            random_state=42,
        )
    model.fit(X_train, y_train)

    metrics = _evaluate(model, X_val, y_val)
    baseline = float(max(y_train.mean(), 1.0 - y_train.mean()))
    metrics["baseline_accuracy"] = baseline
    metrics["overfit_gap"] = metrics["accuracy"] - baseline

    feature_columns = list(matrix.columns)
    metadata: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "model_type": model_type,
        "horizon": horizon,
        "threshold": threshold,
        "cost_bps": cost_bps,
        "sample_kind": sample_kind,
        "feature_columns": feature_columns,
        "n_train": int(len(X_train)),
        "n_val": int(len(X_val)),
        "train_rows": [int(train_slice.start), int(train_slice.stop)],
        "val_rows": [int(val_slice.start), int(val_slice.stop)],
        "sklearn_version": __import__("sklearn").__version__,
        "trained_at": datetime.now(UTC).isoformat(),
    }

    artifact = serialize_model(model, metadata, max_model_bytes=max_model_bytes)
    return TrainedModel(
        model=model,
        metrics=metrics,
        metadata=metadata,
        artifact=artifact,
        feature_columns=feature_columns,
    )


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
    matrix, targets, _feature_columns = build_training_set(
        bars,
        horizon=horizon,
        threshold=threshold,
        cost_bps=cost_bps,
    )
    return _fit_model(
        matrix,
        targets,
        model_type=model_type,
        horizon=horizon,
        threshold=threshold,
        cost_bps=cost_bps,
        sample_kind="bars",
        max_model_bytes=limit,
    )


def train_model_from_trades(
    bars: list[dict[str, Any]],
    trades: list[dict[str, Any]],
    *,
    model_type: str = "logistic_regression",
    horizon: int = 1,
    threshold: float = 0.0,
    cost_bps: float = 0.0,
    max_model_bytes: int | None = None,
) -> TrainedModel:
    """Train on closed-trade labels with features from each trade entry bar."""
    limit = MAX_MODEL_BYTES if max_model_bytes is None else max_model_bytes
    matrix, targets, _feature_columns = build_trade_training_set(bars, trades)
    return _fit_model(
        matrix,
        targets,
        model_type=model_type,
        horizon=horizon,
        threshold=threshold,
        cost_bps=cost_bps,
        sample_kind="trades",
        max_model_bytes=limit,
    )


def _persist_run(
    db,
    *,
    symbol: str,
    timeframe: str,
    trained: TrainedModel,
    model_type: str,
    data_fingerprint: str | None = None,
) -> MlTrainingRun:
    run = MlTrainingRun(
        symbol=symbol,
        timeframe=timeframe,
        model_type=model_type,
        feature_columns=list(trained.feature_columns),
        metrics=dict(trained.metrics),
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
    return run


def serialize_model(
    model: Any,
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


def train_and_persist_from_trades(
    db,
    *,
    symbol: str,
    timeframe: str,
    bars: list[dict[str, Any]],
    trades: list[dict[str, Any]],
    model_type: str = "logistic_regression",
    horizon: int = 1,
    threshold: float = 0.0,
    cost_bps: float = 0.0,
    max_model_bytes: int | None = None,
    data_fingerprint: str | None = None,
) -> tuple[MlTrainingRun, bytes]:
    """Train/register a completed run from closed trades and their bars."""
    limit = MAX_MODEL_BYTES if max_model_bytes is None else max_model_bytes
    trained = train_model_from_trades(
        bars,
        trades,
        model_type=model_type,
        horizon=horizon,
        threshold=threshold,
        cost_bps=cost_bps,
        max_model_bytes=limit,
    )
    run = _persist_run(
        db,
        symbol=symbol,
        timeframe=timeframe,
        trained=trained,
        model_type=model_type,
        data_fingerprint=data_fingerprint,
    )
    return run, trained.artifact