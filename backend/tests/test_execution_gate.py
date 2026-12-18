from __future__ import annotations

import pytest
from app.services.risk.execution_gate import (
    Approval,
    ExecutionContext,
    ExecutionGate,
    ExecutionGateError,
    KillSwitch,
    validate_order,
)


def _approval() -> Approval:
    return Approval(
        account="ACC-1",
        server="SERVER-1",
        policy_hash="policy-1",
        active=True,
    )


def _context(**overrides) -> ExecutionContext:
    defaults = {
        "account": "ACC-1",
        "server": "SERVER-1",
        "mode": "paper",
        "kill_switch_active": False,
        "approval": _approval(),
        "symbol": "EURUSD",
        "strategy_id": 1,
        "volume": 0.01,
        "price": 1.1000,
        "stop_loss": 1.0950,
        "take_profit": 1.1100,
        "side": "buy",
    }
    defaults.update(overrides)
    return ExecutionContext(**defaults)


def test_validate_order_allows_paper_mode() -> None:
    context = _context()

    assert validate_order(context) is None


def test_validate_order_rejects_live_without_approval() -> None:
    context = _context(mode="live", approval=None)

    with pytest.raises(ExecutionGateError):
        validate_order(context)


def test_validate_order_rejects_approval_mismatch() -> None:
    context = _context(mode="live", approval=_approval())

    # Approval is for ACC-1/SERVER-1, but context has different account/server
    context = _context(mode="live", account="ACC-2", server="SERVER-1", approval=_approval())

    with pytest.raises(ExecutionGateError):
        validate_order(context)


def test_validate_order_rejects_kill_switch() -> None:
    context = _context(kill_switch_active=True)

    with pytest.raises(ExecutionGateError):
        validate_order(context)


def test_validate_order_rejects_non_positive_volume() -> None:
    context = _context(volume=0.0)

    with pytest.raises(ExecutionGateError):
        validate_order(context)


def test_validate_order_rejects_invalid_stop_loss() -> None:
    context = _context(stop_loss=1.1500)  # above entry for a long

    with pytest.raises(ExecutionGateError):
        validate_order(context)


def test_validate_order_rejects_sell_stop_below_entry() -> None:
    context = _context(
        mode="live",
        approval=_approval(),
        side="sell",
        stop_loss=1.0950,
        take_profit=1.1100,
    )

    with pytest.raises(ExecutionGateError):
        validate_order(context)


def test_validate_order_rejects_sell_take_profit_above_entry() -> None:
    context = _context(
        mode="live",
        approval=_approval(),
        side="sell",
        stop_loss=1.1050,
        take_profit=1.1100,
    )

    with pytest.raises(ExecutionGateError):
        validate_order(context)


def test_validate_order_allows_valid_sell() -> None:
    context = _context(
        mode="live",
        approval=_approval(),
        side="sell",
        stop_loss=1.1050,
        take_profit=1.0900,
    )

    assert validate_order(context) is None


def test_execute_gate_allows_and_logs() -> None:
    gate = ExecutionGate()
    context = _context()

    result = gate.execute(context)

    assert result is not None
    assert result.approved is True
    assert result.order_id is not None


def test_execute_gate_blocks_kill_switch() -> None:
    gate = ExecutionGate()
    context = _context(kill_switch_active=True)

    with pytest.raises(ExecutionGateError):
        gate.execute(context)


def test_kill_switch_blocks_new_orders() -> None:
    kill_switch = KillSwitch(active=False)
    assert kill_switch.is_active is False

    kill_switch.activate()
    assert kill_switch.is_active is True


def test_kill_switch_reset_allows_orders() -> None:
    kill_switch = KillSwitch(active=True)
    kill_switch.reset()
    assert kill_switch.is_active is False


def test_execute_gate_uses_kill_switch() -> None:
    gate = ExecutionGate()
    context = _context()
    gate.kill_switch = kill_switch_with_active_state()

    with pytest.raises(ExecutionGateError):
        gate.execute(context)


def kill_switch_with_active_state() -> KillSwitch:
    switch = KillSwitch(active=False)
    switch.activate()
    return switch
