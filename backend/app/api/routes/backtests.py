from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.schemas.backtest import (
    BacktestCreate,
    BacktestRunDetail,
    BacktestRunSummary,
)
from app.services.backtest import service as backtest_service

router = APIRouter(prefix="/api/backtests", tags=["backtests"])


def get_backtest_db():
    yield from get_db()


DbSession = Annotated[Session, Depends(get_backtest_db)]


@router.post("", response_model=BacktestRunDetail, status_code=201)
def create_backtest(
    payload: BacktestCreate,
    db: DbSession,
) -> BacktestRunDetail:
    try:
        return backtest_service.create_backtest(db, payload)
    except backtest_service.BacktestValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except backtest_service.StrategyNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("", response_model=list[BacktestRunSummary])
def list_runs(db: DbSession) -> list[BacktestRunSummary]:
    return backtest_service.list_runs(db)


@router.get("/{run_id}", response_model=BacktestRunDetail)
def get_run(run_id: int, db: DbSession) -> BacktestRunDetail:
    try:
        return backtest_service.get_run(db, run_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc