"""Live approval and kill-switch administration (P9-T2)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routes.auth import current_user
from app.core.db import get_db
from app.execution.reconcile import get_kill_switch, set_kill_switch
from app.models import LiveApproval, LiveOrderAttempt, User
from app.schemas.live import (
    KillSwitchRequest,
    KillSwitchStateOut,
    LiveApprovalOut,
    LiveAttemptOut,
    RevokeRequest,
)
from app.services.risk.approvals import revoke_approval

router = APIRouter(prefix="/api/live", tags=["live"])
DbSession = Annotated[Session, Depends(get_db)]


def _approval_out(approval: LiveApproval) -> LiveApprovalOut:
    return LiveApprovalOut(
        id=approval.id,
        account=approval.account,
        server=approval.server,
        connection_id=approval.connection_id,
        policy_hash=approval.policy_hash,
        active=approval.active,
        created_at=approval.created_at,
        revoked_at=approval.revoked_at,
    )


@router.get("/approvals", response_model=list[LiveApprovalOut])
def list_approvals(
    user: Annotated[User, Depends(current_user)],
    *,
    db: DbSession,
    limit: int = Query(default=100, ge=1, le=500),
) -> list[LiveApprovalOut]:
    approvals = db.scalars(
        select(LiveApproval).order_by(LiveApproval.id.desc()).limit(limit)
    ).all()
    return [_approval_out(item) for item in approvals]


@router.post("/approvals/{approval_id}/revoke", response_model=LiveApprovalOut)
def revoke(
    approval_id: int,
    payload: RevokeRequest,
    user: Annotated[User, Depends(current_user)],
    *,
    db: DbSession,
) -> LiveApprovalOut:
    approval = revoke_approval(
        db,
        approval_id,
        actor=payload.actor,
        reason=payload.reason,
    )
    if approval is None:
        raise HTTPException(status_code=404, detail="approval_not_found")
    return _approval_out(approval)


@router.get("/kill-switch", response_model=KillSwitchStateOut)
def get_kill_switch_state(
    user: Annotated[User, Depends(current_user)],
    db: DbSession,
) -> KillSwitchStateOut:
    state = get_kill_switch(db)
    return KillSwitchStateOut(
        active=state.active,
        reason=state.reason,
        actor=state.actor,
        updated_at=state.updated_at,
    )


@router.post("/kill-switch", response_model=KillSwitchStateOut)
def update_kill_switch(
    payload: KillSwitchRequest,
    user: Annotated[User, Depends(current_user)],
    db: DbSession,
) -> KillSwitchStateOut:
    state = set_kill_switch(
        db,
        active=payload.active,
        reason=payload.reason,
        actor=payload.actor,
    )
    return KillSwitchStateOut(
        active=state.active,
        reason=state.reason,
        actor=state.actor,
        updated_at=state.updated_at,
    )


@router.get("/attempts", response_model=list[LiveAttemptOut])
def list_attempts(
    user: Annotated[User, Depends(current_user)],
    *,
    db: DbSession,
    limit: int = Query(default=50, ge=1, le=500),
) -> list[LiveAttemptOut]:
    attempts = db.scalars(
        select(LiveOrderAttempt).order_by(LiveOrderAttempt.id.desc()).limit(limit)
    ).all()
    return [
        LiveAttemptOut(
            id=item.id,
            account=item.account,
            server=item.server,
            connection_id=item.connection_id,
            symbol=item.symbol,
            strategy_id=item.strategy_id,
            volume=item.volume,
            decision=item.decision,
            code=item.code,
            message=item.message,
            created_at=item.created_at,
        )
        for item in attempts
    ]
