from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class StrategyCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    type: str = Field(min_length=1, max_length=64)
    symbol: str = Field(min_length=1, max_length=128)
    timeframe: str = Field(min_length=1, max_length=16)
    parameters: dict[str, Any]
    enabled: bool
    allow_python_execution: bool = False


class StrategyUpdate(StrategyCreate):
    pass


class StrategyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    type: str
    symbol: str
    timeframe: str
    parameters: dict[str, Any]
    enabled: bool
    allow_python_execution: bool
    version: int
    created_at: datetime
    updated_at: datetime


class StrategyVersionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    version: int
    name: str
    type: str
    symbol: str
    timeframe: str
    parameters: dict[str, Any]
    enabled: bool
    created_at: datetime


class StrategyMeta(BaseModel):
    type: str
    label: str
    parameters: dict[str, Any]
    warmup_bars: int