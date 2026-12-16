"""Walk-forward optimization endpoint (P8-T3)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routes.auth import current_user
from app.core.db import get_db
from app.models import Bar, Strategy, Symbol, User
from app.schemas.optimizer import OptimizeRequest, OptimizeResponse
from app.services.backtest.costs import CostModel
from app.services.optimizer.run import OptimizerConfig, optimize_walk_forward

router = APIRouter(prefix="/api", tags=["optimizer"])
DbSession = Annotated[Session, Depends(get_db)]


def _bars_for(db: Session, symbol: str, timeframe: str, start: str, end: str) -> list[dict]:
    symbol_row = db.scalar(select(Symbol).where(Symbol.mt5_symbol == symbol))
    if symbol_row is None:
        raise HTTPException(status_code=404, detail="symbol_not_found")
    bars = db.scalars(
        select(Bar)
        .where(Bar.symbol_id == symbol_row.id, Bar.timeframe == timeframe)
        .order_by(Bar.utc_time.asc())
    ).all()
    return [
        {
            "time": bar.utc_time.timestamp(),
            "open": bar.open,
            "high": bar.high,
            "low": bar.low,
            "close": bar.close,
            "volume": bar.volume,
        }
        for bar in bars
        if start <= bar.utc_time.isoformat() <= end
    ]


@router.post("/optimize", response_model=OptimizeResponse)
def optimize(
    user: Annotated[User, Depends(current_user)],
    payload: OptimizeRequest,
    db: DbSession,
) -> OptimizeResponse:
    strategy = db.get(Strategy, payload.strategy_id)
    if strategy is None:
        raise HTTPException(status_code=404, detail="strategy_not_found")
    bars = _bars_for(
        db,
        payload.symbol,
        payload.timeframe,
        payload.start_time.isoformat(),
        payload.end_time.isoformat(),
    )
    if len(bars) < payload.in_sample_size + payload.out_of_sample_size:
        raise HTTPException(status_code=422, detail="not_enough_bars")
    config = OptimizerConfig(
        strategy_type=strategy.type,
        symbol=payload.symbol,
        timeframe=payload.timeframe,
        parameter_grid=payload.parameter_grid,
        in_sample_size=payload.in_sample_size,
        out_of_sample_size=payload.out_of_sample_size,
        step=payload.step,
        purge_size=payload.purge_size,
        embargo_size=payload.embargo_size,
        cost_model=CostModel(
            contract_size=payload.contract_size,
            spread=payload.spread,
            commission=payload.commission,
            swap=payload.swap,
            slippage=payload.slippage,
        ),
        metric=payload.metric,
    )
    try:
        result = optimize_walk_forward(bars, config)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return OptimizeResponse(
        best_params=result.best_params,
        best_metric=result.best_metric,
        windows=result.windows,
        out_of_sample_metrics=result.out_of_sample_metrics,
        window_results=[
            {
                "window_index": window.window_index,
                "best_params": window.best_params,
                "best_metric": window.best_metric,
            }
            for window in result.all_results
        ],
    )