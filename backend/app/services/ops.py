"""Operational status/health report (P8-T4.2)."""

from __future__ import annotations

import os
import shutil
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import func, select

from app.core.config import Settings
from app.models import ApiError, DataSyncState, Symbol, WorkerRun
from app.schemas.ops import (
    ApiErrorsOut,
    BackupOut,
    DataOut,
    DiskOut,
    OpsAlert,
    OpsStatus,
    TerminalOut,
    WorkerRunOut,
)
from app.services.backup import list_backups

TERMINAL_PROCESS = "terminal64.exe"
TIMEFRAME_SECONDS = {
    "M1": 60,
    "M5": 300,
    "M15": 900,
    "M30": 1800,
    "H1": 3600,
    "H4": 14400,
    "D1": 86400,
    "W1": 604800,
    "MN1": 2592000,
}
FRESHNESS_EXTRA_SECONDS = 900
WORKER_STALE_MIN_SECONDS = 600
BACKUP_STALE_SECONDS = 26 * 60 * 60
DISK_WARN_PERCENT = 85.0
DISK_CRITICAL_PERCENT = 95.0
DISK_MIN_FREE_BYTES = 5 * 1024**3
DISK_CRITICAL_FREE_BYTES = 1 * 1024**3
API_ERROR_WARN = 1
API_ERROR_CRITICAL = 10


