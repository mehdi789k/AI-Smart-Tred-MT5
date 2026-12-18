from __future__ import annotations

from dataclasses import dataclass
from typing import Literal


class ExecutionGateError(ValueError):
    pass


@dataclass(frozen=True)
class Approval:
    account: str
    server: str
    policy_hash: str
    active: bool = True
    connection_id: str = ""


@dataclass(frozen=True)
class ExecutionContext:
    account: str
    server: str
    mode: Literal["paper", "live"]
    kill_switch_active: bool
    approval: Approval | None
    symbol: str
    strategy_id: int
    volume: float
    price: float
    stop_loss: float | None = None
    take_profit: float | None = None
    connection_id: str = ""
    policy_hash: str | None = None
    side: str = "buy"


@dataclass(frozen=True)
class ExecutionResult:
    approved: bool
    order_id: str
    mode: str
    message: str


class KillSwitch:
    def __init__(self, active: bool = False) -> None:
        self._active = active

    @property
    def is_active(self) -> bool:
        return self._active

    def activate(self) -> None:
        self._active = True

    def reset(self) -> None:
        self._active = False


def _validate_order(context: ExecutionContext, kill_switch: KillSwitch | None = None) -> None:
    switch = kill_switch or KillSwitch()
    if switch.is_active or context.kill_switch_active:
        raise ExecutionGateError("kill switch is active; order blocked")

    if context.volume <= 0:
        raise ExecutionGateError("volume must be positive")
    if context.price <= 0:
        raise ExecutionGateError("price must be positive")
    if context.side not in ("buy", "sell"):
        raise ExecutionGateError("side must be buy or sell")

    if context.mode == "live":
        if context.approval is None:
            raise ExecutionGateError("live trading requires approval")
        if not context.approval.active:
            raise ExecutionGateError("approval is inactive")
        if context.approval.account != context.account:
            raise ExecutionGateError("approval account mismatch")
        if context.approval.server != context.server:
            raise ExecutionGateError("approval server mismatch")
        if (
            context.approval.connection_id
            and context.connection_id
            and context.approval.connection_id != context.connection_id
        ):
            raise ExecutionGateError("approval connection mismatch")
        if context.policy_hash is not None and context.approval.policy_hash != context.policy_hash:
            raise ExecutionGateError("approval policy mismatch")

    if context.stop_loss is not None and context.price > 0:
        if context.side == "buy":
            if context.stop_loss >= context.price:
                raise ExecutionGateError("stop_loss must be below entry price for buy")
        elif context.stop_loss <= context.price:
            raise ExecutionGateError("stop_loss must be above entry price for sell")

    if context.take_profit is not None and context.price > 0:
        if context.side == "buy":
            if context.take_profit <= context.price:
                raise ExecutionGateError("take_profit must be above entry price for buy")
        elif context.take_profit >= context.price:
            raise ExecutionGateError("take_profit must be below entry price for sell")


def validate_order(context: ExecutionContext) -> None:
    _validate_order(context)


class ExecutionGate:
    def __init__(self) -> None:
        self.kill_switch = KillSwitch(active=False)

    def execute(self, context: ExecutionContext) -> ExecutionResult:
        _validate_order(context, kill_switch=self.kill_switch)

        order_id = f"paper-{context.account}-{context.symbol}-{context.strategy_id}"

        return ExecutionResult(
            approved=True,
            order_id=order_id,
            mode=context.mode,
            message="paper order validated and accepted",
        )
