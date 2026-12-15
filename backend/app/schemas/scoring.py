from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class StrategyMetricsIn(BaseModel):
    expectancy_r: float
    profit_factor: float | None = None
    max_drawdown_pct: float | None = None
    win_rate: float
    sharpe: float | None = None
    sortino: float | None = None
    trade_count: int = Field(ge=0)
    cost_sensitivity: float = Field(ge=0.0, le=1.0)
    freshness_days: float | None = None


class MLMetricsIn(BaseModel):
    confidence: float = Field(ge=0.0, le=1.0)
    precision: float | None = Field(default=None, ge=0.0, le=1.0)
    recall: float | None = Field(default=None, ge=0.0, le=1.0)
    calibration_error: float | None = None
    drift: float | None = None
    sample_size: int = Field(ge=0)
    freshness_days: float | None = None


class ScoringWeightsIn(BaseModel):
    strategy_total: float
    ml_total: float
    strategy_shares: dict[str, float]
    ml_shares: dict[str, float]


class ScoringConfigIn(BaseModel):
    min_strategy_trades: int = Field(default=30, ge=0)
    min_ml_samples: int = Field(default=30, ge=0)
    max_freshness_days: float = Field(default=30.0, gt=0)
    max_drawdown_budget: float = Field(default=0.30, gt=0)
    max_calibration_error: float = Field(default=0.25, gt=0)
    max_drift: float = Field(default=0.20, gt=0)


class ScoreSnapshotCreate(BaseModel):
    symbol: str
    timeframe: str
    strategy: StrategyMetricsIn
    ml: MLMetricsIn
    strategy_id: int | None = None
    backtest_run_id: int | None = None
    model_id: int | None = None
    weights: ScoringWeightsIn | None = None
    config: ScoringConfigIn | None = None


class ScoreSnapshotOut(BaseModel):
    id: int
    strategy_id: int | None
    backtest_run_id: int | None
    model_id: int | None
    symbol: str
    timeframe: str
    strategy_score: float
    ml_score: float
    score_total: float
    components: dict[str, float]
    weights: dict[str, float]
    config: dict[str, Any]
    created_at: datetime


class WeightChangeOut(BaseModel):
    id: int
    strategy_total: float
    ml_total: float
    weights: dict[str, float]
    previous_weights: dict[str, float]
    reason: str | None
    created_at: datetime


class WeightSettingsOut(BaseModel):
    strategy_total: float
    ml_total: float
    strategy_shares: dict[str, float]
    ml_shares: dict[str, float]
    flat_weights: dict[str, float]
    last_change: WeightChangeOut | None = None


class WeightChangeCreate(BaseModel):
    weights: ScoringWeightsIn
    reason: str | None = None