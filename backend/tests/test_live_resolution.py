from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from app.adapters.mt5_client import DealInfo, OrderInfo, PositionInfo
from app.models import Base, LiveOrder, LiveTrade, OrderReconciliation
from app.services.live_resolution import (
    resolve_live_order,
    resolve_live_state,
    resolve_live_trade,
)
from app.testing.fakes_live import FakeLiveBroker
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
Base.metadata.create_all(engine)

SYMBOL = "XAUUSD_l"
MAGIC = 20261218


@pytest.fixture()
def db():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    session = TestingSession()
    try:
        yield session
    finally:
        session.close()


def _order(db, **overrides: object) -> LiveOrder:
    values: dict[str, object] = {
        "strategy_id": 1,
        "symbol": SYMBOL,
        "side": "buy",
        "order_type": "market",
        "volume_requested": 0.01,
        "volume_filled": None,
        "status": "unknown",
        "request_price": 2000.0,
        "limit_price": None,
        "stop_loss": 1990.0,
        "take_profit": 2020.0,
        "magic": MAGIC,
        "comment": "live-test",
        "broker_ticket": None,
        "deal_id": None,
        "approval_id": None,
        "connection_id": "conn-1",
        "policy_hash": "policy",
        "request_id": "req-resolve",
        "created_at": datetime.now(UTC) - timedelta(minutes=10),
    }
    values.update(overrides)
    order = LiveOrder(**values)  # type: ignore[arg-type]
    db.add(order)
    db.commit()
    db.refresh(order)
    return order


def _trade(db, order: LiveOrder, **overrides: object) -> LiveTrade:
    values: dict[str, object] = {
        "order_id": order.id,
        "strategy_id": 1,
        "symbol": SYMBOL,
        "side": "buy",
        "volume": 0.01,
        "entry_time": datetime.now(UTC) - timedelta(hours=1),
        "entry_price": 2000.0,
        "stop_loss": 1990.0,
        "take_profit": 2020.0,
        "max_hold_seconds": None,
        "contract_size": 100.0,
        "magic": MAGIC,
        "position_ticket": None,
        "broker_ticket": "5001",
        "deal_id": "6001",
        "exit_time": None,
        "exit_price": None,
        "bars_held": 0,
        "gross_pnl": 0.0,
        "costs": 0.0,
        "net_pnl": 0.0,
        "status": "open",
        "created_at": datetime.now(UTC) - timedelta(hours=1),
    }
    values.update(overrides)
    trade = LiveTrade(**values)  # type: ignore[arg-type]
    db.add(trade)
    db.commit()
    db.refresh(trade)
    return trade


def _position(ticket: int, *, volume: float = 0.01, price: float = 2000.0) -> PositionInfo:
    return PositionInfo(
        ticket=ticket,
        symbol=SYMBOL,
        type=0,
        volume=volume,
        open_price=price,
        current_price=price + 1.0,
        profit=1.0,
        magic=MAGIC,
        comment="live-test",
    )


def _deal(
    ticket: int,
    *,
    position_ticket: int,
    order_ticket: int,
    type_: int,
    volume: float = 0.01,
    price: float = 2000.0,
    profit: float = 0.0,
    commission: float = 0.0,
    swap: float = 0.0,
    time: datetime | None = None,
) -> DealInfo:
    return DealInfo(
        ticket=ticket,
        order_ticket=order_ticket,
        position_ticket=position_ticket,
        symbol=SYMBOL,
        type=type_,
        volume=volume,
        price=price,
        profit=profit,
        commission=commission,
        swap=swap,
        time=time or datetime.now(UTC) - timedelta(minutes=5),
    )


def _reconciliation(db, order_id: int) -> OrderReconciliation | None:
    return db.scalar(
        select(OrderReconciliation)
        .where(OrderReconciliation.live_order_id == order_id)
        .order_by(OrderReconciliation.id.desc())
        .limit(1)
    )


