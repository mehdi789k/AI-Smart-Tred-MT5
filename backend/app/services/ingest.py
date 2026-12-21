from __future__ import annotations

import logging
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Protocol

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.adapters.mt5_client import Rate
from app.core.timeutil import server_to_utc, utc_to_server
from app.models.bar import Bar, DataSyncState
from app.models.symbol import Symbol

logger = logging.getLogger(__name__)


class IngestError(Exception):
    pass


class RateSource(Protocol):
    def copy_rates_range(
        self,
        symbol: str,
        timeframe: str,
        start: datetime,
        end: datetime,
    ) -> list[Rate]:
        ...


@dataclass(frozen=True)
class IngestResult:
    status: str
    bars: int
    last_utc: datetime | None
    error: str | None = None


_TIMEFRAME_SECONDS = {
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


def _timeframe_seconds(timeframe: str) -> int:
    try:
        return _TIMEFRAME_SECONDS[timeframe]
    except KeyError as exc:
        raise IngestError(f"unsupported timeframe: {timeframe}") from exc


def _ensure_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _as_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _rate_to_utc(rate: Rate, offset_seconds: int) -> Rate:
    return Rate(
        time=server_to_utc(rate.time, offset_seconds),
        open=rate.open,
        high=rate.high,
        low=rate.low,
        close=rate.close,
        tick_volume=rate.tick_volume,
        real_volume=rate.real_volume,
    )


def _missing_bar_count(
    rates: Sequence[Rate],
    coverage_seconds: timedelta,
) -> int:
    """Count missing bars in a contiguous-ish series (one-bar tolerance)."""
    tolerance = timedelta(seconds=1)
    total = 0
    for prev, curr in zip(rates, rates[1:], strict=False):
        span = (curr.time - prev.time) / coverage_seconds
        if span > 1 + tolerance / coverage_seconds:
            total += max(0, round(span) - 1)
    return total


def _covers(
    rates: Sequence[Rate],
    start: datetime,
    end: datetime,
    coverage_seconds: timedelta,
) -> bool:
    if not rates:
        return False
    tolerance = timedelta(seconds=1)
    if rates[-1].time + coverage_seconds < end - tolerance:
        return False
    if rates[0].time > start + coverage_seconds + tolerance:
        # A real hole before the window start (e.g. the broker is missing
        # several hours) must not be treated as coverage: the watermark would
        # jump forward and lose history. Only one bar of start-edge lag is
        # acceptable (a broker day grid can start one bar after the window).
        return False
    # The newest available bar must cover the window end and the series must
    # be contiguous, with at most one missing bar anywhere: brokers routinely
    # omit a single hourly bar (e.g. a maintenance/deal-break print), and
    # rejecting the whole sync would stall daily use. Two or more missing
    # bars is a real outage and still fails loudly.
    if _missing_bar_count(rates, coverage_seconds) > 1:
        return False
    return True


def fetch_rates(
    api: RateSource,
    symbol: str,
    timeframe: str,
    start_utc: datetime,
    end_utc: datetime,
    offset_seconds: int,
) -> list[Rate]:
    """Fetch bars, convert server time to UTC, and retry with a one-bar overlap."""
    start_utc = _ensure_utc(start_utc)
    end_utc = _ensure_utc(end_utc)
    if start_utc >= end_utc:
        raise IngestError("start_utc must be before end_utc")

    bar_seconds = _timeframe_seconds(timeframe)
    current_start = start_utc
    current_end = end_utc
    last_error = ""

    for _ in range(2):
        server_start = utc_to_server(current_start, offset_seconds)
        server_end = utc_to_server(current_end, offset_seconds)
        try:
            raw = api.copy_rates_range(symbol, timeframe, server_start, server_end)
        except Exception as exc:
            last_error = str(exc)
        else:
            rates = [_rate_to_utc(rate, offset_seconds) for rate in (raw or [])]
            rates = [rate for rate in rates if rate.time <= end_utc]
            missing = _missing_bar_count(rates, timedelta(seconds=bar_seconds))
            if missing:
                logger.warning(
                    "data gap: %s %s has %d missing bar(s) between %s and %s",
                    symbol,
                    timeframe,
                    missing,
                    rates[0].time.isoformat() if rates else "n/a",
                    rates[-1].time.isoformat() if rates else "n/a",
                )
            if _covers(rates, start_utc, end_utc, timedelta(seconds=bar_seconds)):
                return rates
            if rates:
                last_error = (
                    "coverage missing: "
                    f"first={rates[0].time.isoformat()}, last={rates[-1].time.isoformat()}"
                )
            else:
                last_error = "no rates returned"

        current_start -= timedelta(seconds=bar_seconds)
        current_end += timedelta(seconds=bar_seconds)

    raise IngestError(f"data coverage failed for {symbol} {timeframe}: {last_error}")


def _find_symbol(db: Session, symbol: str) -> Symbol | None:
    return db.scalar(select(Symbol).where(func.lower(Symbol.mt5_symbol) == symbol.strip().lower()))


def _get_state(db: Session, symbol_id: int, timeframe: str) -> DataSyncState:
    state = db.scalar(
        select(DataSyncState).where(
            DataSyncState.symbol_id == symbol_id,
            DataSyncState.timeframe == timeframe,
        )
    )
    if state is None:
        state = DataSyncState(symbol_id=symbol_id, timeframe=timeframe)
        db.add(state)
        db.flush()
    return state


def upsert_rates(
    db: Session,
    symbol_id: int,
    timeframe: str,
    rates: Sequence[Rate],
) -> None:
    """Insert/update bars idempotently (shared by ingest and gap repair)."""
    _upsert_bars_for_timeframe(db, symbol_id, timeframe, rates)


def get_symbol(db: Session, symbol: str) -> Symbol | None:
    return _find_symbol(db, symbol)


def get_sync_state(db: Session, symbol_id: int, timeframe: str) -> DataSyncState:
    return _get_state(db, symbol_id, timeframe)


def _upsert_batch(
    db: Session,
    symbol_id: int,
    timeframe: str,
    rates: Sequence[Rate],
) -> None:
    values = [
        {
            "symbol_id": symbol_id,
            "timeframe": timeframe,
            "utc_time": rate.time,
            "open": rate.open,
            "high": rate.high,
            "low": rate.low,
            "close": rate.close,
            "volume": float(rate.tick_volume),
        }
        for rate in rates
    ]
    dialect = db.get_bind().dialect.name
    if dialect == "postgresql":
        from sqlalchemy.dialects.postgresql import insert

        stmt = insert(Bar).values(values)
        stmt = stmt.on_conflict_do_update(
            index_elements=["symbol_id", "timeframe", "utc_time"],
            set_={
                column: stmt.excluded[column]
                for column in ("timeframe", "utc_time", "open", "high", "low", "close", "volume")
            },
        )
        db.execute(stmt)
    elif dialect == "sqlite":
        from sqlalchemy.dialects.sqlite import insert as sqlite_insert

        stmt = sqlite_insert(Bar).values(values)
        stmt = stmt.on_conflict_do_update(
            index_elements=["symbol_id", "timeframe", "utc_time"],
            set_={
                column: stmt.excluded[column]
                for column in ("timeframe", "utc_time", "open", "high", "low", "close", "volume")
            },
        )
        db.execute(stmt)
    else:
        db.execute(
            delete(Bar).where(
                Bar.symbol_id == symbol_id,
                Bar.timeframe == timeframe,
                Bar.utc_time.in_([rate.time for rate in rates]),
            )
        )
        db.add_all(
            [
                Bar(
                    symbol_id=symbol_id,
                    timeframe=timeframe,
                    utc_time=rate.time,
                    open=rate.open,
                    high=rate.high,
                    low=rate.low,
                    close=rate.close,
                    volume=float(rate.tick_volume),
                )
                for rate in rates
            ]
        )


def _upsert_bars_for_timeframe(
    db: Session,
    symbol_id: int,
    timeframe: str,
    rates: Sequence[Rate],
) -> None:
    if not rates:
        return
    # PostgreSQL caps a statement at 65535 parameters; a row has 8 columns, so
    # keep batches well below that (and avoid huge transactions for long ranges).
    batch_size = 1000
    for offset in range(0, len(rates), batch_size):
        _upsert_batch(
            db,
            symbol_id,
            timeframe,
            rates[offset : offset + batch_size],
        )


def _fail(
    db: Session,
    symbol_id: int,
    timeframe: str,
    error: str,
) -> IngestResult:
    state = _get_state(db, symbol_id, timeframe)
    state.status = "error"
    state.error = error
    state.bars_fetched = 0
    try:
        db.commit()
    except Exception as exc:  # pragma: no cover - defensive
        db.rollback()
        return IngestResult("error", 0, None, f"{error}; state update failed: {exc}")
    return IngestResult("error", 0, None, error)


def ingest_bars(
    db: Session,
    api: RateSource,
    symbol: str,
    timeframe: str,
    start_utc: datetime,
    end_utc: datetime,
    offset_seconds: int,
) -> IngestResult:
    symbol_row = _find_symbol(db, symbol)
    if symbol_row is None:
        return IngestResult("error", 0, None, f"symbol not found: {symbol!r}")

    try:
        rates = fetch_rates(
            api,
            symbol,
            timeframe,
            start_utc,
            end_utc,
            offset_seconds,
        )
    except Exception as exc:
        return _fail(db, symbol_row.id, timeframe, str(exc))

    try:
        _upsert_bars_for_timeframe(db, symbol_row.id, timeframe, rates)
        db.commit()
    except Exception as exc:
        db.rollback()
        return _fail(db, symbol_row.id, timeframe, f"upsert failed: {exc}")

    try:
        state = _get_state(db, symbol_row.id, timeframe)
        observed = [rate.time for rate in rates]
        previous = _as_utc(state.last_utc)
        candidates = [value for value in [previous, *observed] if value is not None]
        state.last_utc = max(candidates)
        state.last_success_at = datetime.now(UTC)
        state.bars_fetched = len(rates)
        state.status = "ok"
        state.error = None
        db.commit()
    except Exception as exc:
        db.rollback()
        return IngestResult("error", 0, None, f"state update failed: {exc}")

    return IngestResult("ok", len(rates), max(rate.time for rate in rates), None)
