from __future__ import annotations

from datetime import UTC, datetime

import pytest
from app.execution.orders import Signal
from app.execution.paper import check_paper_exits, close_paper_trade, execute_paper
from app.models import Base, PaperOrder, PaperTrade, Strategy, Symbol, SymbolSettings
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
Base.metadata.create_all(engine)


@pytest.fixture()
def db():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()


def _setup(symbol: str = "EURUSD", **overrides: object) -> tuple[int, SymbolSettings]:
    db = TestingSessionLocal()
    try:
        strategy = Strategy(
            name=f"strategy-{symbol}",
            type="builtin",
            symbol=symbol,
            timeframe="M1",
            parameters={},
        )
        db.add(strategy)
        db.commit()
        strategy_id = strategy.id
        symbol_row = Symbol(mt5_symbol=symbol, display_name=symbol, is_whitelist=True)
        db.add(symbol_row)
        db.commit()
        values: dict[str, object] = dict(
            is_enabled=True,
            fixed_volume=0.5,
            risk_percent=None,
            order_type="market",
            timeout_seconds=None,
            break_even_trigger=None,
            break_even_amount=None,
            session_start="09:00",
            session_end="17:00",
            session_overnight=False,
            weekdays=[0],
            max_hold_seconds=None,
            allow_short=True,
            contract_size=100.0,
            volume_min=0.01,
            volume_max=10.0,
            volume_step=0.01,
        )
        values.update(overrides)
        settings = SymbolSettings(symbol_id=symbol_row.id, **values)  # type: ignore[arg-type]
        db.add(settings)
        db.commit()
        db.refresh(settings)
        return strategy_id, settings
    finally:
        db.close()


def _signal(
    strategy_id: int,
    *,
    side: str = "buy",
    price: float = 1.10,
    stop_loss: float = 1.09,
    take_profit: float = 1.12,
    when: datetime | None = None,
    max_hold_seconds: int | None = 3600,
) -> Signal:
    return Signal(
        strategy_id=strategy_id,
        symbol="EURUSD",
        side=side,  # type: ignore[arg-type]
        bar_time=when or datetime(2026, 12, 14, 10, 0, tzinfo=UTC),
        price=price,
        stop_loss=stop_loss,
        take_profit=take_profit,
        max_hold_seconds=max_hold_seconds,
    )


def _count(db, model) -> int:
    return int(db.scalar(select(func.count()).select_from(model)) or 0)


def test_paper_signal_fills_one_order_and_open_trade(db) -> None:
    strategy_id, settings = _setup()
    signal = _signal(strategy_id)
    now = signal.bar_time

    result = execute_paper(db, signal=signal, settings=settings, equity=10_000.0, now=now)
    assert result.accepted is True
    assert result.status == "filled"
    assert result.volume == pytest.approx(0.5)
    assert result.entry_price == pytest.approx(1.10)

    order = db.get(PaperOrder, result.order_id)
    assert order is not None
    assert order.status == "filled"
    assert order.filled_at == now.replace(tzinfo=None)

    trade = db.get(PaperTrade, result.trade_id)
    assert trade is not None
    assert trade.status == "open"
    assert trade.volume == pytest.approx(0.5)
    assert trade.entry_price == pytest.approx(1.10)
    assert trade.stop_loss == pytest.approx(1.09)
    assert trade.take_profit == pytest.approx(1.12)
    assert trade.max_hold_seconds == 3600
    assert trade.contract_size == 100.0
    assert trade.costs == pytest.approx(0.0)
    assert _count(db, PaperOrder) == 1
    assert _count(db, PaperTrade) == 1


def test_out_of_session_rejected_without_order_sent(db) -> None:
    strategy_id, settings = _setup()
    # Saturday is outside weekdays=[0] (Monday) and 12:00 is inside hours.
    saturday = datetime(2026, 12, 12, 12, 0, tzinfo=UTC)
    signal = _signal(strategy_id, when=saturday)

    result = execute_paper(db, signal=signal, settings=settings, equity=10_000.0, now=saturday)
    assert result.accepted is False
    assert result.code == "outside_session"
    assert result.order_id is not None

    order = db.get(PaperOrder, result.order_id)
    assert order is not None
    assert order.status == "rejected"
    assert order.reject_code == "outside_session"
    assert db.scalar(select(PaperTrade).where(PaperTrade.status == "open")) is None


def test_short_disabled_rejected(db) -> None:
    strategy_id, settings = _setup(allow_short=False)
    signal = _signal(strategy_id, side="sell")

    result = execute_paper(
        db, signal=signal, settings=settings, equity=10_000.0, now=signal.bar_time
    )
    assert result.accepted is False
    assert result.code == "short_disabled"


def test_close_at_take_profit_records_pnl_and_bars(db) -> None:
    strategy_id, settings = _setup()
    signal = _signal(strategy_id)
    filled = execute_paper(
        db, signal=signal, settings=settings, equity=10_000.0, now=signal.bar_time
    )
    assert filled.accepted

    exit_now = datetime(2026, 12, 14, 11, 0, tzinfo=UTC)
    trade = close_paper_trade(db, filled.trade_id, 1.12, exit_now)
    assert trade is not None
    assert trade.status == "closed"
    assert trade.exit_price == pytest.approx(1.12)
    assert trade.gross_pnl == pytest.approx(1.0)  # 0.02 * 0.5 * 100
    assert trade.net_pnl == pytest.approx(1.0)
    assert trade.bars_held == 60

    order = db.get(PaperOrder, filled.order_id)
    assert order is not None and order.status == "closed"


def test_check_exits_closes_on_stop(db) -> None:
    strategy_id, settings = _setup()
    signal = _signal(strategy_id)
    filled = execute_paper(
        db, signal=signal, settings=settings, equity=10_000.0, now=signal.bar_time
    )
    assert filled.accepted

    closed = check_paper_exits(
        db, symbol="EURUSD", price=1.085, now=datetime(2026, 12, 14, 10, 5, tzinfo=UTC)
    )
    assert len(closed) == 1
    trade = db.get(PaperTrade, filled.trade_id)
    assert trade is not None and trade.status == "closed"
    assert trade.exit_price == pytest.approx(1.085)
    assert trade.gross_pnl == pytest.approx(-0.75)  # -0.015 * 0.5 * 100


def test_max_open_positions_rejects_second_attempt(db) -> None:
    strategy_id, settings = _setup()
    first = _signal(strategy_id)
    filled = execute_paper(db, signal=first, settings=settings, equity=10_000.0, now=first.bar_time)
    assert filled.accepted

    second = _signal(strategy_id, price=1.105)
    rejected = execute_paper(
        db,
        signal=second,
        settings=settings,
        equity=10_000.0,
        now=second.bar_time,
        max_open_positions=1,
    )
    assert rejected.accepted is False
    assert rejected.code == "max_open_positions"
    assert _count(db, PaperTrade) == 1
    assert _count(db, PaperOrder) == 2