from __future__ import annotations

from datetime import datetime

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
