from __future__ import annotations

from datetime import UTC, datetime, timedelta

import app.services.ingest as ingest
from app.adapters.fake_mt5 import FakeMT5
from app.adapters.mt5_client import Rate
from app.models import Bar, Base, DataSyncState, Symbol
from app.services.ingest import ingest_bars
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool


def _utc(hour: int, minute: int) -> datetime:
    return datetime(2026, 1, 1, hour, minute, tzinfo=UTC)


def _naive(value: datetime | None) -> datetime | None:
    return value.replace(tzinfo=None) if value is not None and value.tzinfo else value


def _rate(hour: int, minute: int, close: float) -> Rate:
    return Rate(
        time=datetime(2026, 1, 1, hour, minute),
        open=close - 0.01,
        high=close + 0.02,
        low=close - 0.02,
        close=close,
        tick_volume=10,
    )


class ListClient:
    def __init__(self, rates: list[Rate]) -> None:
        self.rates = rates

    def copy_rates_range(
        self,
        symbol: str,
        timeframe: str,
        start: datetime,
        end: datetime,
    ) -> list[Rate]:
        return [rate for rate in self.rates if start <= rate.time <= end]


class FailingClient:
    def copy_rates_range(
        self,
        symbol: str,
        timeframe: str,
        start: datetime,
        end: datetime,
    ) -> list[Rate]:
        raise RuntimeError("boom")


def _state(db: Session) -> DataSyncState:
    state = db.scalar(select(DataSyncState).where(DataSyncState.timeframe == "M1"))
    if state is None:
        raise AssertionError("missing data sync state")
    return state


def _engine():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    return engine, sessionmaker(bind=engine, autoflush=False, autocommit=False)


def test_ingest_upsert_advances_watermark_only_after_success() -> None:
    engine, SessionLocal = _engine()

    with SessionLocal() as db:
        db.add(Symbol(mt5_symbol="EURUSD", is_tradeable=True, is_whitelist=True))
        db.commit()

        start = _utc(0, 0)
        end = _utc(0, 3)
        fake = FakeMT5()
        first = ingest_bars(db, fake, "EURUSD", "M1", start, end, 0)
        assert first.status == "ok"
        assert first.bars == 3
        assert db.scalar(select(func.count()).select_from(Bar)) == 3
        assert _naive(_state(db).last_utc) == datetime(2026, 1, 1, 0, 2)
        watermark = _naive(_state(db).last_utc)

        again = ingest_bars(db, fake, "EURUSD", "M1", start, end, 0)
        assert again.status == "ok"
        assert again.bars == 3
        assert db.scalar(select(func.count()).select_from(Bar)) == 3
        assert _naive(_state(db).last_utc) == watermark

        extended = ListClient(
            [_rate(0, 0, 1.1000), _rate(0, 1, 1.1010), _rate(0, 2, 1.1020), _rate(0, 3, 1.1030)]
        )
        third = ingest_bars(db, extended, "EURUSD", "M1", start, _utc(0, 4), 0)
        assert third.status == "ok"
        assert third.bars == 4
        assert db.scalar(select(func.count()).select_from(Bar)) == 4


def _many_rates(count: int) -> list[Rate]:
    start = datetime(2026, 3, 1, 0, 0)
    return [
        Rate(
            time=start + timedelta(minutes=minute),
            open=1.0,
            high=1.01,
            low=0.99,
            close=1.0 + minute * 0.000001,
            tick_volume=1,
        )
        for minute in range(count)
    ]


def test_ingest_chunks_large_upsert(monkeypatch) -> None:
    engine, SessionLocal = _engine()

    batches: list[int] = []
    original = ingest._upsert_batch

    def spy(db, symbol_id, timeframe, rates):
        batches.append(len(rates))
        return original(db, symbol_id, timeframe, rates)

    monkeypatch.setattr(ingest, "_upsert_batch", spy)

    with SessionLocal() as db:
        db.add(Symbol(mt5_symbol="EURUSD", is_tradeable=True, is_whitelist=True))
        db.commit()
        rates = _many_rates(2500)
        start = rates[0].time
        end = rates[-1].time + timedelta(minutes=1)
        result = ingest_bars(db, ListClient(rates), "EURUSD", "M1", start, end, 0)
        assert result.status == "ok", result.error
        assert result.bars == 2500
        assert batches == [1000, 1000, 500]
        assert db.scalar(select(func.count()).select_from(Bar)) == 2500


def test_ingest_failure_does_not_advance_watermark() -> None:
    engine, SessionLocal = _engine()

    with SessionLocal() as db:
        db.add(Symbol(mt5_symbol="EURUSD", is_tradeable=True, is_whitelist=True))
        db.commit()

        start = _utc(0, 0)
        good = ListClient([_rate(0, 0, 1.1000), _rate(0, 1, 1.1010), _rate(0, 2, 1.1020)])
        before = ingest_bars(db, good, "EURUSD", "M1", start, _utc(0, 3), 0)
        assert before.status == "ok"
        watermark = _naive(_state(db).last_utc)
        before_count = db.scalar(select(func.count()).select_from(Bar))

        failed = ingest_bars(db, FailingClient(), "EURUSD", "M1", _utc(0, 3), _utc(0, 4), 0)
        assert failed.status == "error"
        assert "boom" in (failed.error or "")
        db.expire_all()
        assert _naive(_state(db).last_utc) == watermark
        assert _state(db).status == "error"
        assert db.scalar(select(func.count()).select_from(Bar)) == before_count