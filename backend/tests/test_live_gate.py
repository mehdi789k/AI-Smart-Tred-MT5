from __future__ import annotations

from typing import Literal

import pytest
from app.models import Base, LiveApproval, LiveOrderAttempt
from app.services.risk.approvals import (
    LiveGateError,
    assert_live_allowed,
    compute_policy_hash,
    execute_live_order,
    get_active_approval,
    save_approval,
)
from app.services.risk.execution_gate import (
    Approval,
    ExecutionContext,
    ExecutionGateError,
    validate_order,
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


def _policy(settings: dict[str, object] | None = None) -> str:
    return compute_policy_hash(settings or _settings())


def _context(
    *,
    account: str = "ACC-1",
    server: str = "SRV-1",
    connection_id: str = "conn-1",
    policy_hash: str | None = None,
    mode: Literal["paper", "live"] = "live",
    kill_switch_active: bool = False,
    stop_loss: float | None = 1.09,
    approval: Approval | None = None,
) -> ExecutionContext:
    policy = policy_hash if policy_hash is not None else _policy()
    return ExecutionContext(
        account=account,
        server=server,
        mode=mode,  # type: ignore[arg-type]
        kill_switch_active=kill_switch_active,
        approval=approval,
        symbol="EURUSD",
        strategy_id=1,
        volume=0.01,
        price=1.10,
        stop_loss=stop_loss,
        take_profit=1.12,
        connection_id=connection_id,
        policy_hash=policy,
    )


def _saved_approval(
    db,
    *,
    account: str = "ACC-1",
    server: str = "SRV-1",
    connection_id: str = "conn-1",
    policy_hash: str | None = None,
) -> LiveApproval:
    policy = policy_hash or _policy()
    approval, _ = save_approval(
        db,
        account=account,
        server=server,
        connection_id=connection_id,
        policy_hash=policy,
        actor="desk",
    )
    return approval


def _attempts(db) -> list[LiveOrderAttempt]:
    return list(db.scalars(select(LiveOrderAttempt).order_by(LiveOrderAttempt.id)))


def test_live_order_without_approval_is_denied(db) -> None:
    context = _context()
    with pytest.raises(LiveGateError) as excinfo:
        execute_live_order(db, context=context, settings=_settings())

    assert excinfo.value.code == "no_active_approval"
    attempts = _attempts(db)
    assert len(attempts) == 1
    assert attempts[0].decision == "denied"
    assert attempts[0].code == "no_active_approval"


def test_assert_requires_matching_binding(db) -> None:
    approval = _saved_approval(db)
    cases = {
        "account_mismatch": _context(account="ACC-2"),
        "server_mismatch": _context(server="SRV-2"),
        "connection_mismatch": _context(connection_id="conn-2"),
        "policy_mismatch": _context(policy_hash="policy-other"),
    }
    for expected_code, context in cases.items():
        with pytest.raises(LiveGateError) as excinfo:
            assert_live_allowed(db, context=context, approval=approval)
        assert excinfo.value.code == expected_code


def test_policy_change_rotates_approval_and_invalidates_old(db) -> None:
    old_policy = _policy()
    _saved_approval(db, policy_hash=old_policy)

    new_settings = _settings(fixed_volume=0.2)
    new_policy = compute_policy_hash(new_settings)
    assert new_policy != old_policy

    # Old policy no longer has an active binding.
    with pytest.raises(LiveGateError) as excinfo:
        execute_live_order(
            db,
            context=_context(policy_hash=old_policy),
            settings=new_settings,
        )
    assert excinfo.value.code == "no_active_approval"

    approval, changed = save_approval(
        db,
        account="ACC-1",
        server="SRV-1",
        connection_id="conn-1",
        policy_hash=new_policy,
        actor="desk",
    )
    assert changed is True
    assert approval.active is True

    result = execute_live_order(
        db,
        context=_context(policy_hash=new_policy),
        settings=new_settings,
        broker=FakeLiveBroker(),
    )
    assert result.approved is True
    assert result.approval_id == approval.id
    assert any(a.decision == "allowed" for a in _attempts(db))


def test_noop_save_preserves_binding(db) -> None:
    policy = _policy()
    first, changed_first = save_approval(
        db,
        account="ACC-1",
        server="SRV-1",
        connection_id="conn-1",
        policy_hash=policy,
        actor="desk",
    )
    second, changed_second = save_approval(
        db,
        account="ACC-1",
        server="SRV-1",
        connection_id="conn-1",
        policy_hash=policy,
        actor="desk",
    )
    assert changed_first is True
    assert changed_second is False
    assert second.id == first.id
    assert (
        get_active_approval(
            db,
            account="ACC-1",
            server="SRV-1",
            connection_id="conn-1",
            policy_hash=policy,
        )
        is not None
    )

    result = execute_live_order(
        db, context=_context(), settings=_settings(), broker=FakeLiveBroker()
    )
    assert result.approved is True


def test_order_path_gate_rejects_bad_stop_loss(db) -> None:
    _saved_approval(db)
    context = _context(stop_loss=1.20)  # above entry for a long
    with pytest.raises(LiveGateError) as excinfo:
        execute_live_order(db, context=context, settings=_settings())
    assert excinfo.value.code == "order_validation_failed"
    assert _attempts(db)[-1].decision == "denied"


def test_kill_switch_denies_live_order(db) -> None:
    _saved_approval(db)
    context = _context(kill_switch_active=True)
    with pytest.raises(LiveGateError) as excinfo:
        execute_live_order(db, context=context, settings=_settings())
    assert excinfo.value.code == "kill_switch_active"


def test_validate_order_still_checks_policy_when_supplied(db) -> None:
    approval = Approval(
        account="ACC-1",
        server="SRV-1",
        policy_hash="policy-a",
        connection_id="conn-1",
    )
    context = _context(approval=approval, policy_hash="policy-b")
    with pytest.raises(ExecutionGateError):
        validate_order(context)
