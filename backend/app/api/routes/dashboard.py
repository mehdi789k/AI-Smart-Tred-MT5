"""Dashboard read endpoints for the web shell (P8-T2)."""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.routes.auth import current_user
from app.core.db import get_db
from app.models import Bar, PaperOrder, PaperTrade, RiskState, Symbol, User

router = APIRouter(prefix="/api", tags=["dashboard"])
DbSession = Annotated[Session, Depends(get_db)]


def _trade_payload(trade: PaperTrade) -> dict:
    return {
        "trade_id": trade.id,
        "order_id": trade.order_id,
        "strategy_id": trade.strategy_id,
        "symbol": trade.symbol,
        "side": trade.side,
        "volume": trade.volume,
        "entry_time": trade.entry_time.isoformat() if trade.entry_time else None,
        "entry_price": trade.entry_price,
        "stop_loss": trade.stop_loss,
        "take_profit": trade.take_profit,
        "bars_held": trade.bars_held,
        "status": trade.status,
    }


def _order_payload(order: PaperOrder) -> dict:
    return {
        "order_id": order.id,
        "strategy_id": order.strategy_id,
        "symbol": order.symbol,
        "side": order.side,
        "order_type": order.order_type,
        "volume": order.volume,
        "status": order.status,
        "created_at": order.created_at.isoformat() if order.created_at else None,
        "reject_reason": order.reject_reason,
    }


@router.get("/positions")
def list_positions(
    user: Annotated[User, Depends(current_user)],
    symbol: str | None = Query(default=None),
    strategy_id: int | None = Query(default=None),
    status: str = Query(default="open", pattern="^(open|closed|all)$"),
    limit: int = Query(default=50, ge=1, le=200),
    *,
    db: DbSession,
) -> list[dict]:
    statement = select(PaperTrade)
    if status != "all":
        statement = statement.where(PaperTrade.status == status)
    if symbol is not None:
        statement = statement.where(PaperTrade.symbol == symbol)
    if strategy_id is not None:
        statement = statement.where(PaperTrade.strategy_id == strategy_id)
    order_column = (
        PaperTrade.exit_time.desc().nullslast()
        if status == "closed"
        else PaperTrade.entry_time.desc()
    )
    statement = statement.order_by(order_column).limit(limit)
    trades = db.scalars(statement).all()
    return [_trade_payload(trade) for trade in trades]


@router.get("/orders")
def list_orders(
    user: Annotated[User, Depends(current_user)],
    symbol: str | None = Query(default=None),
    status: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    *,
    db: DbSession,
) -> list[dict]:
    statement = select(PaperOrder)
    if symbol is not None:
        statement = statement.where(PaperOrder.symbol == symbol)
    if status is not None:
        statement = statement.where(PaperOrder.status == status)
    statement = statement.order_by(
        PaperOrder.created_at.desc(), PaperOrder.id.desc()
    ).limit(limit).offset(offset)
    orders = db.scalars(statement).all()
    return [_order_payload(order) for order in orders]


@router.get("/orders/count")
def count_orders(
    user: Annotated[User, Depends(current_user)],
    symbol: str | None = Query(default=None),
    status: str | None = Query(default=None),
    *,
    db: DbSession,
) -> int:
    statement = select(func.count()).select_from(PaperOrder)
    if symbol is not None:
        statement = statement.where(PaperOrder.symbol == symbol)
    if status is not None:
        statement = statement.where(PaperOrder.status == status)
    return int(db.scalar(statement) or 0)


@router.get("/equity")
def get_equity(
    user: Annotated[User, Depends(current_user)],
    strategy_id: int | None = Query(default=None),
    account_login: str | None = Query(default=None, max_length=32),
    account_server: str | None = Query(default=None, max_length=64),
    *,
    db: DbSession,
) -> dict:
    today = date.today().isoformat()
    state_statement = select(RiskState).where(RiskState.day_key == today)
    if strategy_id is not None:
        state_statement = state_statement.where(RiskState.strategy_id == strategy_id)
    if account_login is not None:
        state_statement = state_statement.where(RiskState.account_login == account_login)
    if account_server is not None:
        state_statement = state_statement.where(RiskState.account_server == account_server)
    states = db.scalars(state_statement).all()

    open_count = int(
        db.scalar(
            select(func.count())
            .select_from(PaperTrade)
            .where(PaperTrade.status == "open")
            .where(*([] if strategy_id is None else [PaperTrade.strategy_id == strategy_id]))
        )
        or 0
    )
    closed_pnl = float(
        db.scalar(
            select(func.coalesce(func.sum(PaperTrade.net_pnl), 0))
            .select_from(PaperTrade)
            .where(PaperTrade.status == "closed")
            .where(*([] if strategy_id is None else [PaperTrade.strategy_id == strategy_id]))
        )
        or 0.0
    )

    return {
        "day_key": today,
        "day_start_total": float(sum(state.day_start_equity for state in states)),
        "daily_peak_max": max((state.daily_peak_equity for state in states), default=0.0),
        "total_peak_max": max((state.total_peak_equity for state in states), default=0.0),
        "open_positions": open_count,
        "closed_pnl_total": closed_pnl,
        "equity_curve": _equity_curve(db, strategy_id),
        "as_of": datetime.now(UTC).isoformat(),
    }


def _equity_curve(db: Session, strategy_id: int | None) -> list[dict]:
    statement = select(PaperTrade).where(PaperTrade.status == "closed")
    if strategy_id is not None:
        statement = statement.where(PaperTrade.strategy_id == strategy_id)
    statement = statement.order_by(PaperTrade.exit_time.asc())
    curve: list[dict] = []
    cumulative = 0.0
    for trade in db.scalars(statement).all():
        cumulative += float(trade.net_pnl or 0.0)
        curve.append(
            {
                "time": trade.exit_time.isoformat() if trade.exit_time else None,
                "equity": cumulative,
            }
        )
    if not curve:
        curve.append({"time": f"{date.today().isoformat()}T00:00:00+00:00", "equity": 0.0})
    return curve


@router.get("/bars")
def list_bars(
    user: Annotated[User, Depends(current_user)],
    symbol: str = Query(min_length=1),
    timeframe: str = Query(default="M1"),
    limit: int = Query(default=200, ge=1, le=500),
    *,
    db: DbSession,
) -> list[dict]:
    symbol_row = db.scalar(select(Symbol).where(Symbol.mt5_symbol == symbol))
    if symbol_row is None:
        return []
    bars = db.scalars(
        select(Bar)
        .where(Bar.symbol_id == symbol_row.id, Bar.timeframe == timeframe)
        .order_by(Bar.utc_time.desc())
        .limit(limit)
    ).all()
    return [
        {
            "time": bar.utc_time.isoformat() if bar.utc_time else None,
            "open": bar.open,
            "high": bar.high,
            "low": bar.low,
            "close": bar.close,
            "volume": bar.volume,
        }
        for bar in bars
    ]