def _aware(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def _age_seconds(value: datetime | None, now: datetime) -> int | None:
    value = _aware(value)
    if value is None:
        return None
    return int((now - value).total_seconds())


def _timeframe_seconds(timeframe: str) -> int:
    return TIMEFRAME_SECONDS.get(timeframe, 3600)


def _freshness_threshold(timeframe: str) -> int:
    return _timeframe_seconds(timeframe) * 2 + FRESHNESS_EXTRA_SECONDS


def _terminal_running() -> bool:
    """Read-only check for the MT5 terminal process (no initialize/attach)."""

    if os.name != "nt":
        return False
    try:
        proc = subprocess.run(
            ["tasklist", "/FI", "IMAGENAME eq terminal64.exe", "/NH"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return "terminal64.exe" in (proc.stdout or "").lower()


def _disk_usage(path: Path) -> tuple[int, int, int]:
    usage = shutil.disk_usage(str(path))
    return usage.total, usage.free, usage.used


def _worker_status(
    run: WorkerRun | None, now: datetime
) -> tuple[WorkerRunOut | None, list[OpsAlert]]:
    if run is None:
        return None, [
            OpsAlert(
                level="warning",
                code="worker_never_run",
                message="No worker run has been recorded yet.",
            )
        ]

    started = _aware(run.started_at)
    finished = _aware(run.finished_at)
    interval = max(1, int(run.interval_seconds or 60))
    stale_window = max(WORKER_STALE_MIN_SECONDS, interval * 3)
    next_run: datetime | None
    if finished is None:
        age = _age_seconds(started, now)
        stale = age is None or age > stale_window
        next_run = (started + timedelta(seconds=interval)) if started and not stale else None
    else:
        age = _age_seconds(finished, now)
        stale = age is None or age > stale_window
        next_run = None if stale else finished + timedelta(seconds=interval)

    alerts: list[OpsAlert] = []
    if run.status == "error" or int(run.errors or 0) > 0:
        alerts.append(
            OpsAlert(
                level="critical",
                code="worker_error",
                message=f"Latest worker run failed with {run.errors} error(s).",
            )
        )
    elif run.status == "skipped_lock":
        alerts.append(
            OpsAlert(
                level="info",
                code="worker_locked",
                message="Latest cycle skipped because another runner holds the lock.",
            )
        )
    if stale:
        alerts.append(
            OpsAlert(
                level="critical",
                code="worker_stale",
                message=(
                    "Latest worker run is older than the freshness window; "
                    "check whether the worker process is running."
                ),
            )
        )

    return (
        WorkerRunOut(
            id=int(run.id),
            status=str(run.status),
            started_at=started or now,
            finished_at=finished,
            next_run_at=next_run,
            exit_code=run.exit_code,
            equity=run.equity,
            strategies=int(run.strategies or 0),
            signals=int(run.signals or 0),
            filled=int(run.filled or 0),
            rejected=int(run.rejected or 0),
            skipped=int(run.skipped or 0),
            errors=int(run.errors or 0),
            interval_seconds=interval,
            sync_error=run.sync_error,
            mt5_ready=run.mt5_ready,
            stale=bool(stale),
        ),
        alerts,
    )


def _data_rows(db, now: datetime) -> list[DataOut]:
    rows = db.execute(
        select(DataSyncState, Symbol)
        .join(Symbol, Symbol.id == DataSyncState.symbol_id)
        .order_by(Symbol.mt5_symbol, DataSyncState.timeframe)
    ).all()
    result: list[DataOut] = []
    for state, symbol in rows:
        reference = _aware(state.last_success_at or state.last_utc)
        age = _age_seconds(reference, now)
        stale = reference is None or (
            age is not None and age > _freshness_threshold(state.timeframe)
        )
        result.append(
            DataOut(
                symbol=symbol.mt5_symbol,
                timeframe=state.timeframe,
                last_success_at=state.last_success_at,
                last_utc=state.last_utc,
                age_seconds=age,
                stale=bool(stale),
                status=str(state.status),
                error=state.error,
            )
        )
    return result


def _data_alerts(data: list[DataOut]) -> list[OpsAlert]:
    alerts: list[OpsAlert] = []
    for row in data:
        if row.status in {"error", "failed"}:
            alerts.append(
                OpsAlert(
                    level="critical",
                    code="data_error",
                    message=f"{row.symbol}/{row.timeframe} sync is in error state.",
                )
            )
        elif row.stale:
            alerts.append(
                OpsAlert(
                    level="warning",
                    code="data_stale",
                    message=(
                        f"{row.symbol}/{row.timeframe} data is stale "
                        f"({row.age_seconds}s since last success)."
                    ),
                )
            )
    return alerts


def _disk_out(settings: Settings) -> tuple[DiskOut, list[OpsAlert]]:
    path = Path(settings.backup_dir).parent
    try:
        total, free, used = _disk_usage(path)
    except OSError:
        total = free = used = 0
    percent = round((used / total) * 100, 2) if total else 0.0
    ok = percent < DISK_WARN_PERCENT and free >= DISK_MIN_FREE_BYTES
    alert: OpsAlert | None = None
    if percent >= DISK_CRITICAL_PERCENT or free < DISK_CRITICAL_FREE_BYTES:
        alert = OpsAlert(
            level="critical",
            code="disk_critical",
            message=f"Disk is critical: {percent}% used, {free} bytes free.",
        )
    elif percent >= DISK_WARN_PERCENT or free < DISK_MIN_FREE_BYTES:
        alert = OpsAlert(
            level="warning",
            code="disk_high",
            message=f"Disk usage is high: {percent}% used, {free} bytes free.",
        )
    out = DiskOut(
        path=str(path),
        total_bytes=int(total),
        free_bytes=int(free),
        used_bytes=int(used),
        used_percent=percent,
        ok=bool(ok),
    )
    return out, ([alert] if alert else [])


def _backup_out(settings: Settings, now: datetime) -> tuple[BackupOut, list[OpsAlert]]:
    backups = list_backups(Path(settings.backup_dir))
    latest = None
    if backups:
        latest = max(
            backups,
            key=lambda item: _aware(datetime.fromisoformat(item.created_at)) or now,
        )
    created = _aware(datetime.fromisoformat(latest.created_at)) if latest else None
    age = _age_seconds(created, now) if latest else None
    ok = latest is not None and age is not None and age <= BACKUP_STALE_SECONDS
    alerts: list[OpsAlert] = []
    if latest is None:
        alerts.append(
            OpsAlert(
                level="critical",
                code="backup_missing",
                message="No backup manifest found in the backup directory.",
            )
        )
    elif age is not None and age > BACKUP_STALE_SECONDS:
        alerts.append(
            OpsAlert(
                level="warning",
                code="backup_stale",
                message=f"Newest backup is {age}s old (limit {BACKUP_STALE_SECONDS}s).",
            )
        )
    out = BackupOut(
        latest_id=latest.id if latest else None,
        latest_created_at=latest.created_at if latest else None,
        age_seconds=age,
        count=len(backups),
        retention_days=int(settings.backup_retention_days),
        ok=bool(ok),
    )
    return out, alerts


def _api_errors_out(db, now: datetime) -> tuple[ApiErrorsOut, list[OpsAlert]]:
    if db.get_bind().dialect.name == "sqlite":
        cutoff = now.replace(tzinfo=None) - timedelta(hours=1)
    else:
        cutoff = now - timedelta(hours=1)
    last_hour = int(
        db.execute(
            select(func.count(ApiError.id)).where(ApiError.created_at >= cutoff)
        ).scalar_one_or_none()
        or 0
    )
    total = int(db.execute(select(func.count(ApiError.id))).scalar_one_or_none() or 0)
    ok = last_hour == 0
    alerts: list[OpsAlert] = []
    if last_hour >= API_ERROR_CRITICAL:
        alerts.append(
            OpsAlert(
                level="critical",
                code="api_errors",
                message=f"{last_hour} API 5xx error(s) in the last hour.",
            )
        )
    elif last_hour >= API_ERROR_WARN:
        alerts.append(
            OpsAlert(
                level="warning",
                code="api_errors",
                message=f"{last_hour} API 5xx error(s) in the last hour.",
            )
        )
    return ApiErrorsOut(last_hour=last_hour, total=total, ok=bool(ok)), alerts


def collect_ops_status(db, settings: Settings) -> OpsStatus:
    now = datetime.now(UTC)
    latest_run = db.execute(
        select(WorkerRun).order_by(WorkerRun.started_at.desc()).limit(1)
    ).scalar_one_or_none()
    worker, worker_alerts = _worker_status(latest_run, now)
    data = _data_rows(db, now)
    data_alerts = _data_alerts(data)
    disk, disk_alerts = _disk_out(settings)
    backup, backup_alerts = _backup_out(settings, now)
    api_errors, api_alerts = _api_errors_out(db, now)
    terminal = _terminal_running()
    terminal_out = TerminalOut(
        process=TERMINAL_PROCESS,
        running=bool(terminal),
        ok=bool(terminal),
    )
    terminal_alerts = (
        []
        if terminal
        else [
            OpsAlert(
                level="warning",
                code="mt5_terminal_stopped",
                message="MT5 terminal64.exe is not running; live/demo sync is unavailable.",
            )
        ]
    )
    return OpsStatus(
        generated_at=now,
        worker=worker,
        data=data,
        disk=disk,
        backup=backup,
        api_errors=api_errors,
        mt5_terminal=terminal_out,
        alerts=worker_alerts
        + data_alerts
        + disk_alerts
        + backup_alerts
        + api_alerts
        + terminal_alerts,
    )