def test_unknown_order_binds_position_and_entry_deal(db) -> None:
    now = datetime.now(UTC)
    order = _order(
        db,
        status="unknown",
        created_at=now - timedelta(minutes=10),
        request_id="req-resolve-fill",
    )
    fake = FakeLiveBroker(
        positions=[_position(7001)],
        deals=[
            _deal(
                6001,
                position_ticket=7001,
                order_ticket=5001,
                type_=0,
                time=now - timedelta(minutes=9),
            )
        ],
    )

    result = resolve_live_order(
        db,
        order_id=order.id,
        broker=fake,
        actor="desk",
        reason="timeout",
    )

    assert result.action == "filled"
    assert fake.sends == []
    order = db.get(LiveOrder, order.id)
    assert order is not None
    assert order.status == "filled"
    assert order.volume_filled == 0.01
    assert order.broker_ticket == "5001"
    assert order.deal_id == "6001"

    trade = db.scalar(select(LiveTrade).where(LiveTrade.order_id == order.id))
    assert trade is not None
    assert trade.status == "open"
    assert trade.position_ticket == "7001"
    assert trade.broker_ticket == "5001"
    assert trade.deal_id == "6001"
    assert trade.entry_price == 2000.0

    reconciliation = _reconciliation(db, order.id)
    assert reconciliation is not None
    assert reconciliation.state == "filled"
    assert reconciliation.broker_ticket == "5001"


def test_partial_fill_binds_actual_volume(db) -> None:
    now = datetime.now(UTC)
    order = _order(
        db,
        status="unknown",
        volume_requested=0.02,
        created_at=now - timedelta(minutes=10),
        request_id="req-resolve-partial",
    )
    fake = FakeLiveBroker(
        positions=[_position(7001, volume=0.01)],
        deals=[
            _deal(
                6001,
                position_ticket=7001,
                order_ticket=5001,
                type_=0,
                volume=0.01,
                time=now - timedelta(minutes=9),
            )
        ],
    )

    result = resolve_live_order(
        db,
        order_id=order.id,
        broker=fake,
        actor="desk",
        reason="partial fill",
    )

    assert result.action == "filled"
    order = db.get(LiveOrder, order.id)
    assert order is not None
    assert order.volume_filled == 0.01
    trade = db.scalar(select(LiveTrade).where(LiveTrade.order_id == order.id))
    assert trade is not None
    assert trade.volume == 0.01
    assert trade.position_ticket == "7001"
    assert fake.sends == []


def test_open_order_without_broker_fill_stays_unknown(db) -> None:
    order = _order(db, status="unknown", request_id="req-resolve-none")
    fake = FakeLiveBroker()

    result = resolve_live_order(
        db,
        order_id=order.id,
        broker=fake,
        actor="desk",
        reason="timeout",
    )

    assert result.action == "unknown"
    assert fake.sends == []
    assert db.scalar(select(LiveTrade).where(LiveTrade.order_id == order.id)) is None
    order = db.get(LiveOrder, order.id)
    assert order is not None and order.status == "unknown"
    reconciliation = _reconciliation(db, order.id)
    assert reconciliation is not None and reconciliation.state == "unknown"


def test_pending_broker_order_blocks_retry(db) -> None:
    order = _order(db, status="sent", request_id="req-resolve-pending")
    fake = FakeLiveBroker(
        orders=[
            OrderInfo(
                ticket=9001,
                symbol=SYMBOL,
                type=0,
                volume=0.01,
                price=2000.0,
                comment="live-test",
            )
        ]
    )

    result = resolve_live_order(
        db,
        order_id=order.id,
        broker=fake,
        actor="desk",
        reason="pending order",
    )

    assert result.action == "pending_unknown"
    assert fake.sends == []
    order = db.get(LiveOrder, order.id)
    assert order is not None and order.status == "unknown"
    reconciliation = _reconciliation(db, order.id)
    assert reconciliation is not None
    assert reconciliation.state == "unknown"
    assert reconciliation.broker_ticket == "9001"


