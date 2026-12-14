from __future__ import annotations

from datetime import UTC, datetime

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


def test_ingest_upsert_advances_watermark_only_after_success() -> None:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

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
        assert _naive(_state(db).last_utc) == datetime(2026, 1, 1, 0, 3)

        before = _naive(_state(db).last_utc)
        failed = ingest_bars(db, FailingClient(), "EURUSD", "M1", start, _utc(0, 4), 0)
        assert failed.status == "error"
        assert "boom" in (failed.error or "")
        db.expire_all()
        assert _naive(_state(db).last_utc) == before
        assert _state(db).status == "error"
        assert db.scalar(select(func.count()).select_from(Bar)) == 4