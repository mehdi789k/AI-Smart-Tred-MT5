"""Read-only signal/execution log endpoints for the dashboard."""

from __future__ import annotations

import re
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.routes.auth import current_user
from app.core.config import get_settings
from app.core.db import get_db
from app.models import Decision, LogRetentionState, StrategyExecutionLog, User

router = APIRouter(prefix="/api", tags=["logs"])
DbSession = Annotated[Session, Depends(get_db)]
settings = get_settings()
_SECRET_PATTERN = re.compile(
    r"(?i)\b(api[_-]?key|token|secret|password)\b\s*[=:]\s*\S+"
)


def _redact_text(value: str) -> str:
    """Redact obvious credential assignments and cap free-text length."""
    return _SECRET_PATTERN.sub(r"\1=***", value)[:512]


def _pagination_header(response: Response, total: int) -> None:
    response.headers["X-Total-Count"] = str(total)


def _decision_payload(decision: Decision) -> dict:
    return {
        "id": decision.id,
        "strategy_id": decision.strategy_id,
        "symbol": decision.symbol,
        "timeframe": decision.timeframe,
        "bar_time": decision.bar_time.isoformat() if decision.bar_time else None,
        "strategy_side": decision.strategy_side,
        "ml_side": decision.ml_side,
        "ml_score": decision.ml_score,
        "ml_confidence": decision.ml_confidence,
        "ml_reason": _redact_text(decision.ml_reason),
        "ml_evaluated": decision.ml_evaluated,
        "ml_filtered": decision.ml_filtered,
        "model_id": decision.model_id,
        "model_version": decision.model_version,
        "created_at": decision.created_at.isoformat() if decision.created_at else None,
    }


def _execution_payload(entry: StrategyExecutionLog) -> dict:
    return {
        "id": entry.id,
        "strategy_id": entry.strategy_id,
        "strategy_version": entry.strategy_version,
        "code_sha256": entry.code_sha256,
        "allowed": entry.allowed,
        "reason": _redact_text(entry.reason),
        "created_at": entry.created_at.isoformat() if entry.created_at else None,
    }


@router.get("/logs/decisions")
def list_decisions(
    user: Annotated[User, Depends(current_user)],
    db: DbSession,
    response: Response,
    symbol: str | None = Query(default=None),
    timeframe: str | None = Query(default=None),
    strategy_id: int | None = Query(default=None),
    ml_evaluated: bool | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> list[dict]:
    conditions: list[Any] = []
    if symbol is not None:
        conditions.append(Decision.symbol == symbol)
    if timeframe is not None:
        conditions.append(Decision.timeframe == timeframe)
    if strategy_id is not None:
        conditions.append(Decision.strategy_id == strategy_id)
    if ml_evaluated is not None:
        conditions.append(Decision.ml_evaluated.is_(ml_evaluated))

    total = db.scalar(
        select(func.count()).select_from(Decision).where(*conditions)
    ) or 0
    statement = (
        select(Decision)
        .order_by(Decision.created_at.desc(), Decision.id.desc())
        .where(*conditions)
        .offset(offset)
        .limit(limit)
    )
    _pagination_header(response, int(total))
    return [_decision_payload(decision) for decision in db.scalars(statement).all()]


@router.get("/logs/execution")
def list_execution_logs(
    user: Annotated[User, Depends(current_user)],
    db: DbSession,
    response: Response,
    strategy_id: int | None = Query(default=None),
    strategy_version: int | None = Query(default=None),
    allowed: bool | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> list[dict]:
    conditions: list[Any] = []
    if strategy_id is not None:
        conditions.append(StrategyExecutionLog.strategy_id == strategy_id)
    if strategy_version is not None:
        conditions.append(
            StrategyExecutionLog.strategy_version == strategy_version
        )
    if allowed is not None:
        conditions.append(StrategyExecutionLog.allowed.is_(allowed))

    total = db.scalar(
        select(func.count())
        .select_from(StrategyExecutionLog)
        .where(*conditions)
    ) or 0
    statement = (
        select(StrategyExecutionLog)
        .order_by(
            StrategyExecutionLog.created_at.desc(),
            StrategyExecutionLog.id.desc(),
        )
        .where(*conditions)
        .offset(offset)
        .limit(limit)
    )
    _pagination_header(response, int(total))
    return [_execution_payload(entry) for entry in db.scalars(statement).all()]


@router.get("/logs/meta")
def logs_metadata(
    user: Annotated[User, Depends(current_user)],
    db: DbSession,
) -> dict:
    decision_count = db.scalar(select(func.count()).select_from(Decision)) or 0
    execution_count = (
        db.scalar(
            select(func.count()).select_from(StrategyExecutionLog)
        )
        or 0
    )
    retention_state = db.scalar(
        select(LogRetentionState).where(LogRetentionState.id == 1)
    )
    last_purged_at = retention_state.last_purged_at if retention_state is not None else None
    return {
        "retention": {
            "days": settings.log_retention_days,
            "max_rows": settings.log_max_rows,
            "max_rows_per_table": settings.log_max_rows,
            "purge_enabled": settings.log_purge_enabled,
            "purge_mode": settings.log_purge_mode,
            "purge_interval_minutes": settings.log_purge_interval_minutes,
            "last_purged_at": (
                last_purged_at.isoformat() if last_purged_at is not None else None
            ),
            "last_run_at": (
                retention_state.last_run_at.isoformat()
                if retention_state is not None and retention_state.last_run_at is not None
                else None
            ),
            "last_decisions_deleted": (
                retention_state.last_decisions_deleted
                if retention_state is not None
                else None
            ),
            "last_execution_deleted": (
                retention_state.last_execution_deleted
                if retention_state is not None
                else None
            ),
            "note": "policy enabled; purge runs only via explicit maintenance/CLI or auto worker",
        },
        "redaction": {
            "fields": ["ml_reason", "reason"],
            "secret_fields": ["api_key", "token", "secret", "password"],
            "patterns": ["credential assignments"],
            "ui_truncates": ["code_sha256"],
            "note": "free-text reasons are redacted before the API response",
        },
        "pagination": {"default_limit": 50, "max_limit": 200},
        "counts": {
            "decisions": int(decision_count),
            "execution": int(execution_count),
        },
    }