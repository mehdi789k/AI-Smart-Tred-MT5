"""Paper runtime worker: one DB cycle at a time, fail-closed, no live orders.

The worker owns the single-runner lock, loads enabled strategies, evaluates the
last closed bar on the strategy timeframe, executes paper fills, manages SL/TP/
max-hold exits and keeps the daily/total risk peaks. It never sends a real order;
live execution is a separate gated adapter/task.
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
from typing import Any, Protocol
from uuid import uuid4

from app.adapters.mt5_client import Rate, Tick
from app.core.config import get_settings
from app.core.db import SessionLocal
from app.core.logging import configure_logging
from app.execution.orders import Signal
from app.execution.paper import check_paper_exits, execute_paper
from app.models import (
    Bar,
    Decision,
    KillSwitchState,
    PaperTrade,
    Strategy,
    Symbol,
    WorkerRun,
)
from app.models.bar import DataSyncState
from app.services.backtest.engine import BacktestBar
from app.services.data_repair import ensure_market_data, repair_gaps, window_start_for
from app.services.logs_retention import maybe_prune_logs
from app.services.risk.reset import auto_reset_daily
from app.services.strategies.registry import registry
from app.services.worker_lock import acquire_lock, release_lock
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from workers.shutdown import shutdown_requested, sleep_until_stop
from workers.single_instance import WorkerLock

logger = logging.getLogger("workers.runtime")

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

    def copy_ticks_range(
        self, symbol: str, start: datetime, end: datetime
    ) -> list[Tick]: ...


@dataclass
class CycleReport:
    status: str = "ok"
    strategies: int = 0
    signals: int = 0
    filled: int = 0
    rejected: int = 0
    skipped: int = 0
    errors: int = 0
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


def _as_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def _sync_strategy(
    db,
    api: RateSource,
    *,
    strategy: Strategy,
    now: datetime,
    offset_seconds: int,
) -> str | None:
    """Refresh the strategy timeframe, rebuilding multi-bar gaps from ticks."""
    symbol_row = db.scalar(
        select(Symbol).where(func.lower(Symbol.mt5_symbol) == strategy.symbol.lower())
    )
    if symbol_row is None:
        return f"symbol not found: {strategy.symbol!r}"
    state = db.scalar(
        select(DataSyncState).where(
            DataSyncState.symbol_id == symbol_row.id,
            DataSyncState.timeframe == strategy.timeframe,
        )
    )
    period = timedelta(seconds=_period(strategy.timeframe))
    max_lookback = 30 if period >= timedelta(days=1) else 7
    start, error = window_start_for(
        _as_utc(state.last_utc if state is not None else None),
        period,
        _aware(now),
        max_lookback_days=max_lookback,
    )
    if error is not None or start is None:
        return error or "unable to build a repair window"
    result = repair_gaps(
        db,
        api,
        strategy.symbol,
        strategy.timeframe,
        offset_seconds,
        start,
        _aware(now),
    )
    if result.status != "ok":
        return result.error or result.status
    return None


def _make_signal(
    *,
    strategy: Strategy,
    strategy_cls,
    last: BacktestBar,
    settings,
    side: str,
) -> Signal:
    rng = max(last.high - last.low, abs(last.close) * 0.0001, 1e-12)
    side_sign = 1.0 if side == "buy" else -1.0
    stop_distance = rng
    stop_loss = last.close - side_sign * stop_distance
    take_profit = last.close + side_sign * stop_distance * 2.0
    max_hold = settings.max_hold_seconds or 4 * 3600
    return Signal(
        strategy_id=strategy.id,
        symbol=strategy.symbol,
        side=side,  # type: ignore[arg-type]
        bar_time=last.time,
        price=last.close,
        stop_loss=stop_loss,
        take_profit=take_profit,
        max_hold_seconds=max_hold,
        reason=f"{strategy_cls.name} {side} on {last.time.isoformat()}",
    )


def _open_position_count(db, *, symbol: str | None = None) -> int:
    stmt = select(func.count()).select_from(PaperTrade).where(PaperTrade.status == "open")
    if symbol is not None:
        stmt = stmt.where(PaperTrade.symbol == symbol)
    return int(db.scalar(stmt) or 0)


def run_cycle(
    db,
    *,
    equity: float = 10_000.0,
    now: datetime | None = None,
    api: RateSource | None = None,
    sync: bool = False,
    offset_seconds: int = 12_600,
    max_open_positions: int = 2,
) -> CycleReport:
    """Run one paper cycle. Commits per strategy; failures do not partial-fill."""
    now = _aware(now or _utcnow())
    report = CycleReport()

    kill_switch = db.scalar(select(KillSwitchState).limit(1))
    if kill_switch is not None and kill_switch.active:
        report.status = "paused"
        report.details.append({"reason": "kill_switch_active"})
        return report

    try:
        pruned = maybe_prune_logs(db, now=now)
        if pruned is not None:
            report.details.append(
                {
                    "log_prune": {
                        "decisions_deleted": pruned.decisions_deleted,
                        "execution_deleted": pruned.execution_deleted,
                    }
                }
            )
    except Exception:
        logger.exception("log retention maintenance failed")
        report.details.append({"log_prune_error": "maintenance failed"})

    strategies = list(
        db.scalars(select(Strategy).where(Strategy.enabled.is_(True)).order_by(Strategy.id))
    )
    report.strategies = len(strategies)
    if not strategies:
        report.details.extend(
            _maintenance_details(db, api, now=now, offset_seconds=offset_seconds)
        )
        report.status = "no_strategies"
        return report

    for strategy in strategies:
        symbol_row = db.scalar(
            select(Symbol).where(func.lower(Symbol.mt5_symbol) == strategy.symbol.lower())
        )
        settings = symbol_row.settings if symbol_row is not None else None
        if (
            symbol_row is None
            or not symbol_row.is_whitelist
            or not symbol_row.is_tradeable
            or settings is None
            or not settings.is_enabled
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

        try:
            strategy_cls = registry.get(strategy.type)
            period = _period(strategy.timeframe)
            warmup = strategy_cls.warmup_bars(strategy.parameters)

            if sync and api is not None:
                sync_error = _sync_strategy(
                    db,
                    api,
                    strategy=strategy,
                    now=now,
                    offset_seconds=offset_seconds,
                )
                if sync_error is not None:
                    # Keep the cycle running on the last ingested bars; a broker
                    # gap in the sync window is a freshness warning, not a reason
                    # to skip an otherwise valid paper cycle.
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
                strategy_id=strategy.id,
                account_login="paper",
                account_server="paper",
                day_key=now.date().isoformat(),
                equity=equity,
                now=now,
            )
            if (
                equity < risk_state.day_start_equity * 0.98
                or equity < risk_state.total_peak_equity * 0.90
            ):
                report.skipped += 1
                report.details.append(
                    {
                        "strategy_id": strategy.id,
                        "symbol": strategy.symbol,
                        "reason": "risk_gate",
                    }
                )
                continue

            last_closed = _last_closed_bar(
                db,
                symbol_id=symbol_row.id,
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
                symbol_id=symbol_row.id,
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

            # Manage open exits before evaluating a new entry. SQLite may store
            # timezone-aware datetimes as naive; normalize the comparison clock.
            exit_now = now
            sample_entry = db.scalar(
                select(PaperTrade.entry_time).where(PaperTrade.status == "open").limit(1)
            )
            if sample_entry is not None and sample_entry.tzinfo is None and now.tzinfo is not None:
                exit_now = now.replace(tzinfo=None)
            closed_trades = check_paper_exits(
                db,
                symbol=strategy.symbol,
                price=last_closed.close,
                now=exit_now,
                bar_seconds=period,
            )
            if closed_trades:
                for trade in closed_trades:
                    equity += float(trade.net_pnl or 0.0)
                    risk_state.total_peak_equity = max(risk_state.total_peak_equity, equity)
                db.commit()

            if _open_position_count(db, symbol=strategy.symbol) > 0:
                report.skipped += 1
                report.details.append(
                    {
                        "strategy_id": strategy.id,
                        "symbol": strategy.symbol,
                        "reason": "position_open",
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

            if _open_position_count(db) >= max_open_positions:
                report.skipped += 1
                report.details.append(
                    {
                        "strategy_id": strategy.id,
                        "symbol": strategy.symbol,
                        "reason": "max_open_positions",
                    }
                )
                continue

            signal = _make_signal(
                strategy=strategy,
                strategy_cls=strategy_cls,
                last=_to_backtest_bar(last_closed),
                settings=settings,
                side=side,
            )
            decision = Decision(
                strategy_id=strategy.id,
                symbol=strategy.symbol,
                timeframe=strategy.timeframe,
                bar_time=_aware(last_closed.utc_time),
                strategy_side=side,
                ml_reason="paper runtime",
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

            result = execute_paper(
                db,
                signal=signal,
                settings=settings,
                equity=equity,
                now=now,
                max_open_positions=1,
            )
            if result.accepted:
                report.signals += 1
                report.filled += 1
                risk_state.total_peak_equity = max(risk_state.total_peak_equity, equity)
                db.commit()
            else:
                report.signals += 1
                report.rejected += 1
                risk_state.total_peak_equity = max(risk_state.total_peak_equity, equity)
                db.commit()
            report.details.append(
                {
                    "strategy_id": strategy.id,
                    "symbol": strategy.symbol,
                    "bar_time": last_closed.utc_time.isoformat(),
                    "side": side,
                    "accepted": result.accepted,
                    "order_id": result.order_id,
                    "trade_id": result.trade_id,
                    "reason": result.reason,
                }
            )
        except Exception as exc:  # keep one bad strategy from blocking the cycle
            db.rollback()
            report.errors += 1
            report.details.append(
                {
                    "strategy_id": strategy.id,
                    "symbol": strategy.symbol,
                    "reason": "cycle_error",
                    "error": f"{exc}\n{traceback.format_exc()}",
                }
            )

    report.details.extend(
        _maintenance_details(db, api, now=now, offset_seconds=offset_seconds)
    )

    if report.filled or report.rejected:
        report.status = "ok"
    elif report.skipped or report.errors:
        report.status = "skipped"
    else:
        report.status = "ok"
    return report


def _maintenance_details(
    db,
    api: RateSource | None,
    *,
    now: datetime,
    offset_seconds: int,
    lookback_days: int = 7,
) -> list[dict[str, Any]]:
    """Refresh tracked symbols/TFs that are stale or erroring (fail-soft)."""
    if api is None or not hasattr(api, "copy_ticks_range"):
        return []
    try:
        items = ensure_market_data(
            db,
            api,
            now=now,
            offset_seconds=offset_seconds,
            lookback_days=lookback_days,
        )
    except Exception:
        logger.exception("market data maintenance failed")
        return [{"phase": "market_data", "reason": "maintenance_error"}]
    details = []
    for item in items:
        if item.status != "ok":
            details.append(
                {
                    "phase": "market_data",
                    "symbol": item.symbol,
                    "timeframe": item.timeframe,
                    "reason": "sync_failed",
                    "error": item.error,
                }
            )
    return details


def run_once(
    *,
    equity: float = 10_000.0,
    lock_key: str = "paper-runtime",
    api: RateSource | None = None,
    sync: bool = False,
    offset_seconds: int = 12_600,
    max_open_positions: int = 2,
    now: datetime | None = None,
    interval_seconds: int = 60,
    session_factory=SessionLocal,
) -> CycleReport:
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
        equity=equity,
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
            report = CycleReport(status="skipped_lock")
            run.status = "skipped_lock"
            run.finished_at = _utcnow()
            run.exit_code = 0
            run_db.commit()
            return report
        acquired = True
        try:
            report = run_cycle(
                db,
                equity=equity,
                now=now,
                api=api,
                sync=sync,
                offset_seconds=offset_seconds,
                max_open_positions=max_open_positions,
            )
        except Exception:
            logger.exception("worker cycle failed")
            report = CycleReport(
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
        run.finished_at = _utcnow()
        run.details = {"report": report.details[:20]}
        run_db.commit()
        logger.info(
            "worker_cycle",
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
            },
        )
        return report
    finally:
        if acquired:
            release_lock(db, lock_key=lock_key, owner=owner)
        db.close()
        run_db.close()


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Paper runtime worker")
    parser.add_argument("--once", action="store_true", help="run one cycle and exit")
    parser.add_argument("--interval", type=int, default=60, help="loop interval seconds")
    parser.add_argument("--equity", type=float, default=10_000.0)
    parser.add_argument("--lock-key", default="paper-runtime")
    parser.add_argument("--offset-seconds", type=int, default=12_600)
    parser.add_argument("--max-open-positions", type=int, default=2)
    parser.add_argument("--sync", action="store_true", help="refresh bars via MT5 first")
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=("DEBUG", "INFO", "WARNING", "ERROR"),
    )
    return parser


def _single_instance(func):
    """Ensure only one paper/live worker loop owns the stack."""

    def wrapper(argv: list[str] | None = None) -> int | None:
        lock = WorkerLock()
        if not lock.acquire():
            print(json.dumps({"status": "error", "reason": "another_worker_running"}))
            return 3
        try:
            return func(argv)
        finally:
            lock.release()

    return wrapper


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    settings = get_settings()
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
    api = None
    if args.sync:
        from app.adapters.factory import MT5UnavailableError, get_mt5_client

        try:
            api = get_mt5_client()
        except MT5UnavailableError as exc:
            logger.error("MT5 unavailable: %s", exc)
            return 2

    if args.once:
        report = run_once(
            equity=args.equity,
            lock_key=args.lock_key,
            api=api,
            sync=args.sync,
            offset_seconds=args.offset_seconds,
            max_open_positions=args.max_open_positions,
            interval_seconds=args.interval,
        )
        print(json.dumps(asdict(report), ensure_ascii=False, default=str))
        return 0 if report.errors == 0 else 2

    logger.info("paper worker loop started (interval=%ss)", args.interval)
    try:
        while not shutdown_requested():
            report = run_once(
                equity=args.equity,
                lock_key=args.lock_key,
                api=api,
                sync=args.sync,
                offset_seconds=args.offset_seconds,
                max_open_positions=args.max_open_positions,
                interval_seconds=args.interval,
            )
            logger.info("cycle: %s", json.dumps(asdict(report), ensure_ascii=False, default=str))
            if sleep_until_stop(args.interval):
                break
        logger.info("paper worker stopped: shutdown flag")
        return 0
    except KeyboardInterrupt:
        logger.info("paper worker stopped")
        return 0


main = _single_instance(main)


if __name__ == "__main__":
    raise SystemExit(main())
