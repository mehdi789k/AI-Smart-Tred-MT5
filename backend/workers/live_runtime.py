"""Live/demo runtime worker: one locked DB cycle, fail-closed, with exits.

The worker owns strategy selection, sizing, session/short policy and SL/TP/max
hold exits. It calls ``execute_live_order`` for every entry so the order path
keeps the approval/kill/reconciliation gates and the live order/trade ledger.
Paper tables are never touched. Without an explicit active approval for the
connected account/server/connection/policy, the cycle records a denial and
sends nothing.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import socket
import traceback
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any, Literal, Protocol
from uuid import uuid4

from app.adapters.mt5_client import Rate
from app.adapters.mt5_live import MT5Live
from app.core.config import Settings, get_settings
from app.core.db import SessionLocal
from app.core.logging import configure_logging
from app.execution.live_broker import LiveBroker
from app.execution.orders import Signal, validate_signal
from app.models import (
    Bar,
    Decision,
    LiveBrokerSnapshot,
    LiveOrder,
    LiveTrade,
    Strategy,
    Symbol,
    WorkerRun,
)
from app.services.backtest.engine import BacktestBar
from app.services.ingest import ingest_bars
from app.services.live_resolution import resolve_live_state
from app.services.risk.approvals import (
    LiveGateError,
    compute_policy_hash,
    execute_live_order,
    live_policy_payload,
)
from app.services.risk.engine import size_trade
from app.services.risk.execution_gate import ExecutionContext
from app.services.risk.live_config import live_execution_gate
from app.services.risk.reset import auto_reset_daily
from app.services.strategies.registry import registry
from app.services.worker_lock import acquire_lock, release_lock
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from workers.shutdown import shutdown_requested, sleep_until_stop
from workers.single_instance import WorkerLock

logger = logging.getLogger("workers.live_runtime")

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

DEFAULT_LOCK_TTL_SECONDS = 900


class RateSource(Protocol):
    def copy_rates_range(
        self,
        symbol: str,
        timeframe: str,
        start: datetime,
        end: datetime,
    ) -> list[Rate]: ...


@dataclass
class LiveCycleReport:
    status: str = "ok"
    strategies: int = 0
    signals: int = 0
    filled: int = 0
    rejected: int = 0
    skipped: int = 0
    errors: int = 0
    equity: float | None = None
    open_positions: int = 0
    resolved_orders: int = 0
    resolved_trades: int = 0
    resolution_errors: int = 0
    shadow_intents: int = 0
    broker_snapshot: bool = False
    details: list[dict[str, Any]] = field(default_factory=list)


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _aware(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def _period(timeframe: str) -> int:
    try:
        return TIMEFRAME_SECONDS[timeframe]
    except KeyError as exc:
        raise ValueError(f"unsupported timeframe: {timeframe}") from exc


def _to_backtest_bar(bar: Bar) -> BacktestBar:
    return BacktestBar(
        time=_aware(bar.utc_time),
        open=bar.open,
        high=bar.high,
        low=bar.low,
        close=bar.close,
        volume=bar.volume,
    )


def _last_closed_bar(
    db,
    *,
    symbol_id: int,
    timeframe: str,
    now: datetime,
    period_seconds: int,
) -> Bar | None:
    bars = list(
        db.scalars(
            select(Bar)
            .where(Bar.symbol_id == symbol_id, Bar.timeframe == timeframe)
            .order_by(Bar.utc_time.desc())
            .limit(500)
        )
    )
    for bar in bars:
        if _aware(bar.utc_time) + timedelta(seconds=period_seconds) <= now:
            return bar
    return None


def _bars_through(
    db,
    *,
    symbol_id: int,
    timeframe: str,
    end: datetime,
    limit: int,
) -> list[Bar]:
    bars = list(
        db.scalars(
            select(Bar)
            .where(Bar.symbol_id == symbol_id, Bar.timeframe == timeframe)
            .order_by(Bar.utc_time.desc())
            .limit(limit + 200)
        )
    )
    selected = [bar for bar in bars if _aware(bar.utc_time) <= end]
    return list(reversed(selected))[-limit:]


def _sync_strategy(
    db,
    api: Any,
    *,
    strategy: Strategy,
    now: datetime,
    offset_seconds: int,
) -> str | None:
    period = _period(strategy.timeframe)
    days = 30 if period >= 86400 else 1
    try:
        result = ingest_bars(
            db,
            api,
            strategy.symbol,
            strategy.timeframe,
            _aware(now) - timedelta(days=days),
            _aware(now),
            offset_seconds,
        )
    except Exception as exc:
        return str(exc)
    if result.status != "ok":
        return result.error or result.status
    return None


def _atr(bars: list[BacktestBar], period: int) -> float | None:
    if period <= 0 or len(bars) < period + 1:
        return None
    true_ranges: list[float] = []
    for previous, current in zip(bars[-period - 1 :], bars[-period:], strict=False):
        true_ranges.append(
            max(
                current.high - current.low,
                abs(current.high - previous.close),
                abs(current.low - previous.close),
            )
        )
    return sum(true_ranges) / len(true_ranges)


def _make_live_signal(
    *,
    strategy: Strategy,
    last: BacktestBar,
    bars: list[BacktestBar],
    settings,
    side: Literal["buy", "sell"],
) -> Signal:
    rng = max(last.high - last.low, abs(last.close) * 0.0001, 1e-12)
    params = strategy.parameters or {}
    atr_period = int(params.get("atr_period") or 14)
    atr_multiplier = float(params.get("atr_multiplier") or 1.0)
    atr = _atr(bars, atr_period)
    stop_distance = atr * atr_multiplier if atr else rng
    take_profit_atr = float(params.get("take_profit_atr") or 2.0)
    side_sign = 1.0 if side == "buy" else -1.0
    stop_loss = last.close - side_sign * stop_distance
    take_profit = last.close + side_sign * stop_distance * take_profit_atr
    max_hold_bars = params.get("max_hold_bars")
    if max_hold_bars is not None:
        max_hold = int(max_hold_bars) * _period(strategy.timeframe)
    else:
        max_hold = int(settings.max_hold_seconds or 4 * 3600)
    return Signal(
        strategy_id=int(strategy.id),
        symbol=strategy.symbol,
        side=side,  # type: ignore[arg-type]
        bar_time=last.time,
        price=last.close,
        stop_loss=stop_loss,
        take_profit=take_profit,
        max_hold_seconds=max_hold,
        reason=f"{strategy.type} {side} on {last.time.isoformat()}",
    )


def _open_live_count(db, *, symbol: str | None = None) -> int:
    stmt = select(func.count()).select_from(LiveTrade).where(LiveTrade.status == "open")
    if symbol is not None:
        stmt = stmt.where(LiveTrade.symbol == symbol)
    return int(db.scalar(stmt) or 0)


def _write_broker_snapshot(db, broker) -> bool:
    """Persist one read-only account/position/order snapshot for the dashboard.

    The worker owns the MT5 connection; the API only reads this row. A snapshot
    failure is a monitoring error, never a trading action or blind retry.
    """
    now = _utcnow()
    account = None
    account_error = None
    try:
        account = broker.account()
    except Exception as exc:
        account_error = f"{type(exc).__name__}: {exc}"
    positions: list[dict[str, Any]] = []
    orders: list[dict[str, Any]] = []
    status = "ok"
    error = account_error
    try:
        positions = [asdict(item) for item in broker.positions()]
        orders = [asdict(item) for item in broker.orders()]
    except Exception as exc:
        status = "error"
        error = f"{type(exc).__name__}: {exc}"
    if account is None:
        status = "error"
        error = error or "account_unavailable"
    connection_id = ""
    try:
        connection_id = broker.connection_fingerprint()
    except Exception:
        pass
    row = LiveBrokerSnapshot(
        account=str(account.login) if account is not None else "",
        server=str(account.server) if account is not None else "",
        connection_id=connection_id,
        captured_at=now,
        source="mt5",
        status=status,
        equity=float(account.equity) if account is not None else None,
        balance=float(account.balance) if account is not None else None,
        positions=positions,
        orders=orders,
        error=error,
    )
    try:
        db.add(row)
        db.commit()
        return True
    except Exception:
        db.rollback()
        logger.exception("live_broker_snapshot_write_failed")
        return False


def _position_for_trade(broker: LiveBroker, trade: LiveTrade):
    positions = broker.positions(trade.symbol)
    if trade.position_ticket is not None:
        for position in positions:
            if str(position.ticket) == str(trade.position_ticket):
                return position
    matches = [
        position
        for position in positions
        if position.symbol == trade.symbol
        and abs(position.volume - trade.volume) < 1e-12
        and int(position.magic) == int(trade.magic)
    ]
    if len(matches) == 1:
        return matches[0]
    # A close ticket is authoritative; without it, never guess among several.
    return None


def _exit_reason(trade: LiveTrade, price: float, now: datetime, bar_seconds: int) -> str | None:
    if trade.side == "buy":
        if trade.stop_loss is not None and price <= trade.stop_loss:
            return "stop_loss"
        if trade.take_profit is not None and price >= trade.take_profit:
            return "take_profit"
    else:
        if trade.stop_loss is not None and price >= trade.stop_loss:
            return "stop_loss"
        if trade.take_profit is not None and price <= trade.take_profit:
            return "take_profit"
    if trade.max_hold_seconds is not None:
        if _seconds_between(trade.entry_time, now) >= trade.max_hold_seconds:
            return "max_hold"
    return None


def _close_live_trade(
    db,
    trade: LiveTrade,
    price: float,
    now: datetime,
    broker: LiveBroker,
    *,
    bar_seconds: int,
) -> LiveTrade | None:
    position = _position_for_trade(broker, trade)
    if position is None:
        return None
    result = broker.close(position.ticket, position.volume)
    if not result.accepted:
        return None
    trade.status = "closed"
    trade.exit_time = _aware(now)
    trade.exit_price = float(position.current_price or price)
    trade.position_ticket = str(position.ticket)
    trade.gross_pnl = float(position.profit)
    trade.costs = float(position.commission)
    trade.net_pnl = float(position.profit) - float(position.commission)
    elapsed = (_aware(now) - _aware(trade.entry_time)).total_seconds()
    trade.bars_held = max(0, int(elapsed // max(bar_seconds, 1)))
    order = db.get(LiveOrder, trade.order_id)
    if order is not None:
        order.status = "closed"
    db.commit()
    db.refresh(trade)
    return trade


def _seconds_between(start: datetime, end: datetime) -> float:
    if start.tzinfo is None:
        start = start.replace(tzinfo=UTC)
    if end.tzinfo is None:
        end = end.replace(tzinfo=UTC)
    return (end - start).total_seconds()


def _close_open_exits(db, broker: LiveBroker, now: datetime) -> tuple[int, int]:
    """Close every open live trade whose SL/TP/max-hold is hit, enabled or not."""
    trades = list(db.scalars(select(LiveTrade).where(LiveTrade.status == "open")))
    closed = 0
    errors = 0
    for trade in trades:
        strategy = db.get(Strategy, trade.strategy_id)
        if strategy is None:
            errors += 1
            continue
        symbol_row = db.scalar(
            select(Symbol).where(func.lower(Symbol.mt5_symbol) == trade.symbol.lower())
        )
        if symbol_row is None:
            errors += 1
            continue
        period = _period(strategy.timeframe)
        last_closed = _last_closed_bar(
            db,
            symbol_id=int(symbol_row.id),
            timeframe=strategy.timeframe,
            now=now,
            period_seconds=period,
        )
        if last_closed is None:
            errors += 1
            continue
        reason = _exit_reason(trade, float(last_closed.close), now, period)
        if reason is None:
            continue
        closed_trade = _close_live_trade(
            db,
            trade,
            float(last_closed.close),
            now,
            broker,
            bar_seconds=period,
        )
        if closed_trade is None:
            errors += 1
            continue
        closed += 1
    return closed, errors


def run_cycle(
    db,
    *,
    broker: LiveBroker,
    now: datetime | None = None,
    settings: Settings | None = None,
    sync: bool = False,
    offset_seconds: int = 12_600,
    max_open_positions: int | None = None,
    max_volume: float | None = None,
    shadow: bool | None = None,
) -> LiveCycleReport:
    """Run one live/demo cycle. Entry and exit calls are gated by the ledger."""
    now = _aware(now or _utcnow())
    settings = settings or get_settings()
    shadow_mode = settings.live_shadow if shadow is None else bool(shadow)
    report = LiveCycleReport()

    gate = live_execution_gate(settings, shadow=shadow_mode)
    if not gate.allowed:
        report.status = "disabled"
        report.details.append({"reason": gate.code, "message": gate.message})
        return report

    if broker is None:
        report.status = "error"
        report.errors += 1
        report.details.append({"reason": "broker_unavailable"})
        return report

    account = broker.account()
    if account is None or float(account.equity) <= 0:
        report.status = "error"
        report.errors += 1
        report.details.append({"reason": "broker_account_unavailable"})
        return report
    equity = float(account.equity)
    report.equity = equity

    from app.execution.reconcile import get_kill_switch

    if get_kill_switch(db).active:
        report.status = "paused"
        report.details.append({"reason": "kill_switch_active"})
        return report

    if shadow_mode:
        resolution = {"orders": 0, "trades": 0, "errors": 0, "details": []}
    else:
        resolution = resolve_live_state(
            db,
            broker=broker,
            actor="live-runtime",
            reason="cycle reconciliation",
            now=now,
        )
    report.resolved_orders = resolution["orders"]
    report.resolved_trades = resolution["trades"]
    report.resolution_errors = resolution["errors"]
    report.errors += resolution["errors"]
    if resolution["orders"] or resolution["trades"]:
        report.details.append(
            {
                "reason": "live_reconciliation",
                "orders": resolution["orders"],
                "trades": resolution["trades"],
                "errors": resolution["errors"],
            }
        )
    if shadow_mode:
        closed_exits, exit_errors = 0, 0
    else:
        closed_exits, exit_errors = _close_open_exits(db, broker, now)
    report.errors += exit_errors
    if closed_exits:
        report.details.append({"reason": "exits_closed", "count": closed_exits})

    equity = float(broker.account().equity)
    report.equity = equity

    strategies = list(
        db.scalars(select(Strategy).where(Strategy.enabled.is_(True)).order_by(Strategy.id))
    )
    report.strategies = len(strategies)
    if not strategies:
        report.status = "no_strategies"
        return report

    limit_positions = (
        int(max_open_positions)
        if max_open_positions is not None
        else int(settings.live_max_open_positions)
    )
    max_volume = float(max_volume) if max_volume is not None else float(settings.live_max_volume)

    for strategy in strategies:
        symbol_row = db.scalar(
            select(Symbol).where(func.lower(Symbol.mt5_symbol) == strategy.symbol.lower())
        )
        symbol_settings = symbol_row.settings if symbol_row is not None else None
        if (
            symbol_row is None
            or not symbol_row.is_whitelist
            or not symbol_row.is_tradeable
            or symbol_settings is None
            or not symbol_settings.is_enabled
        ):
            report.skipped += 1
            report.details.append(
                {
                    "strategy_id": strategy.id,
                    "symbol": strategy.symbol,
                    "reason": "symbol_not_tradeable_or_disabled",
                }
            )
            continue
        if symbol_settings.order_type != "market":
            report.skipped += 1
            report.details.append(
                {
                    "strategy_id": strategy.id,
                    "symbol": strategy.symbol,
                    "reason": "pending_not_supported",
                    "order_type": symbol_settings.order_type,
                }
            )
            continue

        try:
            strategy_cls = registry.get(strategy.type)
            period = _period(strategy.timeframe)
            warmup = strategy_cls.warmup_bars(strategy.parameters)

            if sync:
                sync_error = _sync_strategy(
                    db,
                    broker,
                    strategy=strategy,
                    now=now,
                    offset_seconds=offset_seconds,
                )
                if sync_error is not None:
                    report.details.append(
                        {
                            "strategy_id": strategy.id,
                            "symbol": strategy.symbol,
                            "reason": "sync_failed",
                            "error": sync_error,
                        }
                    )

            risk_state, _ = auto_reset_daily(
                db,
                strategy_id=int(strategy.id),
                account_login=str(account.login),
                account_server=str(account.server),
                day_key=now.date().isoformat(),
                equity=equity,
                now=now,
            )
            daily_floor = risk_state.day_start_equity * (
                1.0 - float(settings.live_max_daily_loss_pct) / 100.0
            )
            total_floor = risk_state.total_peak_equity * (
                1.0 - float(settings.live_max_total_drawdown_pct) / 100.0
            )
            if equity < daily_floor or equity < total_floor:
                report.skipped += 1
                report.details.append(
                    {
                        "strategy_id": strategy.id,
                        "symbol": strategy.symbol,
                        "reason": "risk_gate",
                        "equity": equity,
                        "daily_floor": daily_floor,
                        "total_floor": total_floor,
                    }
                )
                continue

            last_closed = _last_closed_bar(
                db,
                symbol_id=int(symbol_row.id),
                timeframe=strategy.timeframe,
                now=now,
                period_seconds=period,
            )
            if last_closed is None:
                report.skipped += 1
                report.details.append(
                    {
                        "strategy_id": strategy.id,
                        "symbol": strategy.symbol,
                        "reason": "no_closed_bar",
                    }
                )
                continue

            bars = _bars_through(
                db,
                symbol_id=int(symbol_row.id),
                timeframe=strategy.timeframe,
                end=_aware(last_closed.utc_time),
                limit=warmup + 200,
            )
            if len(bars) < warmup + 2:
                report.skipped += 1
                report.details.append(
                    {
                        "strategy_id": strategy.id,
                        "symbol": strategy.symbol,
                        "reason": "insufficient_bars",
                        "bars": len(bars),
                        "warmup": warmup,
                    }
                )
                continue

            equity = float(broker.account().equity)
            report.equity = equity
            risk_state.total_peak_equity = max(risk_state.total_peak_equity, equity)
            db.commit()

            if _open_live_count(db, symbol=strategy.symbol) > 0:
                report.skipped += 1
                report.details.append(
                    {
                        "strategy_id": strategy.id,
                        "symbol": strategy.symbol,
                        "reason": "position_open",
                    }
                )
                continue
            if _open_live_count(db) >= limit_positions:
                report.skipped += 1
                report.details.append(
                    {
                        "strategy_id": strategy.id,
                        "symbol": strategy.symbol,
                        "reason": "max_open_positions",
                    }
                )
                continue

            backtest_bars = [_to_backtest_bar(bar) for bar in bars]
            signals = strategy_cls.generate_signals(backtest_bars, strategy.parameters)
            side = signals[-1] if signals else "none"
            if side not in {"buy", "sell"}:
                report.skipped += 1
                report.details.append(
                    {
                        "strategy_id": strategy.id,
                        "symbol": strategy.symbol,
                        "reason": "no_signal",
                        "bar_time": last_closed.utc_time.isoformat(),
                    }
                )
                continue

            symbol_info = broker.symbol(strategy.symbol)
            if symbol_info is None:
                report.skipped += 1
                report.details.append(
                    {
                        "strategy_id": strategy.id,
                        "symbol": strategy.symbol,
                        "reason": "symbol_unavailable",
                    }
                )
                continue

            signal = _make_live_signal(
                strategy=strategy,
                last=_to_backtest_bar(last_closed),
                bars=backtest_bars,
                settings=symbol_settings,
                side=side,  # type: ignore[arg-type]
            )
            contract_size = float(symbol_info.contract_size)
            volume_min = float(symbol_info.volume_min or symbol_settings.volume_min)
            volume_max = min(
                float(symbol_info.volume_max or symbol_settings.volume_max),
                max_volume,
            )
            volume_step = float(symbol_info.volume_step or symbol_settings.volume_step)
            sizing = size_trade(
                equity=equity,
                price=signal.price,
                stop_distance=abs(signal.price - signal.stop_loss),
                contract_size=contract_size,
                risk_percent=(
                    None
                    if symbol_settings.fixed_volume is not None
                    else symbol_settings.risk_percent
                ),
                fixed_volume=symbol_settings.fixed_volume,
                volume_min=volume_min,
                volume_max=volume_max,
                volume_step=volume_step,
                margin_rate=0.0,
            )
            validation = validate_signal(signal, symbol_settings, sizing)
            if not validation.accepted:
                report.rejected += 1
                report.details.append(
                    {
                        "strategy_id": strategy.id,
                        "symbol": strategy.symbol,
                        "reason": validation.reason or "validation_rejected",
                        "code": validation.code,
                        "volume": sizing.volume,
                    }
                )
                continue

            request_id = f"{int(strategy.id)}:{strategy.symbol}:{last_closed.utc_time.isoformat()}"[
                :64
            ]
            payload = live_policy_payload(
                symbol_settings,
                magic=int(settings.live_magic),
                side=side,
                request_id=request_id,
                contract_size=contract_size,
                volume_min=volume_min,
                volume_max=volume_max,
                volume_step=volume_step,
                max_hold_seconds=signal.max_hold_seconds,
            )
            policy_hash = compute_policy_hash(payload)
            decision = Decision(
                strategy_id=int(strategy.id),
                symbol=strategy.symbol,
                timeframe=strategy.timeframe,
                bar_time=_aware(last_closed.utc_time),
                strategy_side=side,
                ml_reason="live runtime",
                ml_evaluated=False,
                ml_filtered=False,
            )
            db.add(decision)
            try:
                db.flush()
            except IntegrityError:
                db.rollback()
                report.skipped += 1
                report.details.append(
                    {
                        "strategy_id": strategy.id,
                        "symbol": strategy.symbol,
                        "reason": "duplicate_bar_decision",
                        "bar_time": last_closed.utc_time.isoformat(),
                    }
                )
                continue

            report.signals += 1
            if shadow_mode:
                report.shadow_intents += 1
                report.details.append(
                    {
                        "strategy_id": strategy.id,
                        "symbol": strategy.symbol,
                        "bar_time": last_closed.utc_time.isoformat(),
                        "side": side,
                        "volume": sizing.volume,
                        "price": signal.price,
                        "stop_loss": signal.stop_loss,
                        "take_profit": signal.take_profit,
                        "reason": "shadow_order_planned",
                    }
                )
                continue
            context = ExecutionContext(
                mode="live",
                account=str(account.login),
                server=str(account.server),
                kill_switch_active=False,
                approval=None,
                symbol=strategy.symbol,
                strategy_id=int(strategy.id),
                volume=sizing.volume,
                price=signal.price,
                stop_loss=signal.stop_loss,
                take_profit=signal.take_profit,
                side=side,
                connection_id=broker.connection_fingerprint(),
                policy_hash=policy_hash,
            )
            try:
                result = execute_live_order(
                    db,
                    context=context,
                    settings=payload,
                    broker=broker,
                )
            except LiveGateError as exc:
                if exc.code == "no_active_approval":
                    report.skipped += 1
                    report.details.append(
                        {
                            "strategy_id": strategy.id,
                            "symbol": strategy.symbol,
                            "reason": "no_active_approval",
                            "message": str(exc),
                        }
                    )
                else:
                    report.rejected += 1
                    report.details.append(
                        {
                            "strategy_id": strategy.id,
                            "symbol": strategy.symbol,
                            "reason": exc.code,
                            "message": str(exc),
                        }
                    )
                continue
            except Exception as exc:
                # Never blind-retry an ambiguous live outcome; the ledger is the
                # source of truth for the next cycle.
                report.errors += 1
                report.details.append(
                    {
                        "strategy_id": strategy.id,
                        "symbol": strategy.symbol,
                        "reason": "cycle_error",
                        "error": f"{exc}\n{traceback.format_exc()}",
                    }
                )
                continue

            if result.status == "filled":
                report.filled += 1
                equity = float(broker.account().equity)
                report.equity = equity
                risk_state.total_peak_equity = max(risk_state.total_peak_equity, equity)
                db.commit()
            elif result.status == "rejected":
                report.rejected += 1
            else:
                report.errors += 1
            report.details.append(
                {
                    "strategy_id": strategy.id,
                    "symbol": strategy.symbol,
                    "bar_time": last_closed.utc_time.isoformat(),
                    "side": side,
                    "accepted": result.status == "filled",
                    "order_id": result.order_id,
                    "broker_ticket": result.broker_ticket,
                    "status": result.status,
                    "reason": result.message,
                }
            )
        except Exception as exc:
                    # Keep one bad strategy from blocking the cycle, but a failed
                    # statement aborts the transaction. Roll it back so the final
                    # counts/snapshot and the next strategy start on a clean session.
                    try:
                        db.rollback()
                    except Exception:
                        pass
                    logger.exception(
                        "strategy_cycle_failed",
                        extra={
                            "strategy_id": int(strategy.id),
                            "symbol": strategy.symbol,
                        },
                    )
                    report.errors += 1
                    report.details.append(
                        {
                            "strategy_id": strategy.id,
                            "symbol": strategy.symbol,
                            "reason": "cycle_error",
                            "error": f"{exc}\n{traceback.format_exc()}",
                        }
                    )

    report.open_positions = _open_live_count(db)
    if report.equity is None:
        account = broker.account()
        if account is not None:
            report.equity = float(account.equity)
    report.broker_snapshot = _write_broker_snapshot(db, broker)
    if not report.broker_snapshot:
        logger.warning("live_broker_snapshot_unavailable")
    if shadow_mode and report.errors == 0:
        report.status = "shadow"
    elif report.filled or report.rejected:
        report.status = "ok"
    elif report.skipped or report.errors:
        report.status = "skipped"
    else:
        report.status = "ok"
    return report


def run_once(
    *,
    broker: LiveBroker,
    settings: Settings | None = None,
    lock_key: str = "live-runtime",
    now: datetime | None = None,
    interval_seconds: int = 60,
    session_factory=SessionLocal,
    sync: bool = False,
    offset_seconds: int = 12_600,
    max_open_positions: int | None = None,
    max_volume: float | None = None,
    shadow: bool | None = None,
) -> LiveCycleReport:
    owner = f"{socket.gethostname()}:{os.getpid()}:{uuid4().hex[:8]}"
    started_at = _aware(now) if now is not None else _utcnow()
    db = session_factory()
    run_db = session_factory()
    run = WorkerRun(
        lock_key=lock_key,
        owner=owner,
        started_at=started_at,
        status="running",
        interval_seconds=interval_seconds,
        mt5_ready=True,
    )
    run_db.add(run)
    run_db.commit()
    acquired = False
    try:
        if not acquire_lock(
            db,
            lock_key=lock_key,
            owner=owner,
            ttl_seconds=DEFAULT_LOCK_TTL_SECONDS,
        ):
            report = LiveCycleReport(status="skipped_lock")
            run.status = "skipped_lock"
            run.finished_at = _utcnow()
            run.exit_code = 0
            run_db.commit()
            return report
        acquired = True
        try:
            report = run_cycle(
                db,
                broker=broker,
                now=now,
                settings=settings,
                sync=sync,
                offset_seconds=offset_seconds,
                max_open_positions=max_open_positions,
                max_volume=max_volume,
                shadow=shadow,
            )
        except Exception:
            logger.exception("live worker cycle failed")
            report = LiveCycleReport(
                status="error",
                errors=1,
                details=[
                    {
                        "phase": "cycle",
                        "error": traceback.format_exc()[-2000:],
                    }
                ],
            )
        run.status = report.status
        run.exit_code = 0 if report.errors == 0 else 2
        run.strategies = report.strategies
        run.signals = report.signals
        run.filled = report.filled
        run.rejected = report.rejected
        run.skipped = report.skipped
        run.errors = report.errors
        run.equity = report.equity
        run.finished_at = _utcnow()
        run.details = {"report": report.details[:20]}
        run_db.commit()
        logger.info(
            "live_worker_cycle",
            extra={
                "worker_run_id": run.id,
                "lock_key": lock_key,
                "status": report.status,
                "strategies": report.strategies,
                "signals": report.signals,
                "filled": report.filled,
                "rejected": report.rejected,
                "skipped": report.skipped,
                "errors": report.errors,
                "shadow_intents": report.shadow_intents,
            },
        )
        return report
    finally:
        if acquired:
            release_lock(db, lock_key=lock_key, owner=owner)
        db.close()
        run_db.close()


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Live/demo runtime worker")
    parser.add_argument("--once", action="store_true", help="run one cycle and exit")
    parser.add_argument("--interval", type=int, default=60, help="loop interval seconds")
    parser.add_argument("--lock-key", default="live-runtime")
    parser.add_argument("--offset-seconds", type=int, default=12_600)
    parser.add_argument("--max-open-positions", type=int, default=None)
    parser.add_argument("--max-volume", type=float, default=None)
    parser.add_argument(
        "--shadow",
        action="store_true",
        default=None,
        help="observation mode: log intended orders, never send",
    )
    parser.add_argument("--sync", action="store_true", help="refresh bars via MT5 first")
    parser.add_argument(
        "--max-cycles", type=int, default=0, help="stop after N cycles (0=infinite)"
    )
    parser.add_argument(
        "--max-errors", type=int, default=0, help="stop after N error cycles (0=infinite)"
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=("DEBUG", "INFO", "WARNING", "ERROR"),
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    settings = get_settings()
    shadow_mode = bool(args.shadow or settings.live_shadow)
    logging.basicConfig(
        level=getattr(logging, args.log_level),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    configure_logging(
        args.log_level,
        settings.log_dir,
        json_logs=True,
        max_bytes=settings.log_max_bytes,
        backup_count=settings.log_backup_count,
        log_name="worker",
    )
    gate = live_execution_gate(settings, shadow=shadow_mode)
    if not gate.allowed:
        print(
            json.dumps(
                {"status": "disabled", "reason": gate.code, "message": gate.message},
                ensure_ascii=False,
            )
        )
        return 2

    broker = MT5Live()
    if not broker.initialize():
        print(
            json.dumps(
                {
                    "status": "error",
                    "reason": "mt5_unavailable",
                    "message": broker.last_error(),
                },
                ensure_ascii=False,
            )
        )
        return 2
    try:
        if args.once:
            report = run_once(
                broker=broker,
                settings=settings,
                lock_key=args.lock_key,
                interval_seconds=args.interval,
                sync=args.sync,
                offset_seconds=args.offset_seconds,
                max_open_positions=args.max_open_positions,
                max_volume=args.max_volume,
                shadow=args.shadow,
            )
            print(json.dumps(asdict(report), ensure_ascii=False, default=str))
            return 0 if report.errors == 0 else 2

        logger.info("live worker loop started (interval=%ss)", args.interval)
        cycles = 0
        error_cycles = 0
        while not shutdown_requested():
            report = run_once(
                broker=broker,
                settings=settings,
                lock_key=args.lock_key,
                interval_seconds=args.interval,
                sync=args.sync,
                offset_seconds=args.offset_seconds,
                max_open_positions=args.max_open_positions,
                max_volume=args.max_volume,
                shadow=args.shadow,
            )
            print(json.dumps(asdict(report), ensure_ascii=False, default=str))
            cycles += 1
            if report.errors:
                error_cycles += 1
            else:
                error_cycles = 0
            if args.max_cycles and cycles >= args.max_cycles:
                logger.info("live worker stopped: max cycles reached")
                break
            if args.max_errors and error_cycles >= args.max_errors:
                logger.info("live worker stopped: max error cycles reached")
                break
            if sleep_until_stop(args.interval):
                break
        logger.info("live worker stopped: shutdown flag")
        return 0
    except KeyboardInterrupt:
        logger.info("live worker stopped")
        return 0
    finally:
        broker.shutdown()


def _single_instance(func):
    """Ensure only one paper/live worker owns the terminal/stack."""

    def wrapper(argv: list[str] | None = None) -> int:
        lock = WorkerLock()
        if not lock.acquire():
            print(json.dumps({"status": "error", "reason": "another_worker_running"}))
            return 3
        try:
            return func(argv)
        finally:
            lock.release()

    return wrapper


main = _single_instance(main)


if __name__ == "__main__":
    raise SystemExit(main())
