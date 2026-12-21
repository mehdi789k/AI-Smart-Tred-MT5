"""Retention/purge policy for decision and execution logs.

The policy is explicit and manual: enabling it does not delete anything. A
caller must commit an explicit prune (CLI --yes or a future scheduler); dry runs
roll back. Both tables share the same cutoff and per-table row cap so the two
log streams cannot hide one another behind a global cap.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import Decision, LogRetentionState, StrategyExecutionLog

DEFAULT_LOG_RETENTION_DAYS = 30
DEFAULT_LOG_MAX_ROWS = 200_000
_PRUNE_BATCH = 1000


@dataclass(frozen=True)
class LogPruneResult:
    cutoff: datetime
    max_rows_per_table: int
    decisions_deleted: int
    execution_deleted: int
    decisions_remaining: int
    execution_remaining: int


def _as_naive_utc(value: datetime, dialect: str) -> datetime:
    # SQLite stores DateTime(timezone=True) without offset; Postgres/others keep it.
    return value.replace(tzinfo=None) if dialect == "sqlite" else value


def _naive_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is not None:
        value = value.astimezone(UTC).replace(tzinfo=None)
    return value.replace(tzinfo=None)


def _log_retention_state(db: Session) -> LogRetentionState | None:
    return db.scalar(select(LogRetentionState).where(LogRetentionState.id == 1))


def _record_log_prune(
    db: Session,
    result: LogPruneResult,
    *,
    now: datetime,
    retention_days: int,
    max_rows: int,
) -> None:
    state = _log_retention_state(db)
    if state is None:
        state = LogRetentionState(id=1)
        db.add(state)
    state.last_run_at = now
    state.last_purged_at = now
    state.last_retention_days = retention_days
    state.last_max_rows = max_rows
    state.last_decisions_deleted = result.decisions_deleted
    state.last_execution_deleted = result.execution_deleted


def maybe_prune_logs(
    db: Session,
    *,
    retention_days: int | None = None,
    max_rows: int | None = None,
    now: datetime | None = None,
) -> LogPruneResult | None:
    """Run retention when the policy is active and the interval elapsed.

    Manual mode never purges automatically; the CLI/API remains the explicit
    caller. Auto mode is intended for the paper/live worker loop.
    """
    settings = get_settings()
    if not settings.log_purge_enabled or settings.log_purge_mode == "manual":
        return None
    current = _naive_utc(now or datetime.now(UTC))
    state = _log_retention_state(db)
    last = _naive_utc(state.last_purged_at) if state is not None else None
    if last is not None and current is not None and current - last < timedelta(
        minutes=settings.log_purge_interval_minutes
    ):
        return None
    return prune_logs(
        db,
        retention_days=retention_days or settings.log_retention_days,
        max_rows=max_rows or settings.log_max_rows,
        commit=True,
        now=now,
    )


def _delete_before(
    db: Session,
    model: type[Decision] | type[StrategyExecutionLog],
    cutoff: datetime,
) -> int:
    result = db.execute(delete(model).where(model.created_at < cutoff))
    return int(result.rowcount or 0)


def _trim_oldest(
    db: Session,
    model: type[Decision] | type[StrategyExecutionLog],
    max_rows: int,
) -> tuple[int, int]:
    total = int(db.scalar(select(func.count()).select_from(model)) or 0)
    if total <= max_rows:
        return 0, total
    excess = total - max_rows
    deleted = 0
    while excess > 0:
        limit = min(excess, _PRUNE_BATCH)
        ids = db.scalars(
            select(model.id)
            .order_by(model.created_at.asc(), model.id.asc())
            .limit(limit)
        ).all()
        if not ids:
            break
        deleted += int(db.execute(delete(model).where(model.id.in_(ids))).rowcount or 0)
        excess -= len(ids)
    remaining = int(db.scalar(select(func.count()).select_from(model)) or 0)
    return deleted, remaining


def prune_logs(
    db: Session,
    *,
    retention_days: int = DEFAULT_LOG_RETENTION_DAYS,
    max_rows: int = DEFAULT_LOG_MAX_ROWS,
    commit: bool = True,
    dry_run: bool = False,
    now: datetime | None = None,
) -> LogPruneResult:
    """Apply retention and the per-table cap. Dry runs roll back.

    Both age-based deletion and the cap are idempotent and safe to retry. The
    caller decides when this runs; this module never triggers a purge by itself.
    """
    if retention_days < 0:
        raise ValueError("retention_days must be >= 0")
    if max_rows <= 0:
        raise ValueError("max_rows must be > 0")

    dialect = db.get_bind().dialect.name
    current = _as_naive_utc(now or datetime.now(UTC), dialect)
    cutoff = current - timedelta(days=retention_days)

    decisions_deleted = _delete_before(db, Decision, cutoff)
    execution_deleted = _delete_before(db, StrategyExecutionLog, cutoff)
    decisions_trimmed, decisions_remaining = _trim_oldest(db, Decision, max_rows)
    execution_trimmed, execution_remaining = _trim_oldest(
        db, StrategyExecutionLog, max_rows
    )
    decisions_deleted += decisions_trimmed
    execution_deleted += execution_trimmed
    result = LogPruneResult(
        cutoff=cutoff,
        max_rows_per_table=max_rows,
        decisions_deleted=decisions_deleted,
        execution_deleted=execution_deleted,
        decisions_remaining=decisions_remaining,
        execution_remaining=execution_remaining,
    )

    if dry_run:
        db.rollback()
    elif commit:
        _record_log_prune(
            db,
            result,
            now=current,
            retention_days=retention_days,
            max_rows=max_rows,
        )
        db.commit()

    return result