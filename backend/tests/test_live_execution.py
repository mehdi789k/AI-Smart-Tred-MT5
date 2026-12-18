from __future__ import annotations

import pytest
from app.execution.live_broker import LiveSendResult
from app.execution.reconcile import set_kill_switch
from app.models import (
    Base,
    LiveOrder,
    LiveTrade,
    OrderReconciliation,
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
        "side": "buy",
        "order_type": "market",
        "magic": 20261218,
        "comment": "live-test",
        "deviation_points": 20,
        "max_hold_seconds": 600,
        "contract_size": 100.0,
        "is_enabled": True,
        "fixed_volume": 0.1,
        "risk_percent": None,
        "timeout_seconds": None,
        "break_even_trigger": None,
        "break_even_amount": None,
        "session_start": "09:00",
        "session_end": "17:00",
        "session_overnight": False,
        "weekdays": [0],
        "allow_short": True,
        "volume_min": 0.01,
        "volume_max": 10.0,
        "volume_step": 0.01,
    }
    values.update(overrides)
    return values


def _context(**overrides: object) -> ExecutionContext:
    values: dict[str, object] = {
        "account": "ACC-1",
        "server": "SRV-1",
        "mode": "live",
        "kill_switch_active": False,
        "approval": None,
        "symbol": "XAUUSD_l",
        "strategy_id": 1,
        "volume": 0.01,
        "price": 2000.0,
        "stop_loss": 1990.0,
        "take_profit": 2020.0,
        "connection_id": "conn-1",
        "policy_hash": compute_policy_hash(_settings()),
    }
    values.update(overrides)
    return ExecutionContext(**values)  # type: ignore[arg-type]


def _saved_approval(db, settings: dict[str, object]):
    approval, _ = save_approval(
        db,
        account="ACC-1",
        server="SRV-1",
        connection_id="conn-1",
        policy_hash=compute_policy_hash(settings),
        actor="desk",
    )
    return approval


def _count(db, model) -> int:
    return int(db.scalar(select(func.count()).select_from(model)) or 0)


def test_volume_outside_policy_denied_before_broker(db) -> None:
    settings = _settings()
    _saved_approval(db, settings)
    fake = FakeLiveBroker()

    with pytest.raises(LiveGateError) as excinfo:
        execute_live_order(db, context=_context(volume=0.015), settings=settings, broker=fake)

    assert excinfo.value.code == "volume_outside_policy"
    assert fake.checks == []
    assert fake.sends == []


def test_fill_persists_order_trade_and_reconciliation(db) -> None:
    settings = _settings()
    _saved_approval(db, settings)
    fake = FakeLiveBroker(
        send_result=LiveSendResult(
            accepted=True,
            retcode=10009,
            order_ticket=5001,
            deal_ticket=6001,
            volume=0.01,
            price=2000.0,
            code="ok",
            message="ok",
        )
    )

    result = execute_live_order(db, context=_context(), settings=settings, broker=fake)

    assert result.approved is True
    assert result.status == "filled"
    assert result.broker_ticket == "5001"
    assert result.deal_id == "6001"
    assert result.volume_filled == 0.01

    order = db.scalar(select(LiveOrder).where(LiveOrder.broker_ticket == "5001"))
    assert order is not None
    assert order.status == "filled"
    assert order.volume_requested == 0.01
    assert order.volume_filled == 0.01
    assert order.request_id
    assert order.approval_id is not None

    trade = db.scalar(select(LiveTrade).where(LiveTrade.order_id == order.id))
    assert trade is not None
    assert trade.volume == 0.01
    assert trade.entry_price == 2000.0
    assert trade.status == "open"
    assert trade.broker_ticket == "5001"

    reconciliation = db.scalar(
        select(OrderReconciliation).where(OrderReconciliation.live_order_id == order.id)
    )
    assert reconciliation is not None
    assert reconciliation.state == "filled"
    assert reconciliation.broker_ticket == "5001"
    assert len(fake.checks) == 1
    assert len(fake.sends) == 1


def test_duplicate_request_does_not_resend(db) -> None:
    settings = _settings(request_id="req-dup-1")
    _saved_approval(db, settings)
    fake = FakeLiveBroker()

    first = execute_live_order(db, context=_context(), settings=settings, broker=fake)
    second = execute_live_order(db, context=_context(), settings=settings, broker=fake)

    assert first.order_id == second.order_id
    assert second.broker_ticket == first.broker_ticket
    assert "idempotent replay" in second.message
    assert _count(db, LiveOrder) == 1
    assert len(fake.sends) == 1


def test_without_approval_no_broker_call(db) -> None:
    fake = FakeLiveBroker()
    with pytest.raises(LiveGateError) as excinfo:
        execute_live_order(db, context=_context(), settings=_settings(), broker=fake)

    assert excinfo.value.code == "no_active_approval"
    assert fake.checks == []
    assert fake.sends == []


def test_kill_switch_no_broker_call(db) -> None:
    settings = _settings()
    _saved_approval(db, settings)
    set_kill_switch(db, active=True, reason="test halt", actor="desk")
    fake = FakeLiveBroker()

    with pytest.raises(LiveGateError) as excinfo:
        execute_live_order(db, context=_context(), settings=settings, broker=fake)

    assert excinfo.value.code == "kill_switch_active"
    assert fake.checks == []
    assert fake.sends == []


