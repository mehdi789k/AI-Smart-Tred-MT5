"""Read-only signal/execution log endpoints for the dashboard."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routes.auth import current_user
from app.core.db import get_db
from app.models import Decision, StrategyExecutionLog, User

router = APIRouter(prefix="/api", tags=["logs"])
DbSession = Annotated[Session, Depends(get_db)]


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
        "ml_reason": decision.ml_reason,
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
        "reason": entry.reason,
        "created_at": entry.created_at.isoformat() if entry.created_at else None,
    }


@router.get("/logs/decisions")
def list_decisions(
    user: Annotated[User, Depends(current_user)],
    db: DbSession,
    symbol: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> list[dict]:
    statement = select(Decision).order_by(Decision.created_at.desc(), Decision.id.desc())
    if symbol is not None:
        statement = statement.where(Decision.symbol == symbol)
    statement = statement.offset(offset).limit(limit)
    return [_decision_payload(decision) for decision in db.scalars(statement).all()]


@router.get("/logs/execution")
def list_execution_logs(
    user: Annotated[User, Depends(current_user)],
    db: DbSession,
    strategy_id: int | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> list[dict]:
    statement = select(StrategyExecutionLog).order_by(
        StrategyExecutionLog.created_at.desc(),
        StrategyExecutionLog.id.desc(),
    )
    if strategy_id is not None:
        statement = statement.where(StrategyExecutionLog.strategy_id == strategy_id)
    statement = statement.offset(offset).limit(limit)
    return [_execution_payload(entry) for entry in db.scalars(statement).all()]