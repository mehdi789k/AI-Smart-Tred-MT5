from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class RiskStateOut(BaseModel):
    id: int
    strategy_id: int
    account_login: str
    account_server: str
    day_key: str
    day_start_equity: float
    daily_peak_equity: float
    total_peak_equity: float
    reset_count: int
    created_at: datetime
    updated_at: datetime


class RiskEventOut(BaseModel):
    id: int
    strategy_id: int
    account_login: str
    account_server: str
    event_type: str
    reason: str
    actor: str
    day_key: str
    before: dict
    after: dict
    created_at: datetime


class ResetRequest(BaseModel):
    strategy_id: int
    account_login: str = Field(min_length=1, max_length=32)
    account_server: str = Field(min_length=1, max_length=64)
    mode: str = Field(pattern="^(daily|total)$")
    day_key: str = Field(min_length=1, max_length=32)
    equity: float = Field(gt=0)
    reason: str = Field(min_length=1, max_length=512)
    actor: str = Field(min_length=1, max_length=128)


class ResetResultOut(BaseModel):
    accepted: bool
    warning: bool
    locked: bool
    state: RiskStateOut
    event: RiskEventOut | None = None
