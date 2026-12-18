from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class LiveApprovalOut(BaseModel):
    id: int
    account: str
    server: str
    connection_id: str
    policy_hash: str
    active: bool
    created_at: datetime
    revoked_at: datetime | None = None


class RevokeRequest(BaseModel):
    reason: str = Field(min_length=1, max_length=512)
    actor: str = Field(min_length=1, max_length=128)


class KillSwitchStateOut(BaseModel):
    active: bool
    reason: str
    actor: str
    updated_at: datetime


class KillSwitchRequest(BaseModel):
    active: bool
    reason: str = Field(min_length=1, max_length=512)
    actor: str = Field(min_length=1, max_length=128)


class LiveAttemptOut(BaseModel):
    id: int
    account: str
    server: str
    connection_id: str
    symbol: str
    strategy_id: int
    volume: float
    decision: str
    code: str
    message: str
    created_at: datetime


class LiveOrderOut(BaseModel):
    id: int
    strategy_id: int
    symbol: str
    side: str
    order_type: str
    volume_requested: float
    volume_filled: float | None
    status: str
    magic: int
    broker_ticket: str | None
    deal_id: str | None
    approval_id: int | None
    connection_id: str
    policy_hash: str
    request_id: str
    created_at: datetime
    filled_at: datetime | None
    reject_code: str
    reject_reason: str
    last_error: str


class LiveTradeOut(BaseModel):
    id: int
    order_id: int
    strategy_id: int
    symbol: str
    side: str
    volume: float
    entry_time: datetime
    entry_price: float
    stop_loss: float | None
    take_profit: float | None
    contract_size: float
    broker_ticket: str | None
    deal_id: str | None
    magic: int
    position_ticket: str | None
    exit_time: datetime | None
    exit_price: float | None
    bars_held: int
    gross_pnl: float
    costs: float
    net_pnl: float
    status: str
    created_at: datetime


class LiveBrokerSnapshotOut(BaseModel):
    id: int
    account: str
    server: str
    connection_id: str
    captured_at: datetime
    source: str
    status: str
    equity: float | None
    balance: float | None
    positions: list[dict[str, Any]]
    orders: list[dict[str, Any]]
    error: str | None
    age_seconds: int
    is_stale: bool


class LiveDashboardAlert(BaseModel):
    code: str
    message: str
    count: int = 0


class LiveDashboardOut(BaseModel):
    generated_at: datetime
    scope: str = "live/demo"
    counts: dict[str, int | bool]
    orders: list[LiveOrderOut]
    trades: list[LiveTradeOut]
    approvals: list[LiveApprovalOut]
    kill_switch: KillSwitchStateOut
    broker_snapshot: LiveBrokerSnapshotOut | None = None
    alerts: list[LiveDashboardAlert]