def test_account_mismatch_no_broker_call(db) -> None:
    settings = _settings()
    _saved_approval(db, settings)
    fake = FakeLiveBroker()

    with pytest.raises(LiveGateError) as excinfo:
        execute_live_order(
            db,
            context=_context(account="ACC-2"),
            settings=settings,
            broker=fake,
        )

    assert excinfo.value.code == "no_active_approval"
    assert fake.checks == []
    assert fake.sends == []


def test_broker_rejection_persists_rejected_order_without_trade(db) -> None:
    settings = _settings(request_id="req-reject-1")
    _saved_approval(db, settings)
    fake = FakeLiveBroker(
        send_result=LiveSendResult(
            accepted=False,
            retcode=10006,
            order_ticket=None,
            deal_ticket=None,
            volume=0.0,
            price=0.0,
            code="rejected",
            message="rejected",
        )
    )

    with pytest.raises(LiveGateError) as excinfo:
        execute_live_order(db, context=_context(), settings=settings, broker=fake)

    assert excinfo.value.code == "rejected"
    order = db.scalar(select(LiveOrder).where(LiveOrder.request_id == "req-reject-1"))
    assert order is not None
    assert order.status == "rejected"
    assert order.reject_code == "rejected"
    assert _count(db, LiveTrade) == 0
    assert len(fake.sends) == 1


def test_timeout_exception_marks_unknown_and_blocks_retry(db) -> None:
    settings = _settings(request_id="req-timeout-1")
    _saved_approval(db, settings)
    fake = FakeLiveBroker(send_exception=TimeoutError("timeout"))

    with pytest.raises(LiveGateError) as excinfo:
        execute_live_order(db, context=_context(), settings=settings, broker=fake)

    assert excinfo.value.code == "unknown_order"
    order = db.scalar(select(LiveOrder).where(LiveOrder.request_id == "req-timeout-1"))
    assert order is not None
    assert order.status == "unknown"
    assert "TimeoutError" in order.last_error

    reconciliation = db.scalar(
        select(OrderReconciliation).where(OrderReconciliation.live_order_id == order.id)
    )
    assert reconciliation is not None and reconciliation.state == "unknown"

    retry_settings = _settings(request_id="req-after-timeout")
    with pytest.raises(LiveGateError) as retry:
        execute_live_order(db, context=_context(), settings=retry_settings, broker=fake)
    assert retry.value.code == "order_unknown_retry_blocked"
    assert len(fake.sends) == 1


def test_timeout_retcode_marks_unknown(db) -> None:
    settings = _settings(request_id="req-timeout-retcode")
    _saved_approval(db, settings)
    fake = FakeLiveBroker(
        send_result=LiveSendResult(
            accepted=False,
            retcode=10011,
            order_ticket=None,
            deal_ticket=None,
            volume=0.0,
            price=0.0,
            code="timeout",
            message="timeout",
        )
    )

    with pytest.raises(LiveGateError) as excinfo:
        execute_live_order(db, context=_context(), settings=settings, broker=fake)

    assert excinfo.value.code == "unknown_order"
    order = db.scalar(select(LiveOrder).where(LiveOrder.request_id == "req-timeout-retcode"))
    assert order is not None and order.status == "unknown"


def test_pending_order_type_rejected_without_broker(db) -> None:
    settings = _settings(request_id="req-limit", order_type="limit")
    _saved_approval(db, settings)
    fake = FakeLiveBroker()

    with pytest.raises(LiveGateError):
        execute_live_order(
            db,
            context=_context(policy_hash=compute_policy_hash(settings)),
            settings=settings,
            broker=fake,
        )
    assert fake.checks == []
    assert fake.sends == []
    assert _count(db, LiveOrder) == 0


def test_missing_side_rejected_without_broker(db) -> None:
    settings = _settings(request_id="req-noside")
    settings.pop("side")
    _saved_approval(db, settings)
    fake = FakeLiveBroker()

    with pytest.raises(LiveGateError) as excinfo:
        execute_live_order(db, context=_context(), settings=settings, broker=fake)

    assert excinfo.value.code == "invalid_settings"
    assert fake.checks == []
    assert fake.sends == []
    assert _count(db, LiveOrder) == 0


def test_partial_fill_records_actual_volume(db) -> None:
    settings = _settings(request_id="req-partial-1")
    _saved_approval(db, settings)
    fake = FakeLiveBroker(
        send_result=LiveSendResult(
            accepted=True,
            retcode=10010,
            order_ticket=5002,
            deal_ticket=6002,
            volume=0.006,
            price=2000.0,
            code="partial",
            message="partial",
        )
    )

    result = execute_live_order(db, context=_context(), settings=settings, broker=fake)

    assert result.status == "filled"
    assert result.volume_filled == 0.006
    order = db.scalar(select(LiveOrder).where(LiveOrder.request_id == "req-partial-1"))
    assert order is not None
    assert order.volume_filled == 0.006
    trade = db.scalar(select(LiveTrade).where(LiveTrade.order_id == order.id))
    assert trade is not None and trade.volume == 0.006