def test_broker_close_updates_trade_and_order(db) -> None:
    now = datetime.now(UTC)
    order = _order(
        db,
        status="filled",
        volume_filled=0.01,
        broker_ticket="5001",
        deal_id="6001",
        filled_at=now - timedelta(hours=2),
        created_at=now - timedelta(hours=2),
        request_id="req-resolve-close",
    )
    trade = _trade(
        db,
        order,
        position_ticket="7001",
        entry_time=now - timedelta(hours=2),
        created_at=now - timedelta(hours=2),
    )
    fake = FakeLiveBroker(
        deals=[
            _deal(
                6001,
                position_ticket=7001,
                order_ticket=5001,
                type_=0,
                volume=0.01,
                price=2000.0,
                time=now - timedelta(hours=2) + timedelta(minutes=1),
            ),
            _deal(
                6002,
                position_ticket=7001,
                order_ticket=5001,
                type_=1,
                volume=0.01,
                price=2010.0,
                profit=10.0,
                commission=0.5,
                swap=0.2,
                time=now - timedelta(minutes=5),
            ),
        ]
    )

    result = resolve_live_trade(
        db,
        trade_id=trade.id,
        broker=fake,
        actor="desk",
        reason="broker SL/TP",
        bar_seconds=3600,
    )

    assert result.action == "closed"
    assert fake.close_calls == []
    trade = db.get(LiveTrade, trade.id)
    assert trade is not None
    assert trade.status == "closed"
    assert trade.exit_price == 2010.0
    assert trade.gross_pnl == 10.0
    assert trade.costs == 0.7
    assert trade.net_pnl == 9.3
    order = db.get(LiveOrder, order.id)
    assert order is not None and order.status == "closed"
    reconciliation = _reconciliation(db, order.id)
    assert reconciliation is not None and reconciliation.state == "closed"


def test_ambiguous_positions_do_not_close(db) -> None:
    order = _order(db, status="filled", volume_filled=0.01, request_id="req-resolve-ambiguous")
    trade = _trade(
        db,
        order,
        position_ticket=None,
        entry_time=datetime.now(UTC) - timedelta(hours=1),
    )
    fake = FakeLiveBroker(positions=[_position(7001), _position(7002)])

    result = resolve_live_trade(
        db,
        trade_id=trade.id,
        broker=fake,
        actor="desk",
        reason="ambiguous positions",
    )

    assert result.action == "ambiguous"
    assert fake.close_calls == []
    trade = db.get(LiveTrade, trade.id)
    assert trade is not None and trade.status == "open"
    reconciliation = _reconciliation(db, order.id)
    assert reconciliation is not None and reconciliation.state == "ambiguous"


def test_already_closed_trade_is_noop(db) -> None:
    order = _order(
        db,
        status="filled",
        volume_filled=0.01,
        broker_ticket="5001",
        deal_id="6001",
        request_id="req-resolve-closed",
    )
    trade = _trade(
        db,
        order,
        position_ticket="7001",
        status="closed",
        exit_time=datetime.now(UTC) - timedelta(minutes=1),
        exit_price=2010.0,
        gross_pnl=10.0,
        costs=0.7,
        net_pnl=9.3,
    )
    fake = FakeLiveBroker()

    result = resolve_live_trade(
        db,
        trade_id=trade.id,
        broker=fake,
        actor="desk",
        reason="already closed",
    )

    assert result.action == "already_closed"
    assert fake.history_calls == []
    assert fake.close_calls == []
    assert trade.status == "closed"


def test_resolve_state_fills_order_and_closes_broker_trade(db) -> None:
    now = datetime.now(UTC)
    fill_order = _order(
        db,
        status="unknown",
        created_at=now - timedelta(minutes=10),
        request_id="req-state-fill",
    )
    close_order = _order(
        db,
        status="filled",
        volume_filled=0.01,
        broker_ticket="5002",
        deal_id="6003",
        filled_at=now - timedelta(hours=2),
        created_at=now - timedelta(hours=2),
        request_id="req-state-close",
    )
    _trade(
        db,
        close_order,
        position_ticket="7002",
        entry_time=now - timedelta(hours=2),
        created_at=now - timedelta(hours=2),
    )
    fake = FakeLiveBroker(
        positions=[_position(7001)],
        deals=[
            _deal(
                6001,
                position_ticket=7001,
                order_ticket=5001,
                type_=0,
                time=now - timedelta(minutes=9),
            ),
            _deal(
                6002,
                position_ticket=7002,
                order_ticket=5002,
                type_=1,
                volume=0.01,
                price=2010.0,
                profit=10.0,
                commission=0.5,
                swap=0.2,
                time=now - timedelta(minutes=5),
            ),
        ],
    )

    summary = resolve_live_state(
        db,
        broker=fake,
        actor="desk",
        reason="state reconciliation",
        bar_seconds=3600,
    )

    assert summary["errors"] == 0
    fill_order = db.get(LiveOrder, fill_order.id)
    assert fill_order is not None and fill_order.status == "filled"
    close_trade = db.scalar(select(LiveTrade).where(LiveTrade.order_id == close_order.id))
    assert close_trade is not None
    assert close_trade.status == "closed"
    assert close_trade.net_pnl == 9.3
    assert fake.sends == []
