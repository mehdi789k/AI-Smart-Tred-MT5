from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class SyncBarsRequest(BaseModel):
    symbol: str
    timeframe: str = "M1"
    start: datetime
    end: datetime
    offset_seconds: int = 0


class SyncBarsResponse(BaseModel):
    status: str
    bars: int
    last_utc: datetime | None
    error: str | None
    correlation_id: str


class DataStatusResponse(BaseModel):
    symbol: str
    timeframe: str
    last_utc: datetime | None
    last_success_at: datetime | None
    bars_fetched: int
    status: str
    error: str | None