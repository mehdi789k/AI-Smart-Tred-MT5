from __future__ import annotations

from datetime import UTC, datetime, timedelta

from app.models import (
    Bar,
    Base,
    Decision,
    PaperOrder,
    PaperTrade,
    Strategy,
    Symbol,
    SymbolSettings,
    WorkerRun,
)
from app.services.worker_lock import acquire_lock, release_lock
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from workers import runtime


def _engine():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    return engine, sessionmaker(bind=engine, autoflush=False, autocommit=False)


def _setup(*, rising: bool = True) -> tuple[object, sessionmaker, datetime]:
    engine, SessionLocal = _engine()
    now = datetime(2026, 12, 14, 10, 0, tzinfo=UTC)
    start = datetime(2026, 12, 14, 9, 0, tzinfo=UTC)
    with SessionLocal() as db:
        symbol = Symbol(mt5_symbol="EURUSD", display_name="EURUSD", is_whitelist=True)
        db.add(symbol)
        db.commit()
        strategy = Strategy(
            name="runtime-sma",
            type="sma",
            symbol="EURUSD",
            timeframe="M1",
            parameters={"fast": 5, "slow": 10, "allow_short": False},
            enabled=True,
        )
        db.add(strategy)
        db.commit()
        settings = SymbolSettings(
            symbol_id=symbol.id,
            is_enabled=True,
            fixed_volume=None,
            risk_percent=0.25,
            order_type="market",
            session_start="00:00",
            session_end="23:59",
            session_overnight=False,
            weekdays=list(range(7)),
            max_hold_seconds=3600,
            allow_short=False,
            contract_size=100_000.0,
            volume_min=0.01,
            volume_max=10.0,
            volume_step=0.01,
        )
        db.add(settings)
        db.commit()
        for index in range(60):
            if rising:
                close = 1.10 + index * 0.0001
            else:
                close = 1.10
            db.add(
                Bar(
                    symbol_id=symbol.id,
                    timeframe="M1",
                    utc_time=start + timedelta(minutes=index),
                    open=close - 0.0001,
                    high=close + 0.0002,
                    low=close - 0.0002,
                    close=close,
                    volume=10,
                )
            )
        db.commit()
        return engine, SessionLocal, now


def _counts(db) -> dict[str, int]:
    return {
        "decisions": int(db.scalar(select(func.count()).select_from(Decision)) or 0),
        "orders": int(db.scalar(select(func.count()).select_from(PaperOrder)) or 0),
        "trades": int(db.scalar(select(func.count()).select_from(PaperTrade)) or 0),
    }


def test_runtime_paper_cycle_fills_one_order_and_trade() -> None:
    _, SessionLocal, now = _setup(rising=True)
    with SessionLocal() as db:
        report = runtime.run_cycle(db, equity=10_000.0, now=now)
        assert report.filled == 1, report.details
        assert _counts(db) == {"decisions": 1, "orders": 1, "trades": 1}
        trade = db.scalar(select(PaperTrade).where(PaperTrade.status == "open"))
        assert trade is not None
        assert trade.symbol == "EURUSD"
        assert trade.side == "buy"
        assert trade.entry_price is not None


def test_runtime_paper_is_idempotent_for_same_bar() -> None:
    _, SessionLocal, now = _setup(rising=True)
    with SessionLocal() as db:
        first = runtime.run_cycle(db, equity=10_000.0, now=now)
        assert first.filled == 1
        before = _counts(db)
        second = runtime.run_cycle(db, equity=10_000.0, now=now)
        assert second.filled == 0
        assert _counts(db) == before
        assert any(d.get("reason") == "position_open" for d in second.details)


def test_runtime_paper_no_signal_creates_no_order() -> None:
    _, SessionLocal, now = _setup(rising=False)
    with SessionLocal() as db:
        # Replace the SMA strategy with an RSI strategy on flat closes.
        strategy = db.scalar(select(Strategy).where(Strategy.name == "runtime-sma"))
        assert strategy is not None
        strategy.type = "rsi"
        strategy.parameters = {"period": 14, "entry": 30.0, "exit": 70.0, "allow_short": False}
        db.commit()
        report = runtime.run_cycle(db, equity=10_000.0, now=now)
        assert report.filled == 0
        assert _counts(db) == {"decisions": 0, "orders": 0, "trades": 0}
        assert any(d.get("reason") == "no_signal" for d in report.details)


def test_runtime_paper_duplicate_lock_skips_cycle() -> None:
    _, SessionLocal, now = _setup(rising=True)
    holder = SessionLocal()
    try:
        assert acquire_lock(holder, lock_key="runtime-test", owner="other", ttl_seconds=900)
        report = runtime.run_once(
            equity=10_000.0,
            lock_key="runtime-test",
            now=now,
            session_factory=SessionLocal,
        )
        assert report.status == "skipped_lock"
        assert _counts(holder) == {"decisions": 0, "orders": 0, "trades": 0}
    finally:
        release_lock(holder, lock_key="runtime-test", owner="other")
        holder.close()


def test_runtime_once_records_worker_run() -> None:
    _, SessionLocal, now = _setup(rising=True)
    report = runtime.run_once(
        equity=10_000.0,
        now=now,
        session_factory=SessionLocal,
    )
    assert report.filled == 1
    with SessionLocal() as db:
        run = db.scalar(
            select(WorkerRun).order_by(WorkerRun.started_at.desc()).limit(1)
        )
        assert run is not None
        assert run.status == report.status
        assert run.finished_at is not None
        assert run.strategies == 1
        assert run.filled == 1
        assert run.errors == 0
        assert run.exit_code == 0
        assert run.interval_seconds == 60


def test_runtime_paper_failure_leaves_no_partial_order(
    monkeypatch,
) -> None:
    _, SessionLocal, now = _setup(rising=True)
    with SessionLocal() as db:
        def boom(*args, **kwargs):
            raise RuntimeError("boom")

        monkeypatch.setattr(runtime, "execute_paper", boom)
        report = runtime.run_cycle(db, equity=10_000.0, now=now)
        assert report.errors == 1
        assert _counts(db) == {"decisions": 0, "orders": 0, "trades": 0}