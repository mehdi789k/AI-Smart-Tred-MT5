from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class OptimizeRequest(BaseModel):
    strategy_id: int
    symbol: str = Field(min_length=1, max_length=128)
    timeframe: str = Field(min_length=1, max_length=16)
    start_time: datetime
    end_time: datetime
    parameter_grid: dict[str, list[Any]]
    in_sample_size: int = Field(default=100, ge=1)
    out_of_sample_size: int = Field(default=50, ge=1)
    step: int = Field(default=1, ge=1)
    purge_size: int = Field(default=0, ge=0)
    embargo_size: int = Field(default=0, ge=0)
    contract_size: float = Field(default=1.0, gt=0)
    spread: float = Field(default=0.0, ge=0)
    commission: float = Field(default=0.0, ge=0)
    swap: float = Field(default=0.0)
    slippage: float = Field(default=0.0, ge=0)
    metric: str = Field(default="expectancy", min_length=1)


class OptimizeResponse(BaseModel):
    best_params: dict[str, Any]
    best_metric: float
    windows: int
    out_of_sample_metrics: list[float] | None = None
    window_results: list[dict[str, Any]]