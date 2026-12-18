from __future__ import annotations

from datetime import UTC, datetime

import pytest
from app.execution.reconcile import (
    ReconcileError,
    assert_reconciliation_allowed,
    reconcile_order,
    set_kill_switch,
)
from app.models import (
    Base,
    KillSwitchState,
    OrderReconciliation,
    PaperOrder,
    PaperTrade,
    Strategy,
)
from app.services.risk.approvals import (
    LiveGateError,
    compute_policy_hash,
    execute_live_order,
    save_approval,
)
from app.services.risk.execution_gate import ExecutionContext
from app.testing.fakes_live import FakeLiveBroker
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


def _settings(**overrides: object) -> dict[str, object]:
    values: dict[str, object] = {
        "is_enabled": True,
        "fixed_volume": 0.1,
        "risk_percent": None,
        "order_type": "market",
        "side": "buy",
        "magic": 20261218,
        "comment": "live-test",
        "deviation_points": 20,
        "max_hold_seconds": 600,
        "timeout_seconds": None,
        "break_even_trigger": None,
        "break_even_amount": None,
        "session_start": "09:00",
        "session_end": "17:00",
        "session_overnight": False,
        "weekdays": [0],
        "allow_short": True,
        "contract_size": 100.0,
        "volume_min": 0.01,
        "volume_max": 10.0,
        "volume_step": 0.01,
    }
    values.update(overrides)
    return values


def _order(db, *, status: str = "sent", symbol: str = "EURUSD") -> PaperOrder:
    strategy = Strategy(
        name=f"strategy-{symbol}",
        type="builtin",
        symbol=symbol,
        timeframe="M1",
        parameters={},
    )
    db.add(strategy)
    db.commit()
    order = PaperOrder(
        strategy_id=strategy.id,
        symbol=symbol,
        side="buy",
        order_type="market",
        volume=0.5,
        request_price=1.10,
        status=status,
        created_at=datetime(2026, 12, 14, 10, 0, tzinfo=UTC),
    )
    db.add(order)
    db.commit()
    db.refresh(order)
    return order


def _count(db, model) -> int:
    return int(db.scalar(select(func.count()).select_from(model)) or 0)


def test_timeout_with_later_fill_marks_filled_and_binds_ticket(db) -> None:
    order = _order(db)
    reconciliation = reconcile_order(
        db,
        order_id=order.id,
        filled=True,
        fill_price=1.105,
        fill_volume=0.5,
        broker_ticket="T-1",
        deal_id="D-1",
    )

    assert reconciliation.state == "filled"
    db.refresh(order)
    assert order.status == "filled"
    assert order.broker_ticket == "T-1"
    assert order.deal_id == "D-1"

    trade = db.scalar(select(PaperTrade).where(PaperTrade.order_id == order.id))
    assert trade is not None
    assert trade.status == "open"
    assert trade.entry_price == 1.105
    assert trade.volume == 0.5
    assert trade.broker_ticket == "T-1"
    assert trade.deal_id == "D-1"


def test_no_fill_marks_unknown_and_blocks_retry(db) -> None:
    order = _order(db)
    with pytest.raises(ReconcileError) as excinfo:
        reconcile_order(db, order_id=order.id, filled=False)
    assert excinfo.value.code == "unknown_order"

    db.refresh(order)
    assert order.status == "unknown"

    reconciliation = db.scalar(
        select(OrderReconciliation).where(OrderReconciliation.paper_order_id == order.id)
    )
    assert reconciliation is not None and reconciliation.state == "unknown"

    with pytest.raises(ReconcileError) as retry:
        assert_reconciliation_allowed(db, symbol="EURUSD", strategy_id=order.strategy_id)
    assert retry.value.code == "order_unknown_retry_blocked"


def test_already_closed_order_is_not_closed_twice(db) -> None:
    order = _order(db, status="closed")
    reconciliation = reconcile_order(
        db,
        order_id=order.id,
        filled=True,
        fill_price=1.20,
        broker_ticket="T-2",
        deal_id="D-2",
    )
    assert reconciliation.state == "already_closed"
    db.refresh(order)
    assert order.status == "closed"
    assert _count(db, PaperTrade) == 0


def test_kill_switch_blocks_live_order_path(db) -> None:
    settings = _settings()
    policy = compute_policy_hash(settings)
    approval, _ = save_approval(
        db,
        account="ACC-1",
        server="SRV-1",
        connection_id="conn-1",
        policy_hash=policy,
        actor="desk",
    )
    assert approval.active is True

    set_kill_switch(db, active=True, reason="manual halt", actor="desk")
    context = ExecutionContext(
        account="ACC-1",
        server="SRV-1",
        mode="live",
        kill_switch_active=False,
        approval=None,
        symbol="EURUSD",
        strategy_id=1,
        volume=0.01,
        price=1.10,
        stop_loss=1.09,
        take_profit=1.12,
        connection_id="conn-1",
        policy_hash=policy,
    )
    with pytest.raises(LiveGateError) as excinfo:
        execute_live_order(db, context=context, settings=settings)
    assert excinfo.value.code == "kill_switch_active"

    set_kill_switch(db, active=False, reason="resume", actor="desk")
    result = execute_live_order(
        db,
        context=context,
        settings=settings,
        broker=FakeLiveBroker(),
    )
    assert result.approved is True
    assert db.get(KillSwitchState, 1) is not None
