from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class SymbolSettingsBody(BaseModel):
    is_enabled: bool = True
    fixed_volume: float | None = Field(default=None, gt=0)
    risk_percent: float | None = Field(default=None, gt=0, le=100)
    order_type: Literal["market", "limit", "both"] = "market"
    timeout_seconds: int | None = Field(default=None, gt=0)
    break_even_trigger: float | None = None
    break_even_amount: float | None = None
    session_start: str = "00:00"
    session_end: str = "00:00"
    session_overnight: bool = False
    weekdays: list[int] = Field(default_factory=lambda: [0, 1, 2, 3, 4, 5])
    max_hold_seconds: int | None = Field(default=None, gt=0)
    allow_short: bool = True
    contract_size: float = Field(default=1.0, gt=0)
    volume_min: float = Field(default=0.01, gt=0)
    volume_max: float = Field(default=100.0, gt=0)
    volume_step: float = Field(default=0.01, gt=0)


class SymbolSettingsPatch(BaseModel):
    is_enabled: bool | None = None
    fixed_volume: float | None = Field(default=None, gt=0)
    risk_percent: float | None = Field(default=None, gt=0, le=100)
    order_type: Literal["market", "limit", "both"] | None = None
    timeout_seconds: int | None = Field(default=None, gt=0)
    break_even_trigger: float | None = None
    break_even_amount: float | None = None
    session_start: str | None = None
    session_end: str | None = None
    session_overnight: bool | None = None
    weekdays: list[int] | None = None
    max_hold_seconds: int | None = Field(default=None, gt=0)
    allow_short: bool | None = None
    contract_size: float | None = Field(default=None, gt=0)
    volume_min: float | None = Field(default=None, gt=0)
    volume_max: float | None = Field(default=None, gt=0)
    volume_step: float | None = Field(default=None, gt=0)


class SymbolSettingsIn(SymbolSettingsBody):
    pass


class SymbolSettingsOut(BaseModel):
    symbol: str
    is_enabled: bool
    fixed_volume: float | None
    risk_percent: float | None
    order_type: str
    timeout_seconds: int | None
    break_even_trigger: float | None
    break_even_amount: float | None
    session_start: str
    session_end: str
    session_overnight: bool
    weekdays: list[int]
    max_hold_seconds: int | None
    allow_short: bool
    contract_size: float
    volume_min: float
    volume_max: float
    volume_step: float