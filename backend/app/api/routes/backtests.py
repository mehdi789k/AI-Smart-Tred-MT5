from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import JSONResponse, Response
from sqlalchemy.orm import Session

from app.api.routes.auth import current_user
from app.core.db import get_db
from app.models import User
from app.schemas.backtest import (
    BacktestCreate,
    BacktestRunDetail,
    BacktestRunSummary,
    BacktestTradeResponse,
)
from app.services.backtest import service as backtest_service
from app.services.backtest.engine import BacktestTrade
from app.services.backtest.export import build_export_json, trades_to_csv
from app.services.backtest.metrics import calculate_metrics

router = APIRouter(prefix="/api/backtests", tags=["backtests"])


def get_backtest_db():
    yield from get_db()


def get_export_db():
    yield from get_db()


DbSession = Annotated[Session, Depends(get_backtest_db)]
DbSessionExport = Annotated[Session, Depends(get_export_db)]


@router.post("", response_model=BacktestRunDetail, status_code=201)
def create_backtest(
    user: Annotated[User, Depends(current_user)],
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
def list_runs(
    user: Annotated[User, Depends(current_user)],
    db: DbSession,
) -> list[BacktestRunSummary]:
    return backtest_service.list_runs(db)


@router.get("/{run_id}", response_model=BacktestRunDetail)
def get_run(
    user: Annotated[User, Depends(current_user)],
    run_id: int,
    db: DbSession,
) -> BacktestRunDetail:
    try:
        return backtest_service.get_run(db, run_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.delete("/{run_id}", status_code=204, response_model=None)
def delete_run(
    user: Annotated[User, Depends(current_user)],
    run_id: int,
    db: DbSession,
) -> None:
    try:
        backtest_service.delete_run(db, run_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


def _engine_trade(trade: BacktestTradeResponse) -> BacktestTrade:
    return BacktestTrade(
        side=trade.side,
        entry_time=trade.entry_time,
        entry_price=trade.entry_price,
        exit_time=trade.exit_time,
        exit_price=trade.exit_price,
        bars_held=trade.bars_held,
        gross_pnl=trade.gross_pnl,
        contract_size=trade.contract_size,
        costs=trade.costs,
        net_pnl=trade.net_pnl,
    )


@router.get("/{run_id}/export")
def export_run(
    user: Annotated[User, Depends(current_user)],
    run_id: int,
    db: DbSessionExport,
    format: Literal["csv", "json"] = "csv",
    risk_per_trade: float | None = Query(default=None, gt=0),
) -> Response:
    try:
        detail = backtest_service.get_run(db, run_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    trades = [_engine_trade(trade) for trade in detail.trades]
    equity_curve = [(point.time, point.equity) for point in detail.equity_curve]
    metrics = calculate_metrics(
        trades,
        equity_curve,
        initial_equity=1.0,
        risk_per_trade=risk_per_trade,
    )

    if format == "csv":
        content = trades_to_csv(trades, risk_per_trade=risk_per_trade)
        return Response(
            content=content,
            media_type="text/csv; charset=utf-8",
            headers={
                "content-disposition": (
                    f'attachment; filename="backtest-{run_id}.csv"'
                )
            },
        )

    summary = {
        "id": detail.id,
        "strategy_id": detail.strategy_id,
        "symbol": detail.symbol,
        "timeframe": detail.timeframe,
        "start_time": detail.start_time.isoformat(),
        "end_time": detail.end_time.isoformat(),
        "status": detail.status,
        "final_equity": detail.final_equity,
        "trade_count": detail.trade_count,
        "win_rate": detail.win_rate,
        "net_profit": detail.net_profit,
        "created_at": detail.created_at.isoformat(),
        "updated_at": detail.updated_at.isoformat(),
    }
    payload = build_export_json(
        summary=summary,
        assumptions=detail.assumptions,
        trades=trades,
        equity_curve=equity_curve,
        metrics=metrics,
        risk_per_trade=risk_per_trade,
    )
    return JSONResponse(payload)