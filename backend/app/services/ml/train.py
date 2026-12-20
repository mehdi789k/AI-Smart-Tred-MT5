"""Model training with a hard artifact size guard (P5-T2).

The artifact (joblib blob with metadata) is serialized and size-checked BEFORE any
database row is written, so an oversized model can never leave a partial row.
"""

from __future__ import annotations

import hashlib
import io
import json
import platform
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

import joblib
import numpy as np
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
from ml.features import add_features, causal_feature_check
from ml.label import make_labels
from ml.split import time_series_split

MAX_MODEL_BYTES = 1024 * 1024  # 1 MiB
SCHEMA_VERSION = "1"
MODEL_TYPES = ("logistic_regression", "random_forest", "gradient_boosting")
FEATURE_CONFIG = {
    "fast": 10,
    "slow": 20,
    "atr_period": 14,
    "volatility_window": 20,
    "volume_window": 20,
}
LEAKAGE_CUTOFF_FRACTION = 0.5

_REQUIRED_BAR_COLUMNS = ("open", "high", "low", "close")


class ModelTooLargeError(ValueError):
    pass


class InsufficientTrainingDataError(ValueError):
    pass


class LeakageError(ValueError):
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


def _trade_entry_key(trade: dict[str, Any]):
    entry = pd.Timestamp(trade["entry_time"])
    if entry.tzinfo is None:
        return entry.tz_localize("UTC")
    return entry.tz_convert("UTC")


