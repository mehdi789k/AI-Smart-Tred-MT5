"""Inference with the active model and decision provenance (P5-T5).

Rules:
- only the active model for (symbol, timeframe) is used;
- prediction failures and schema mismatches are explicit, never silent;
- a decision without an evaluated model is filtered (fail-closed) and is NOT
  counted as a disagreement;
- provenance (model id/version, side, score, confidence, reason) is persisted
  on the decision row.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.decision import Decision
from app.models.ml import MlModel
from app.models.strategy import Strategy
from app.services.ml.train import (
    SCHEMA_VERSION,
    deserialize_model,
)
from ml.features import add_features


class PredictionUnavailableError(RuntimeError):
    pass


@dataclass(frozen=True)
class Prediction:
    evaluated: bool
    side: str | None
    score: float | None
    confidence: float | None
    reason: str
    model_id: int | None = None
    model_version: int | None = None


def predict_artifact(
    artifact: bytes,
    feature_columns: list[str],
    bars: list[dict[str, Any]],
    *,
    threshold: float = 0.5,
    max_model_bytes: int = 1024 * 1024,
) -> tuple[str, float, float, str]:
    """Predict the next-bar side from a tail of bars using a serialized model."""
    payload = deserialize_model(artifact, max_model_bytes=max_model_bytes)
    metadata = payload.get("metadata") or {}
    if metadata.get("schema_version") != SCHEMA_VERSION:
        raise PredictionUnavailableError(
            f"unsupported schema_version {metadata.get('schema_version')!r}"
        )
    model = payload["model"]
    frame = pd.DataFrame(bars)
    if frame.empty:
        raise PredictionUnavailableError("no bars supplied")
    features = add_features(frame)
    missing = [column for column in feature_columns if column not in features.columns]
    if missing:
        raise PredictionUnavailableError(f"missing feature columns: {missing}")
    row = features[feature_columns].astype(float).iloc[[-1]]
    if row.isna().any().any():
        raise PredictionUnavailableError("insufficient history to compute features")

    probabilities = model.predict_proba(row)[0]
    classes = list(model.classes_)
    if 1 not in classes:
        raise PredictionUnavailableError("model has no positive class")
    p_up = float(probabilities[classes.index(1)])
    side = "buy" if p_up >= threshold else "sell"
    score = p_up if side == "buy" else 1.0 - p_up
    confidence = abs(p_up - 0.5) * 2.0
    reason = f"p_up={p_up:.6f} threshold={threshold:.2f} side={side}"
    return side, score, confidence, reason


def predict_active(
    db: Session,
    *,
    symbol: str,
    timeframe: str,
    bars: list[dict[str, Any]],
    model_id: int | None = None,
) -> Prediction:
    statement = select(MlModel).where(
        MlModel.symbol == symbol,
        MlModel.timeframe == timeframe,
    )
    if model_id is not None:
        statement = statement.where(MlModel.id == model_id)
    else:
        statement = statement.where(MlModel.is_active.is_(True))
    statement = statement.order_by(MlModel.version.desc()).limit(1)
    model = db.execute(statement).scalars().first()
    if model is None:
        return Prediction(
            evaluated=False,
            side=None,
            score=None,
            confidence=None,
            reason="no_active_model",
        )
    try:
        side, score, confidence, reason = predict_artifact(
            model.artifact, list(model.feature_columns), bars
        )
    except Exception as exc:  # noqa: BLE001 - surfaced, never swallowed silently
        return Prediction(
            evaluated=False,
            side=None,
            score=None,
            confidence=None,
            reason=f"model_unavailable: {type(exc).__name__}: {exc}",
            model_id=model.id,
            model_version=model.version,
        )
    return Prediction(
        evaluated=True,
        side=side,
        score=score,
        confidence=confidence,
        reason=reason,
        model_id=model.id,
        model_version=model.version,
    )


def record_decision(
    db: Session,
    *,
    strategy: Strategy,
    symbol: str,
    timeframe: str,
    bar_time: datetime,
    strategy_side: str,
    bars: list[dict[str, Any]],
) -> Decision:
    prediction = predict_active(
        db, symbol=symbol, timeframe=timeframe, bars=bars
    )
    # Fail-closed: without an evaluated model the trade is filtered, and it is
    # never recorded as a disagreement (there is no prediction to disagree).
    filtered = (not prediction.evaluated) or (
        prediction.evaluated and prediction.side != strategy_side
    )
    if not prediction.evaluated:
        reason = prediction.reason
    elif prediction.side == strategy_side:
        reason = f"ml_ok: {prediction.reason}"
    else:
        reason = f"ml_vetoed: {prediction.reason}"

    decision = Decision(
        strategy_id=strategy.id,
        symbol=symbol,
        timeframe=timeframe,
        bar_time=bar_time,
        strategy_side=strategy_side,
        ml_side=prediction.side,
        ml_score=prediction.score,
        ml_confidence=prediction.confidence,
        ml_reason=reason,
        ml_evaluated=prediction.evaluated,
        ml_filtered=filtered,
        model_id=prediction.model_id,
        model_version=prediction.model_version,
    )
    db.add(decision)
    db.commit()
    db.refresh(decision)
    return decision


def count_disagreements(db: Session, *, symbol: str, timeframe: str) -> int:
    """Count evaluated decisions where ML sided against the strategy.

    Rows that were never evaluated (missing/failed model) are excluded by
    construction: they carry ``ml_evaluated = false``.
    """
    statement = (
        select(Decision.id)
        .where(
            Decision.symbol == symbol,
            Decision.timeframe == timeframe,
            Decision.ml_evaluated.is_(True),
            Decision.ml_side.is_not(None),
            Decision.ml_side != Decision.strategy_side,
        )
        .limit(1)
    )
    return 1 if db.execute(statement).first() is not None else 0