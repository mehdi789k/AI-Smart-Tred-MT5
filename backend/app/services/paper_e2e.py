"""End-to-end paper cycle with seeded bars (P7-T7).

Orchestrates the real building blocks in order: whitelist check -> last closed
bar -> deterministic signal -> sizing/validation -> paper fill -> daily risk
state -> SL/TP exit -> closed trade -> risk peak update. No broker is called.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.execution.orders import Signal
from app.execution.paper import check_paper_exits, close_paper_trade, execute_paper
from app.models import Bar, PaperTrade, Symbol, SymbolSettings
from app.services.risk.reset import auto_reset_daily


class PaperE2EError(RuntimeError):
    pass


@dataclass(frozen=True)
class E2EResult:
    order_id: int
    trade_id: int
    entry_price: float
    exit_price: float
    net_pnl: float
    bars_held: int
    risk_state_id: int
    whitelist: bool
    bars_used: int
    open_positions: int


def _naive_utc(value: datetime) -> datetime:
    if value.tzinfo is not None:
        return value.astimezone(UTC).replace(tzinfo=None)
    return value


def _make_signal(bars: list[Bar], strategy_id: int, symbol: str) -> Signal:
    last = bars[-1]
    previous = bars[-2] if len(bars) > 1 else last
    rng = max(last.high - last.low, 1e-12)
    side: str = "buy" if last.close >= last.open else "sell"
    if side == "buy" and previous.close > last.close:
        raise PaperE2EError("signal disagrees with prior bar")
    if side == "sell" and previous.close < last.close:
        raise PaperE2EError("signal disagrees with prior bar")
    if side == "buy":
        stop_loss = last.close - 0.5 * rng
        take_profit = last.close + 1.5 * rng
    else:
        stop_loss = last.close + 0.5 * rng
        take_profit = last.close - 1.5 * rng
    return Signal(
        strategy_id=strategy_id,
        symbol=symbol,
        side=side,  # type: ignore[arg-type]
        bar_time=last.utc_time,
        price=last.close,
        stop_loss=stop_loss,
        take_profit=take_profit,
        max_hold_seconds=len(bars) * 60,
    )


def run_paper_e2e(
    db: Session,
    *,
    symbol: str,
    strategy_id: int,
    settings: SymbolSettings,
    equity: float,
    now: datetime,
    slippage: float = 0.0,
) -> E2EResult:
    symbol_row = db.scalar(select(Symbol).where(Symbol.mt5_symbol == symbol))
    if symbol_row is None or not symbol_row.is_whitelist:
        raise PaperE2EError("symbol_not_whitelisted")

    bars = list(
        db.scalars(
            select(Bar)
            .where(Bar.symbol_id == symbol_row.id)
            .order_by(Bar.utc_time.asc())
            .limit(100)
        )
    )
    if len(bars) < 2:
        raise PaperE2EError("insufficient_bars")
    last_bar = bars[-1]
    if _naive_utc(last_bar.utc_time) >= _naive_utc(now):
        raise PaperE2EError("last_bar_not_closed")

    signal = _make_signal(bars, strategy_id, symbol)
    filled = execute_paper(
        db,
        signal=signal,
        settings=settings,
        equity=equity,
        now=now,
        slippage=slippage,
    )
    if not filled.accepted or filled.trade_id is None:
        raise PaperE2EError(filled.code or "paper_execution_rejected")

    day_key = now.date().isoformat()
    risk_state, _ = auto_reset_daily(
        db,
        strategy_id=strategy_id,
        account_login="paper",
        account_server="paper",
        day_key=day_key,
        equity=equity,
        now=now,
    )

    exit_at = now + timedelta(seconds=signal.max_hold_seconds or 60)
    closed = check_paper_exits(
        db,
        symbol=symbol,
        price=signal.take_profit,
        now=exit_at,
        bar_seconds=60,
    )
    if not closed:
        closed_trade = close_paper_trade(
            db,
            filled.trade_id,
            signal.take_profit,
            exit_at,
        )
        if closed_trade is None:
            raise PaperE2EError("exit_failed")
    trade = db.get(PaperTrade, filled.trade_id)
    if trade is None or trade.status != "closed":
        raise PaperE2EError("trade_not_closed")

    risk_state.total_peak_equity = max(risk_state.total_peak_equity, equity + trade.net_pnl)
    db.commit()

    open_positions = int(
        db.scalar(
            select(func.count())
            .select_from(PaperTrade)
            .where(PaperTrade.symbol == symbol, PaperTrade.status == "open")
        )
        or 0
    )
    return E2EResult(
        order_id=filled.order_id or 0,
        trade_id=trade.id,
        entry_price=trade.entry_price,
        exit_price=trade.exit_price or signal.take_profit,
        net_pnl=trade.net_pnl,
        bars_held=trade.bars_held,
        risk_state_id=risk_state.id,
        whitelist=True,
        bars_used=len(bars),
        open_positions=open_positions,
    )