def _sorted_trades(trades: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return trades in entry-time order so splits are chronological."""
    return sorted(trades, key=_trade_entry_key)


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
    # The baseline classifier and its binary metrics use a two-class label:
    # a positive forward return is 1, everything else (flat/short) is 0.
    targets = (labels.loc[mask] > 0).astype("int64")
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


def _as_utc_timestamp(value: Any) -> pd.Timestamp | None:
    timestamp = pd.Timestamp(value)
    if timestamp is pd.NaT:
        return None
    if timestamp.tzinfo is None:
        return timestamp.tz_localize("UTC")
    return timestamp.tz_convert("UTC")


def _bar_range(
    bars: list[dict[str, Any]],
) -> tuple[str | None, str | None]:
    if not bars:
        return None, None
    frame = _bars_to_frame_with_time(bars)
    if "utc_time" not in frame.columns:
        return None, None
    times = pd.to_datetime(frame["utc_time"], utc=True, errors="coerce").dropna()
    if times.empty:
        return None, None
    return times.min().isoformat(), times.max().isoformat()


def _trade_range(
    trades: list[dict[str, Any]],
) -> tuple[str | None, str | None]:
    times: list[pd.Timestamp] = []
    for trade in trades:
        for key in ("entry_time", "exit_time"):
            value = trade.get(key)
            if value is not None:
                timestamp = _as_utc_timestamp(value)
                if timestamp is not None:
                    times.append(timestamp)
    if not times:
        return None, None
    return min(times).isoformat(), max(times).isoformat()


def _json_default(value: Any) -> Any:
    if isinstance(value, (datetime, pd.Timestamp)):
        return value.isoformat()
    if isinstance(value, np.generic):
        return value.item()
    return str(value)


def compute_training_fingerprint(
    bars: list[dict[str, Any]],
    trades: list[dict[str, Any]] | None = None,
    *,
    sample_kind: str = "bars",
) -> str:
    """Deterministic fingerprint for a training sample.

    Bars-only input matches the scheduler's historical fingerprint format so
    idempotency/unchanged-data checks keep working. Trade input includes both
    bars and trades so a trade label change produces a new run.
    """
    if trades is None and sample_kind == "bars":
        payload = json.dumps(
            bars, sort_keys=True, separators=(",", ":"), default=_json_default
        )
        return sha256(payload.encode("utf-8"))
    payload = {
        "sample_kind": sample_kind,
        "bars": bars,
        "trades": trades or [],
    }
    return sha256(
        json.dumps(
            payload, sort_keys=True, separators=(",", ":"), default=_json_default
        ).encode("utf-8")
    )


def _causal_cutoff(bars: list[dict[str, Any]]) -> int:
    if len(bars) < 3:
        return 0
    return max(0, min(len(bars) - 2, int(len(bars) * LEAKAGE_CUTOFF_FRACTION)))


def _causal_check(bars: list[dict[str, Any]], cutoff: int | None = None) -> bool:
    frame = _bars_to_frame_with_time(bars)
    if cutoff is None:
        cutoff = _causal_cutoff(bars)
    if cutoff < 0 or cutoff >= len(frame) - 1:
        return True
    return causal_feature_check(frame, cutoff, feature_builder=add_features, seed=0)


def build_trade_training_set(
    bars: list[dict[str, Any]],
    trades: list[dict[str, Any]],
) -> tuple[pd.DataFrame, pd.Series, list[str]]:
    """Build a trade-level training set from closed trades and their bars.

    Each sample is the feature row at the signal bar (the bar before a next-open
    fill, or the last bar before the entry); the label is 1 when the trade's
    net PnL is positive and 0 otherwise. Features remain causal because
    ``add_features`` only reads trailing windows. Trades without a matching bar
    are skipped; the caller should treat a small sample as a data problem, not
    as a successful model.
    """
    frame = _bars_to_frame_with_time(bars)
    if "utc_time" not in frame.columns:
        raise InsufficientTrainingDataError(
            "trade training requires bars with utc_time timestamps"
        )
    trades = _sorted_trades(trades)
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
        if position > 0 and times.iloc[position] == entry:
            # The backtest signal is generated on the bar before a next-open fill.
            position -= 1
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


def _split_indices(n_rows: int, *, horizon: int) -> dict[str, slice]:
    return time_series_split(
        n_rows,
        train_frac=0.6,
        val_frac=0.2,
        test_frac=0.2,
        purge=horizon,
        embargo=1,
    )


def _evaluate(
    model: Any,
    matrix: pd.DataFrame,
    targets: pd.Series,
    *,
    prefix: str,
) -> dict[str, float]:
    predictions = model.predict(matrix)
    return {
        f"{prefix}_accuracy": float(accuracy_score(targets, predictions)),
        f"{prefix}_precision": float(
            precision_score(targets, predictions, zero_division=0)
        ),
        f"{prefix}_recall": float(recall_score(targets, predictions, zero_division=0)),
        f"{prefix}_f1": float(f1_score(targets, predictions, zero_division=0)),
        f"n_{prefix}": float(len(targets)),
        f"{prefix}_positive_rate": float(targets.mean()),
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
    bars: list[dict[str, Any]] | None = None,
    trades: list[dict[str, Any]] | None = None,
    data_fingerprint: str | None = None,
    verify_leakage: bool = True,
    trained_by: str = "api",
) -> TrainedModel:
    if model_type not in MODEL_TYPES:
        raise ValueError(f"unsupported model_type: {model_type}")
    if horizon < 1:
        raise ValueError("horizon must be >= 1")

    try:
        splits = _split_indices(len(matrix), horizon=horizon)
    except ValueError as exc:
        raise InsufficientTrainingDataError(str(exc)) from exc

    train_slice, val_slice, test_slice = (
        splits["train"],
        splits["val"],
        splits["test"],
    )
    X_train, y_train = matrix.iloc[train_slice], targets.iloc[train_slice]
    X_val, y_val = matrix.iloc[val_slice], targets.iloc[val_slice]
    X_test, y_test = matrix.iloc[test_slice], targets.iloc[test_slice]
    if len(X_train) < 5 or len(X_val) < 2 or len(X_test) < 2:
        raise InsufficientTrainingDataError(
            "train/val/test split produced too few rows "
            f"(train={len(X_train)}, val={len(X_val)}, test={len(X_test)})"
        )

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

    val_metrics = _evaluate(model, X_val, y_val, prefix="val")
    test_metrics = _evaluate(model, X_test, y_test, prefix="test")
    baseline_train = float(max(y_train.mean(), 1.0 - y_train.mean()))
    baseline_test = float(max(y_test.mean(), 1.0 - y_test.mean()))

    metrics: dict[str, float] = {
        "accuracy": val_metrics["val_accuracy"],
        "precision": val_metrics["val_precision"],
        "recall": val_metrics["val_recall"],
        "f1": val_metrics["val_f1"],
        "n_val": val_metrics["n_val"],
        "positive_rate": float(y_train.mean()),
        "test_accuracy": test_metrics["test_accuracy"],
        "test_precision": test_metrics["test_precision"],
        "test_recall": test_metrics["test_recall"],
        "test_f1": test_metrics["test_f1"],
        "n_test": test_metrics["n_test"],
        "test_positive_rate": test_metrics["test_positive_rate"],
        "n_train": float(len(X_train)),
        "n_rows": float(len(matrix)),
        "baseline_accuracy": baseline_train,
        "test_baseline_accuracy": baseline_test,
        "overfit_gap": float(val_metrics["val_accuracy"] - baseline_train),
        "test_overfit_gap": float(test_metrics["test_accuracy"] - baseline_test),
    }

    leakage_ok = True
    if bars is not None and verify_leakage:
        leakage_ok = _causal_check(bars, _causal_cutoff(bars))
        if not leakage_ok:
            raise LeakageError("causal feature check failed")

    data_start, data_end = _bar_range(bars) if bars else (None, None)
    trade_start, trade_end = _trade_range(trades) if trades else (None, None)
    fingerprint = data_fingerprint or compute_training_fingerprint(
        bars or [], trades, sample_kind=sample_kind
    )
    feature_columns = list(matrix.columns)
    metadata: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "model_type": model_type,
        "sample_kind": sample_kind,
        "horizon": horizon,
        "threshold": threshold,
        "cost_bps": cost_bps,
        "feature_columns": feature_columns,
        "feature_config": FEATURE_CONFIG,
        "label_config": {
            "horizon": horizon,
            "threshold": threshold,
            "cost_bps": cost_bps,
            "positive_label": 1,
            "negative_label": 0,
        },
        "data": {
            "source": sample_kind,
            "rows": int(len(matrix)),
            "bars_start_utc": data_start,
            "bars_end_utc": data_end,
            "trades_start_utc": trade_start,
            "trades_end_utc": trade_end,
            "fingerprint": fingerprint,
        },
        "split": {
            "train": [int(train_slice.start), int(train_slice.stop)],
            "val": [int(val_slice.start), int(val_slice.stop)],
            "test": [int(test_slice.start), int(test_slice.stop)],
            "purge": int(horizon),
            "embargo": 1,
            "gap": int(horizon + 1),
            "n_train": int(len(X_train)),
            "n_val": int(len(X_val)),
            "n_test": int(len(X_test)),
            "selection_metric": "val_accuracy",
            "acceptance_metric": "test_accuracy",
        },
        "leakage": {
            "causal_features": bool(leakage_ok),
            "split_purge": True,
            "test_after_val": bool(
                int(test_slice.start) >= int(val_slice.stop) + horizon + 1
            ),
            "checks": [
                "future_shuffle_past_features",
                "labels_use_future_only",
                "purge_embargo_between_splits",
            ],
            "pass": bool(
                leakage_ok
                and int(test_slice.start) >= int(val_slice.stop) + horizon + 1
            ),
        },
        "provenance": {
            "trained_at": datetime.now(UTC).isoformat(),
            "trained_by": trained_by,
            "app_version": "1.0.0",
            "libraries": {
                "python": platform.python_version(),
                "sklearn": __import__("sklearn").__version__,
                "pandas": pd.__version__,
                "numpy": np.__version__,
            },
        },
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
    data_fingerprint: str | None = None,
    verify_leakage: bool = True,
    trained_by: str = "api",
) -> TrainedModel:
    """Train a baseline model on chronological train/val/test splits.

    The model is fit on train, selection uses val, and test is the held-out
    acceptance slice. Leakage is checked by rebuilding features on a frame whose
    later rows are permuted.

    Raises
    ------
    InsufficientTrainingDataError
        If bars are malformed or too few rows remain after NaN masking.
    LeakageError
        If the causal feature check fails.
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
        bars=bars,
        data_fingerprint=data_fingerprint,
        verify_leakage=verify_leakage,
        trained_by=trained_by,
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
    data_fingerprint: str | None = None,
    verify_leakage: bool = True,
    trained_by: str = "api",
) -> TrainedModel:
    """Train on closed-trade labels with features from each trade entry bar."""
    limit = MAX_MODEL_BYTES if max_model_bytes is None else max_model_bytes
    trades = _sorted_trades(trades)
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
        bars=bars,
        trades=trades,
        data_fingerprint=data_fingerprint,
        verify_leakage=verify_leakage,
        trained_by=trained_by,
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
    fingerprint = data_fingerprint or trained.metadata["data"]["fingerprint"]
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
        data_fingerprint=fingerprint,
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
    fingerprint = data_fingerprint or compute_training_fingerprint(
        bars, None, sample_kind="bars"
    )
    trained = train_model(
        bars,
        model_type=model_type,
        horizon=horizon,
        threshold=threshold,
        cost_bps=cost_bps,
        max_model_bytes=limit,
        data_fingerprint=fingerprint,
        trained_by="api",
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
        data_fingerprint=fingerprint,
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
    trades = _sorted_trades(trades)
    fingerprint = data_fingerprint or compute_training_fingerprint(
        bars, trades, sample_kind="trades"
    )
    trained = train_model_from_trades(
        bars,
        trades,
        model_type=model_type,
        horizon=horizon,
        threshold=threshold,
        cost_bps=cost_bps,
        max_model_bytes=limit,
        data_fingerprint=fingerprint,
        trained_by="api",
    )
    run = _persist_run(
        db,
        symbol=symbol,
        timeframe=timeframe,
        trained=trained,
        model_type=model_type,
        data_fingerprint=fingerprint,
    )
    return run, trained.artifact