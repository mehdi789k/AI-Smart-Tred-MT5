"""Repair market-data gaps from tick history and keep tracked symbols fresh.

The broker sometimes omits a multi-hour block of bars (maintenance, feed
outage).  Bars can be rebuilt from the tick stream for that block, after which
the normal watermark can advance.  When ticks do not cover a gap of more than
one bar, the repair fails closed: the watermark is left untouched and the
error is recorded, so no silent history loss happens.

Tick times are naive broker/server clock values; the same offset used by the
ingest (``server - UTC``) converts them to UTC.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Protocol

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.adapters.mt5_client import Rate, Tick
from app.core.timeutil import server_to_utc, utc_to_server
from app.models.bar import Bar, DataSyncState
from app.models.symbol import Symbol
from app.services import ingest

logger = logging.getLogger(__name__)

MAX_TICK_BARS_PER_GROUP = 2000
RECENT_SUCCESS = timedelta(minutes=15)


class RepairSource(Protocol):
    def copy_rates_range(
        self, symbol: str, timeframe: str, start: datetime, end: datetime
    ) -> list[Rate]:
        ...

    def copy_ticks_range(
        self, symbol: str, start: datetime, end: datetime
    ) -> list[Tick]:
        ...


@dataclass(frozen=True)
class RepairResult:
    status: str
    bars_filled: int = 0
    missing_bars: int = 0
    last_utc: datetime | None = None
    error: str | None = None


@dataclass(frozen=True)
class MaintenanceResult:
    symbol: str
    timeframe: str
    status: str
    bars_filled: int = 0
    missing_bars: int = 0
    last_utc: datetime | None = None
    error: str | None = None


def rates_from_ticks(
    ticks: list[Tick],
    timeframe: str,
    offset_seconds: int,
    anchor: datetime | None = None,
) -> list[Rate]:
    """Aggregate ticks into OHLCV bars on the broker's server-clock grid.

    ``anchor`` is an existing bar on the broker grid (UTC); tick times are
    not grid-aligned, so bucketing them from the epoch would put bars on the
    wrong boundary (e.g. :00 UTC instead of the broker's :30 server grid).
    """
    period = ingest._timeframe_seconds(timeframe)
    buckets: dict[datetime, list[Tick]] = {}
    for tick in ticks:
        if tick.volume <= 0 and tick.bid <= 0 and tick.ask <= 0 and tick.last <= 0:
            continue
        tick_utc = server_to_utc(tick.time, offset_seconds)
        if anchor is None:
            seconds = int(tick_utc.timestamp())
            bucket = datetime.fromtimestamp(seconds // period * period, tz=UTC)
        else:
            steps = int((tick_utc - anchor).total_seconds() // period)
            bucket = anchor + timedelta(seconds=steps * period)
        buckets.setdefault(bucket, []).append(tick)

    rates: list[Rate] = []
    for bucket in sorted(buckets):
        rows = buckets[bucket]
        bids = [tick.bid for tick in rows if tick.bid > 0]
        lasts = [tick.last for tick in rows if tick.last > 0]
        asks = [tick.ask for tick in rows if tick.ask > 0]
        series = lasts or bids or asks
        if not series:
            continue
        rates.append(
            Rate(
                time=bucket,
                open=series[0],
                high=max(series),
                low=min(series),
                close=series[-1],
                tick_volume=sum(tick.volume for tick in rows),
            )
        )
    return rates


def _bar_times(
    db: Session, symbol_id: int, timeframe: str, start: datetime, end: datetime
) -> list[datetime]:
    rows = db.execute(
        select(Bar.utc_time).where(
            Bar.symbol_id == symbol_id,
            Bar.timeframe == timeframe,
            Bar.utc_time >= start,
            Bar.utc_time <= end,
        )
    ).all()
    return [ingest._as_utc(row[0]) for row in rows]


def _failure(
    db: Session,
    symbol_id: int,
    timeframe: str,
    message: str,
) -> RepairResult:
    state = ingest.get_sync_state(db, symbol_id, timeframe)
    state.status = "error"
    state.error = message
    state.bars_fetched = 0
    try:
        db.commit()
    except Exception as exc:  # pragma: no cover - defensive
        db.rollback()
        return RepairResult("error", error=f"{message}; state update failed: {exc}")
    return RepairResult(
        "error",
        last_utc=ingest._as_utc(state.last_utc),
        error=message,
    )


def _floor_to_grid(value: datetime, anchor: datetime, period: timedelta) -> datetime:
    steps = int((value - anchor).total_seconds() // period.total_seconds())
    return anchor + timedelta(seconds=steps * period.total_seconds())


def repair_gaps(
    db: Session,
    api: RepairSource,
    symbol: str,
    timeframe: str,
    offset_seconds: int,
    start_utc: datetime,
    end_utc: datetime,
) -> RepairResult:
    """Fill multi-bar gaps from ticks, refresh terminal bars, advance the watermark.

    The window is ``[start_utc, end_utc]``.  Bars missing from both the terminal
    and the database are rebuilt from ticks; terminal-only bars are upserted.
    If more than one bar remains missing after that, the state is marked
    ``error`` and ``last_utc`` is not moved.
    """
    symbol_row = ingest.get_symbol(db, symbol)
    if symbol_row is None:
        return RepairResult("error", error=f"symbol not found: {symbol!r}")
    if not hasattr(api, "copy_ticks_range"):
        return RepairResult("error", error="tick source unavailable; cannot repair gaps")

    start = ingest._ensure_utc(start_utc)
    end = ingest._ensure_utc(end_utc)
    if start >= end:
        return RepairResult("error", error="start_utc must be before end_utc")

    period = timedelta(seconds=ingest._timeframe_seconds(timeframe))
    margin = period * 7

    raw = api.copy_rates_range(
        symbol,
        timeframe,
        utc_to_server(start - margin, offset_seconds),
        utc_to_server(end + margin, offset_seconds),
    )
    terminal = [
        ingest._rate_to_utc(rate, offset_seconds)
        for rate in (raw or [])
        if start - margin <= ingest._ensure_utc(rate.time) <= end + margin
    ]
    terminal.sort(key=lambda rate: rate.time)
    terminal_times = {rate.time for rate in terminal}
    db_times = set(
        _bar_times(db, symbol_row.id, timeframe, start - margin, end + margin)
    )
    known = terminal_times | db_times
    if not known:
        return _failure(
            db,
            symbol_row.id,
            timeframe,
            f"no bars returned by terminal or database for {symbol} {timeframe}",
        )

    # Anchor the bar grid on an existing bar so broker-specific session
    # offsets (e.g. :30 bars) are respected instead of assuming UTC midnight.
    anchor = min(known)
    if anchor > start:
        anchor = start
    first = _floor_to_grid(start, anchor, period)
    last = _floor_to_grid(end, anchor, period)
    expected: list[datetime] = []
    bucket = first
    while bucket <= last:
        expected.append(bucket)
        bucket += period

    missing = [bucket for bucket in expected if bucket not in known]
    groups: list[list[datetime]] = []
    for bucket in missing:
        if groups and bucket - groups[-1][-1] == period:
            groups[-1].append(bucket)
        else:
            groups.append([bucket])

    filled = 0
    for group in groups:
        if len(group) > MAX_TICK_BARS_PER_GROUP:
            continue
        ticks = api.copy_ticks_range(
            symbol,
            utc_to_server(group[0], offset_seconds),
            utc_to_server(group[-1] + period, offset_seconds),
        )
        rates = [
            rate
            for rate in rates_from_ticks(
                ticks, timeframe, offset_seconds, anchor=min(known)
            )
            if group[0] <= rate.time <= group[-1]
        ]
        if len(rates) != len(group):
            continue
        ingest.upsert_rates(db, symbol_row.id, timeframe, rates)
        filled += len(rates)

    # Pull in anything the terminal has that the database is missing.
    terminal_only = [rate for rate in terminal if rate.time not in db_times]
    if terminal_only:
        ingest.upsert_rates(db, symbol_row.id, timeframe, terminal_only)
    db.flush()

    db_after = set(_bar_times(db, symbol_row.id, timeframe, start, end))
    remaining = [bucket for bucket in expected if bucket not in db_after]
    if len(remaining) > 1:
        preview = ", ".join(bucket.isoformat() for bucket in remaining[:5])
        return _failure(
            db,
            symbol_row.id,
            timeframe,
            f"gap not fillable ({len(remaining)} bars): {preview}",
        )

    window_bars = _bar_times(db, symbol_row.id, timeframe, start, end)
    last_bar = max(window_bars) if window_bars else None
    if last_bar is None or last_bar < end - period:
        return _failure(
            db,
            symbol_row.id,
            timeframe,
            "data ends before the window end"
            if last_bar is None
            else f"data ends at {last_bar.isoformat()} before the window end {end.isoformat()}",
        )

    state = ingest.get_sync_state(db, symbol_row.id, timeframe)
    previous = ingest._as_utc(state.last_utc)
    new_last = max([value for value in (previous, last_bar) if value is not None])
    total = int(
        db.scalar(
            select(func.count())
            .select_from(Bar)
            .where(Bar.symbol_id == symbol_row.id, Bar.timeframe == timeframe)
        )
        or 0
    )
    state.last_utc = new_last
    state.last_success_at = datetime.now(UTC)
    state.bars_fetched = total
    state.status = "ok"
    state.error = None
    db.commit()
    return RepairResult(
        "ok",
        bars_filled=filled,
        missing_bars=len(remaining),
        last_utc=new_last,
    )


def window_start_for(
    last_utc: datetime | None,
    period: timedelta,
    now: datetime,
    *,
    max_lookback_days: int,
) -> tuple[datetime | None, str | None]:
    """Return a repair window start, refusing blind jumps over old watermarks."""
    limit = now - timedelta(days=max_lookback_days)
    if last_utc is None:
        return limit, None
    if last_utc < limit - period:
        return None, (
            f"watermark {last_utc.isoformat()} is older than the "
            f"{max_lookback_days}-day lookback; run a manual backfill"
        )
    return max(last_utc - period, limit), None


def ensure_market_data(
    db: Session,
    api: RepairSource,
    *,
    now: datetime,
    offset_seconds: int,
    lookback_days: int = 7,
    symbol: str | None = None,
    timeframe: str | None = None,
) -> list[MaintenanceResult]:
    """Refresh whitelisted symbol/timeframes that are stale or in an error state.

    Fresh rows with a recent success are skipped.  Rows older than the lookback
    are reported rather than advanced, so a long outage never jumps the
    watermark over data this tool never saw.
    """
    if not hasattr(api, "copy_ticks_range"):
        return []

    symbols = list(
        db.scalars(
            select(Symbol)
            .where(Symbol.is_whitelist.is_(True))
            .order_by(Symbol.id)
        )
    )
    if symbol is not None:
        symbols = [row for row in symbols if row.mt5_symbol.lower() == symbol.lower()]

    results: list[MaintenanceResult] = []
    for symbol_row in symbols:
        states = list(
            db.scalars(
                select(DataSyncState)
                .where(DataSyncState.symbol_id == symbol_row.id)
                .order_by(DataSyncState.timeframe)
            )
        )
        for state in states:
            if timeframe is not None and state.timeframe != timeframe:
                continue
            period = timedelta(seconds=ingest._timeframe_seconds(state.timeframe))
            last = ingest._as_utc(state.last_utc)
            recent_change = (
                state.updated_at is not None
                and now - ingest._as_utc(state.updated_at) <= RECENT_SUCCESS
            )
            fresh = last is not None and (
                now - last
            ) <= timedelta(seconds=2 * period.total_seconds())
            if state.status == "ok" and fresh and recent_change:
                continue
            if state.status == "error" and recent_change:
                continue

            max_lookback = 30 if period >= timedelta(days=1) else lookback_days
            start, error = window_start_for(last, period, now, max_lookback_days=max_lookback)
            if error is not None or start is None:
                results.append(
                    MaintenanceResult(
                        symbol=symbol_row.mt5_symbol,
                        timeframe=state.timeframe,
                        status="error",
                        last_utc=last,
                        error=error or "unable to build a repair window",
                    )
                )
                continue

            result = repair_gaps(
                db,
                api,
                symbol_row.mt5_symbol,
                state.timeframe,
                offset_seconds,
                start,
                now,
            )
            results.append(
                MaintenanceResult(
                    symbol=symbol_row.mt5_symbol,
                    timeframe=state.timeframe,
                    status=result.status,
                    bars_filled=result.bars_filled,
                    missing_bars=result.missing_bars,
                    last_utc=result.last_utc,
                    error=result.error,
                )
            )
    return results