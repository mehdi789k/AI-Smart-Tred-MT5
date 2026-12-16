from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.routes.auth import current_user
from app.core.db import get_db
from app.models import User
from app.schemas.scoring import (
    ScoreSnapshotCreate,
    ScoreSnapshotOut,
    WeightChangeCreate,
    WeightChangeOut,
    WeightSettingsOut,
)
from app.services import scoring_persistence as persistence
from app.services.scoring import ML_COMPONENTS, STRATEGY_COMPONENTS, ScoringWeights

router = APIRouter(prefix="/api/scores", tags=["scoring"])


def get_scoring_db():
    yield from get_db()


DbSession = Annotated[Session, Depends(get_scoring_db)]


def _shares_from_flat(
    flat_weights: dict[str, float], *, include_ml: bool
) -> dict[str, float]:
    keys = ML_COMPONENTS if include_ml else STRATEGY_COMPONENTS
    total = sum(flat_weights.get(key, 0.0) for key in keys)
    if total <= 0:
        return {key: 0.0 for key in keys}
    return {key: flat_weights.get(key, 0.0) / total for key in keys}


def _weights_out(
    weights: ScoringWeights,
    last_change: persistence.ScoreWeightChange | None,
) -> WeightSettingsOut:
    last = None
    if last_change is not None:
        last = WeightChangeOut(
            id=last_change.id,
            strategy_total=last_change.strategy_total,
            ml_total=last_change.ml_total,
            weights=last_change.weights,
            previous_weights=last_change.previous_weights,
            reason=last_change.reason,
            created_at=last_change.created_at,
        )
    return WeightSettingsOut(
        strategy_total=weights.strategy_total,
        ml_total=weights.ml_total,
        strategy_shares=dict(weights.strategy_shares),
        ml_shares=dict(weights.ml_shares),
        flat_weights=weights.flat(),
        last_change=last,
    )


def _weights_from_change(
    change: persistence.ScoreWeightChange,
) -> ScoringWeights:
    return ScoringWeights(
        strategy_total=change.strategy_total,
        ml_total=change.ml_total,
        strategy_shares=_shares_from_flat(change.weights, include_ml=False),
        ml_shares=_shares_from_flat(change.weights, include_ml=True),
    )


@router.post("", response_model=ScoreSnapshotOut, status_code=201)
def create_snapshot(
    user: Annotated[User, Depends(current_user)],
    payload: ScoreSnapshotCreate,
    db: DbSession,
) -> ScoreSnapshotOut:
    from app.services.scoring import MLMetrics, StrategyMetrics

    weights = (
        persistence.weights_from_payload(payload.weights)
        if payload.weights is not None
        else ScoringWeights()
    )
    config = (
        persistence.config_from_payload(payload.config)
        if payload.config is not None
        else persistence.DEFAULT_CONFIG
    )
    strategy = StrategyMetrics(
        expectancy_r=payload.strategy.expectancy_r,
        profit_factor=payload.strategy.profit_factor,
        max_drawdown_pct=payload.strategy.max_drawdown_pct,
        win_rate=payload.strategy.win_rate,
        sharpe=payload.strategy.sharpe,
        sortino=payload.strategy.sortino,
        trade_count=payload.strategy.trade_count,
        cost_sensitivity=payload.strategy.cost_sensitivity,
        freshness_days=payload.strategy.freshness_days,
    )
    ml = MLMetrics(
        confidence=payload.ml.confidence,
        precision=payload.ml.precision,
        recall=payload.ml.recall,
        calibration_error=payload.ml.calibration_error,
        drift=payload.ml.drift,
        sample_size=payload.ml.sample_size,
        freshness_days=payload.ml.freshness_days,
    )
    snapshot = persistence.snapshot_score(
        db,
        symbol=payload.symbol,
        timeframe=payload.timeframe,
        strategy_metrics=strategy,
        ml_metrics=ml,
        weights=weights,
        config=config,
        strategy_id=payload.strategy_id,
        backtest_run_id=payload.backtest_run_id,
        model_id=payload.model_id,
    )
    return ScoreSnapshotOut(
        id=snapshot.id,
        strategy_id=snapshot.strategy_id,
        backtest_run_id=snapshot.backtest_run_id,
        model_id=snapshot.model_id,
        symbol=snapshot.symbol,
        timeframe=snapshot.timeframe,
        strategy_score=snapshot.strategy_score,
        ml_score=snapshot.ml_score,
        score_total=snapshot.score_total,
        components=snapshot.components,
        weights=snapshot.weights,
        config=snapshot.config,
        created_at=snapshot.created_at,
    )


@router.get("", response_model=list[ScoreSnapshotOut])
def list_snapshots(
    user: Annotated[User, Depends(current_user)],
    db: DbSession,
    symbol: str | None = None,
    timeframe: str | None = None,
    limit: Annotated[int, Query(ge=1, le=persistence.MAX_SNAPSHOT_LIMIT)] = (
        persistence.DEFAULT_SNAPSHOT_LIMIT
    ),
) -> list[ScoreSnapshotOut]:
    snapshots = persistence.list_snapshots(
        db, symbol=symbol, timeframe=timeframe, limit=limit
    )
    return [
        ScoreSnapshotOut(
            id=item.id,
            strategy_id=item.strategy_id,
            backtest_run_id=item.backtest_run_id,
            model_id=item.model_id,
            symbol=item.symbol,
            timeframe=item.timeframe,
            strategy_score=item.strategy_score,
            ml_score=item.ml_score,
            score_total=item.score_total,
            components=item.components,
            weights=item.weights,
            config=item.config,
            created_at=item.created_at,
        )
        for item in snapshots
    ]


@router.get("/weights", response_model=WeightSettingsOut)
def get_weights(
    user: Annotated[User, Depends(current_user)],
    db: DbSession,
) -> WeightSettingsOut:
    last = persistence.latest_weight_change(db)
    if last is None:
        return _weights_out(ScoringWeights(), None)
    return _weights_out(_weights_from_change(last), last)


@router.post("/weights", response_model=WeightSettingsOut, status_code=201)
def update_weights(
    user: Annotated[User, Depends(current_user)],
    payload: WeightChangeCreate,
    db: DbSession,
) -> WeightSettingsOut:
    try:
        weights = persistence.weights_from_payload(payload.weights)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    change = persistence.record_weight_change(db, weights, reason=payload.reason)
    return _weights_out(_weights_from_change(change), change)