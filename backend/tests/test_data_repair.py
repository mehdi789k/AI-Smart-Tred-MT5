from __future__ import annotations

from datetime import UTC, datetime, timedelta

from app.adapters.mt5_client import Rate, Tick
from app.models import Bar, Base, DataSyncState, Symbol
from app.services.data_repair import (
    ensure_market_data,
    rates_from_ticks,
    repair_gaps,
    window_start_for,
)
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool


def _engine():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    return engine, sessionmaker(bind=engine, autoflush=False, autocommit=False)


def _utc(*args: int) -> datetime:
    return datetime(*args, tzinfo=UTC)


def _naive(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value
    return value.astimezone(UTC).replace(tzinfo=None)


class FakeRepairClient:
    def __init__(self, rates: list[Rate], ticks: list[Tick]) -> None:
        self._rates = rates
        self._ticks = ticks

    def copy_rates_range(
        self,
        symbol: str,
        timeframe: str,
        start: datetime,
        end: datetime,
    ) -> list[Rate]:
        start, end = _naive(start), _naive(end)
        return [rate for rate in self._rates if start <= _naive(rate.time) <= end]

    def copy_ticks_range(
        self, symbol: str, start: datetime, end: datetime
    ) -> list[Tick]:
        start, end = _naive(start), _naive(end)
        return [tick for tick in self._ticks if start <= tick.time <= end]


def _rate(when: datetime) -> Rate:
    return Rate(time=when, open=1.0, high=1.1, low=0.9, close=1.0, tick_volume=1)


def _seed(
    SessionLocal,
    *,
    last_utc: datetime,
    bars: list[datetime],
    timeframe: str = "M5",
) -> None:
    with SessionLocal() as db:
        db.add(Symbol(mt5_symbol="EURUSD", is_tradeable=True, is_whitelist=True))
        db.commit()
        symbol_id = db.scalar(select(Symbol.id).where(Symbol.mt5_symbol == "EURUSD"))
        db.add(
            DataSyncState(
                symbol_id=symbol_id,
                timeframe=timeframe,
                last_utc=last_utc.replace(tzinfo=None),
                last_success_at=last_utc.replace(tzinfo=None),
                status="ok",
                bars_fetched=len(bars),
            )
        )
        for bar_time in bars:
            db.add(
                Bar(
                    symbol_id=symbol_id,
                    timeframe=timeframe,
                    utc_time=bar_time.replace(tzinfo=None),
                    open=1.0,
                    high=1.1,
                    low=0.9,
                    close=1.0,
                    volume=1.0,
                )
            )
        db.commit()


def _state(db):
    return db.scalar(select(DataSyncState))


def test_rates_from_ticks_aggregates_and_converts() -> None:
    ticks = [
        Tick(time=datetime(2026, 1, 1, 0, 0, 1), bid=10.0, ask=11.0, last=10.5, volume=1),
        Tick(time=datetime(2026, 1, 1, 0, 0, 4), bid=12.0, ask=13.0, last=12.5, volume=2),
        Tick(time=datetime(2026, 1, 1, 0, 5, 1), bid=20.0, ask=21.0, last=20.5, volume=3),
    ]
    rates = rates_from_ticks(ticks, "M5", 0)
    assert len(rates) == 2
    assert rates[0].time == _utc(2026, 1, 1, 0, 0)
    assert (rates[0].open, rates[0].high, rates[0].low, rates[0].close) == (
        10.5,
        12.5,
        10.5,
        12.5,
    )
    assert rates[0].tick_volume == 3
    assert rates[1].time == _utc(2026, 1, 1, 0, 5)
    assert rates[1].close == 20.5
    assert rates[1].tick_volume == 3


def test_rates_from_ticks_uses_broker_grid_anchor() -> None:
    ticks = [
        Tick(time=datetime(2026, 12, 18, 18, 30), bid=1.0, ask=2.0, last=1.5, volume=1),
        Tick(time=datetime(2026, 12, 18, 19, 20), bid=1.0, ask=2.0, last=1.6, volume=1),
    ]
    rates = rates_from_ticks(
        ticks,
        "H1",
        12_600,
        anchor=datetime(2026, 12, 18, 10, 0, tzinfo=UTC),
    )
    assert len(rates) == 1
    assert rates[0].time == datetime(2026, 12, 18, 15, 0, tzinfo=UTC)
    assert rates[0].close == 1.6


def test_repair_fills_gap_from_ticks_and_advances_watermark() -> None:
    engine, SessionLocal = _engine()
    bars = [_utc(2026, 1, 1, 0, 0), _utc(2026, 1, 1, 0, 5), _utc(2026, 1, 1, 0, 10)]
    _seed(SessionLocal, last_utc=bars[-1], bars=bars)

    terminal = [_rate(time) for time in bars] + [
        _rate(_utc(2026, 1, 1, 0, 30)),
        _rate(_utc(2026, 1, 1, 0, 35)),
    ]
    ticks = [
        Tick(time=datetime(2026, 1, 1, 0, 15, 1), bid=1.2, ask=1.3, last=1.25, volume=3),
        Tick(time=datetime(2026, 1, 1, 0, 20, 1), bid=1.4, ask=1.5, last=1.45, volume=4),
        Tick(time=datetime(2026, 1, 1, 0, 25, 1), bid=1.6, ask=1.7, last=1.65, volume=5),
    ]
    client = FakeRepairClient(terminal, ticks)

    with SessionLocal() as db:
        result = repair_gaps(
            db,
            client,
            "EURUSD",
            "M5",
            0,
            _utc(2026, 1, 1, 0, 0),
            _utc(2026, 1, 1, 0, 39),
        )
        assert result.status == "ok", result.error
        assert result.bars_filled == 3
        assert result.missing_bars == 0

        state = _state(db)
        assert state.status == "ok"
        assert state.error is None
        assert _naive(state.last_utc) == _naive(_utc(2026, 1, 1, 0, 35))

        closes = {
            _naive(bar.utc_time): bar.close
            for bar in db.scalars(select(Bar).where(Bar.timeframe == "M5"))
        }
        assert closes[_naive(_utc(2026, 1, 1, 0, 15))] == 1.25
        assert closes[_naive(_utc(2026, 1, 1, 0, 25))] == 1.65
        assert closes[_naive(_utc(2026, 1, 1, 0, 35))] == 1.0  # terminal-only bar upserted


def test_repair_fails_closed_when_ticks_do_not_cover_gap() -> None:
    engine, SessionLocal = _engine()
    bars = [_utc(2026, 1, 1, 0, 0), _utc(2026, 1, 1, 0, 5), _utc(2026, 1, 1, 0, 10)]
    _seed(SessionLocal, last_utc=bars[-1], bars=bars)

    terminal = [_rate(time) for time in bars] + [_rate(_utc(2026, 1, 1, 0, 30))]
    ticks = [
        Tick(time=datetime(2026, 1, 1, 0, 15, 1), bid=1.2, ask=1.3, last=1.25, volume=3),
    ]
    client = FakeRepairClient(terminal, ticks)

    with SessionLocal() as db:
        result = repair_gaps(
            db,
            client,
            "EURUSD",
            "M5",
            0,
            _utc(2026, 1, 1, 0, 0),
            _utc(2026, 1, 1, 0, 39),
        )
        assert result.status == "error"
        assert "gap not fillable" in (result.error or "")
        state = _state(db)
        assert state.status == "error"
        assert state.last_utc.replace(tzinfo=None) == _utc(2026, 1, 1, 0, 10).replace(tzinfo=None)


def test_window_start_for_prefers_recent_watermark_over_lookback_limit() -> None:
    now = _utc(2026, 1, 10, 12, 0)
    last = now - timedelta(days=1)
    start, error = window_start_for(
        last, timedelta(hours=1), now, max_lookback_days=7
    )
    assert error is None
    assert start == last - timedelta(hours=1)


def test_ensure_market_data_skips_fresh_rows() -> None:
    engine, SessionLocal = _engine()
    now = _utc(2026, 1, 2, 12, 0)
    last = now - timedelta(minutes=1)
    _seed(SessionLocal, last_utc=last, bars=[last])
    client = FakeRepairClient([], [])

    with SessionLocal() as db:
        results = ensure_market_data(
            db, client, now=now, offset_seconds=0, lookback_days=7
        )
    assert results == []


def test_ensure_market_data_refuses_old_watermark() -> None:
    engine, SessionLocal = _engine()
    now = _utc(2026, 1, 2, 12, 0)
    old = now - timedelta(days=30)
    _seed(SessionLocal, last_utc=old, bars=[old])
    client = FakeRepairClient([], [])

    with SessionLocal() as db:
        results = ensure_market_data(
            db, client, now=now, offset_seconds=0, lookback_days=7
        )
    assert len(results) == 1
    assert results[0].status == "error"
    assert "lookback" in (results[0].error or "")