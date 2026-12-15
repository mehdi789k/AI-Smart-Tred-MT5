"""Persist scoring snapshots and audit weight changes (P6-T2).

Snapshots are immutable: components, weights, and total are stored at creation
time, so later weight changes never rewrite history.
"""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.scoring import ScoreSnapshot, ScoreWeightChange
from app.schemas.scoring import ScoringConfigIn, ScoringWeightsIn
from app.services.scoring import (
    DEFAULT_CONFIG,
    DEFAULT_WEIGHTS,
    ScoringConfig,
    ScoringWeights,
    score,
)

MAX_SNAPSHOT_LIMIT = 200
DEFAULT_SNAPSHOT_LIMIT = 50


class SnapshotLimitError(ValueError):
    pass


def _weights_from_input(payload: ScoringWeightsIn) -> ScoringWeights:
    return ScoringWeights(
        strategy_total=payload.strategy_total,
        ml_total=payload.ml_total,
        strategy_shares=payload.strategy_shares,
        ml_shares=payload.ml_shares,
    )


def _config_from_input(payload: ScoringConfigIn) -> ScoringConfig:
    return ScoringConfig(
        min_strategy_trades=payload.min_strategy_trades,
        min_ml_samples=payload.min_ml_samples,
        max_freshness_days=payload.max_freshness_days,
        max_drawdown_budget=payload.max_drawdown_budget,
        max_calibration_error=payload.max_calibration_error,
        max_drift=payload.max_drift,
    )


def _config_as_dict(config: ScoringConfig) -> dict[str, Any]:
    return asdict(config)


def snapshot_score(
    db: Session,
    *,
    symbol: str,
    timeframe: str,
    strategy_metrics,
    ml_metrics,
    weights: ScoringWeights | None = None,
    config: ScoringConfig | None = None,
    strategy_id: int | None = None,
    backtest_run_id: int | None = None,
    model_id: int | None = None,
) -> ScoreSnapshot:
    weights = weights or DEFAULT_WEIGHTS
    config = config or DEFAULT_CONFIG
    result = score(
        strategy_metrics,
        ml_metrics,
        weights=weights,
        config=config,
    )
    snapshot = ScoreSnapshot(
        strategy_id=strategy_id,
        backtest_run_id=backtest_run_id,
        model_id=model_id,
        symbol=symbol,
        timeframe=timeframe,
        strategy_score=result.strategy_score,
        ml_score=result.ml_score,
        score_total=result.score_total,
        components=dict(result.components),
        weights=dict(result.weights),
        config=_config_as_dict(config),
    )
    db.add(snapshot)
    db.commit()
    db.refresh(snapshot)
    return snapshot


def list_snapshots(
    db: Session,
    *,
    symbol: str | None = None,
    timeframe: str | None = None,
    limit: int = DEFAULT_SNAPSHOT_LIMIT,
) -> list[ScoreSnapshot]:
    if not 1 <= limit <= MAX_SNAPSHOT_LIMIT:
        raise SnapshotLimitError(
            f"limit must be between 1 and {MAX_SNAPSHOT_LIMIT}, got {limit}"
        )
    statement = select(ScoreSnapshot).order_by(ScoreSnapshot.id.desc()).limit(limit)
    if symbol is not None:
        statement = statement.where(ScoreSnapshot.symbol == symbol)
    if timeframe is not None:
        statement = statement.where(ScoreSnapshot.timeframe == timeframe)
    return list(db.execute(statement).scalars().all())


def record_weight_change(
    db: Session,
    weights: ScoringWeights,
    *,
    reason: str | None = None,
) -> ScoreWeightChange:
    previous = db.execute(
        select(ScoreWeightChange).order_by(ScoreWeightChange.id.desc()).limit(1)
    ).scalars().first()
    change = ScoreWeightChange(
        strategy_total=weights.strategy_total,
        ml_total=weights.ml_total,
        weights=weights.flat(),
        previous_weights=dict(previous.weights) if previous is not None else {},
        reason=reason,
    )
    db.add(change)
    db.commit()
    db.refresh(change)
    return change


def latest_weight_change(db: Session) -> ScoreWeightChange | None:
    return db.execute(
        select(ScoreWeightChange).order_by(ScoreWeightChange.id.desc()).limit(1)
    ).scalars().first()


def weights_from_payload(payload: ScoringWeightsIn) -> ScoringWeights:
    return _weights_from_input(payload)


def config_from_payload(payload: ScoringConfigIn) -> ScoringConfig:
    return _config_from_input(payload)