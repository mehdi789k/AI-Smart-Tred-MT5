"""Paper execution: size -> validate -> fill -> persist open trade (P7-T4).

Paper fills use the same sizing/session/short policy as live. Costs are
slippage plus optional per-volume commission; SL/TP/max hold are stored on the
trade so later exits can be evaluated without re-reading the signal.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.execution.orders import OrderResult, Signal, build_order_request, validate_signal
from app.models import PaperOrder, PaperTrade, SymbolSettings
from app.services.risk.engine import size_trade


@dataclass(frozen=True)
class PaperResult:
    accepted: bool
    status: str
    order_id: int | None
    trade_id: int | None
    entry_price: float | None
    volume: float | None
    reason: str | None
    code: str | None


def _rejected_order(
    db: Session,
    *,
    signal: Signal,
    settings: SymbolSettings,
    sizing: object,
    result: OrderResult,
    now: datetime,
) -> PaperResult:
    order = PaperOrder(
        strategy_id=signal.strategy_id,
        symbol=signal.symbol,
        side=signal.side,
        order_type=settings.order_type,
        volume=getattr(sizing, "volume", 0.0) if getattr(sizing, "accepted", False) else 0.0,
        request_price=signal.price,
        limit_price=signal.price if settings.order_type in {"limit", "both"} else None,
        status="rejected",
        reject_code=result.code or "rejected",
        reject_reason=result.reason or "rejected",
        created_at=now,
        filled_at=None,
    )
    db.add(order)
    db.commit()
    return PaperResult(
        accepted=False,
        status="rejected",
        order_id=order.id,
        trade_id=None,
        entry_price=None,
        volume=None,
        reason=result.reason,
        code=result.code,
    )


def _open_position_count(db: Session, symbol: str) -> int:
    return int(
        db.scalar(
            select(func.count())
            .select_from(PaperTrade)
            .where(PaperTrade.symbol == symbol, PaperTrade.status == "open")
        )
        or 0
    )


def execute_paper(
    db: Session,
    *,
    signal: Signal,
    settings: SymbolSettings,
    equity: float,
    now: datetime,
    slippage: float = 0.0,
    commission_per_volume: float = 0.0,
    max_open_positions: int = 1,
) -> PaperResult:
    stop_distance = abs(signal.price - signal.stop_loss)
    sizing = size_trade(
        equity=equity,
        price=signal.price,
        stop_distance=stop_distance,
        contract_size=settings.contract_size,
        risk_percent=(
            None if settings.fixed_volume is not None else settings.risk_percent
        ),
        fixed_volume=settings.fixed_volume,
        volume_min=settings.volume_min,
        volume_max=settings.volume_max,
        volume_step=settings.volume_step,
        margin_rate=0.0,
    )
    validation = validate_signal(signal, settings, sizing)
    if not validation.accepted:
        return _rejected_order(
            db,
            signal=signal,
            settings=settings,
            sizing=sizing,
            result=validation,
            now=now,
        )

    if max_open_positions > 0 and _open_position_count(db, signal.symbol) >= max_open_positions:
        rejection = OrderResult(
            False,
            "rejected",
            None,
            "max open positions reached",
            "max_open_positions",
        )
        return _rejected_order(
            db,
            signal=signal,
            settings=settings,
            sizing=sizing,
            result=rejection,
            now=now,
        )

    request = build_order_request(signal, settings, sizing, now)
    side_sign = 1.0 if signal.side == "buy" else -1.0
    entry_price = signal.price * (1.0 + slippage * side_sign)
    costs = (
        abs(entry_price - signal.price) * sizing.volume * settings.contract_size
        + commission_per_volume * sizing.volume
    )

    order = PaperOrder(
        strategy_id=signal.strategy_id,
        symbol=signal.symbol,
        side=signal.side,
        order_type=request.order_type,
        volume=request.volume,
        request_price=request.request_price,
        limit_price=request.limit_price,
        status="filled",
        reject_code="",
        reject_reason="",
        broker_ref=f"paper-{now.strftime('%Y%m%d%H%M%S')}-{signal.symbol}",
        created_at=now,
        filled_at=now,
    )
    db.add(order)
    db.flush()

    trade = PaperTrade(
        order_id=order.id,
        strategy_id=signal.strategy_id,
        symbol=signal.symbol,
        side=signal.side,
        volume=request.volume,
        entry_time=now,
        entry_price=entry_price,
        stop_loss=signal.stop_loss,
        take_profit=signal.take_profit,
        max_hold_seconds=request.max_hold_seconds,
        contract_size=settings.contract_size,
        bars_held=0,
        gross_pnl=0.0,
        costs=costs,
        net_pnl=0.0,
        status="open",
        created_at=now,
    )
    db.add(trade)
    db.commit()
    db.refresh(order)
    db.refresh(trade)
    return PaperResult(
        accepted=True,
        status="filled",
        order_id=order.id,
        trade_id=trade.id,
        entry_price=entry_price,
        volume=request.volume,
        reason=None,
        code=None,
    )


def _naive_utc(value: datetime) -> datetime:
    if value.tzinfo is not None:
        return value.astimezone(UTC).replace(tzinfo=None)
    return value


def close_paper_trade(
    db: Session,
    trade_id: int,
    exit_price: float,
    now: datetime,
    *,
    bar_seconds: int = 60,
    exit_commission_per_volume: float = 0.0,
) -> PaperTrade | None:
    trade = db.get(PaperTrade, trade_id)
    if trade is None or trade.status != "open":
        return None
    side_sign = 1.0 if trade.side == "buy" else -1.0
    gross = (
        (exit_price - trade.entry_price)
        * trade.volume
        * trade.contract_size
        * side_sign
    )
    costs = trade.costs + exit_commission_per_volume * trade.volume
    trade.exit_time = now
    trade.exit_price = exit_price
    elapsed = (_naive_utc(now) - _naive_utc(trade.entry_time)).total_seconds()
    trade.bars_held = max(0, int(elapsed // bar_seconds))
    trade.gross_pnl = gross
    trade.costs = costs
    trade.net_pnl = gross - costs
    trade.status = "closed"
    order = db.get(PaperOrder, trade.order_id)
    if order is not None:
        order.status = "closed"
    db.commit()
    db.refresh(trade)
    return trade


def check_paper_exits(
    db: Session,
    *,
    symbol: str,
    price: float,
    now: datetime,
    bar_seconds: int = 60,
) -> list[PaperTrade]:
    trades = list(
        db.scalars(
            select(PaperTrade).where(
                PaperTrade.symbol == symbol,
                PaperTrade.status == "open",
            )
        )
    )
    closed: list[PaperTrade] = []
    for trade in trades:
        hit = False
        if trade.side == "buy":
            if trade.stop_loss is not None and price <= trade.stop_loss:
                hit = True
            if trade.take_profit is not None and price >= trade.take_profit:
                hit = True
        else:
            if trade.stop_loss is not None and price >= trade.stop_loss:
                hit = True
            if trade.take_profit is not None and price <= trade.take_profit:
                hit = True
        if (
            not hit
            and trade.max_hold_seconds is not None
            and (now - trade.entry_time).total_seconds() >= trade.max_hold_seconds
        ):
            hit = True
        if hit:
            closed_trade = close_paper_trade(
                db, trade.id, price, now, bar_seconds=bar_seconds
            )
            if closed_trade is not None:
                closed.append(closed_trade)
    return closed