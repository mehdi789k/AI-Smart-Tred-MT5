from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class ExternalSignal(BaseModel):
    time: datetime
    signal: Literal["buy", "sell", "none"]


class BacktestCreate(BaseModel):
    strategy_id: int
    symbol: str = Field(min_length=1, max_length=128)
    timeframe: str = Field(min_length=1, max_length=16)
    start_time: datetime
    end_time: datetime
    contract_size: float = 1.0
    spread: float = 0.0
    commission: float = 0.0
    swap: float = 0.0
    slippage: float = 0.0
    signal_source: Literal["strategy", "external"] = "strategy"
    external_signals: list[ExternalSignal] = []


class BacktestTradeResponse(BaseModel):
    side: Literal["long", "short"]
    entry_time: datetime
    entry_price: float
    exit_time: datetime
    exit_price: float
    bars_held: int
    gross_pnl: float
    contract_size: float
    costs: float
    net_pnl: float


class BacktestEquityPointResponse(BaseModel):
    time: datetime
    equity: float


class BacktestRunBase(BaseModel):
    id: int
    strategy_id: int
    symbol: str
    timeframe: str
    start_time: datetime
    end_time: datetime
    status: Literal["running", "succeeded", "failed"]
    final_equity: float | None
    trade_count: int
    win_rate: float | None
    net_profit: float | None
    assumptions: dict[str, Any]
    error: str | None
    created_at: datetime
    updated_at: datetime


class BacktestRunSummary(BacktestRunBase):
    pass


class BacktestRunDetail(BacktestRunBase):
    trades: list[BacktestTradeResponse]
    equity_curve: list[BacktestEquityPointResponse]