from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class WorkerRunOut(BaseModel):
    id: int
    status: str
    started_at: datetime
    finished_at: datetime | None
    next_run_at: datetime | None
    exit_code: int | None
    equity: float | None
    strategies: int
    signals: int
    filled: int
    rejected: int
    skipped: int
    errors: int
    interval_seconds: int
    sync_error: str | None
    mt5_ready: bool | None
    stale: bool


class DataOut(BaseModel):
    symbol: str
    timeframe: str
    last_success_at: datetime | None
    last_utc: datetime | None
    age_seconds: int | None
    stale: bool
    status: str
    error: str | None


class DiskOut(BaseModel):
    path: str
    total_bytes: int
    free_bytes: int
    used_bytes: int
    used_percent: float
    ok: bool


class BackupOut(BaseModel):
    latest_id: str | None
    latest_created_at: datetime | None
    age_seconds: int | None
    count: int
    retention_days: int
    ok: bool


class ApiErrorsOut(BaseModel):
    last_hour: int
    total: int
    ok: bool


class TerminalOut(BaseModel):
    process: str
    running: bool
    ok: bool


class OpsAlert(BaseModel):
    level: str
    code: str
    message: str


class OpsStatus(BaseModel):
    generated_at: datetime
    worker: WorkerRunOut | None
    data: list[DataOut]
    disk: DiskOut
    backup: BackupOut
    api_errors: ApiErrorsOut
    mt5_terminal: TerminalOut
    alerts: list[OpsAlert]