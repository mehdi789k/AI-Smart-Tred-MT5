"""Account/server/connection-bound live approvals and the order-path gate (P7-T5).

A live approval is a binding: account + server + connection + policy hash. Any
meaningful settings change produces a new policy hash and therefore invalidates
the old approval. Saving the same binding is a no-op and does not rotate it.
Every allowed/denied live attempt is audited.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.execution.reconcile import kill_switch_active
from app.models import (
    LiveApproval,
    LiveApprovalEvent,
    LiveOrderAttempt,
)
from app.services.risk.execution_gate import (
    Approval,
    ExecutionContext,
    ExecutionGateError,
    validate_order,
)

POLICY_FIELDS = (
    "is_enabled",
    "fixed_volume",
    "risk_percent",
    "order_type",
    "timeout_seconds",
    "break_even_trigger",
    "break_even_amount",
    "session_start",
    "session_end",
    "session_overnight",
    "weekdays",
    "max_hold_seconds",
    "allow_short",
    "contract_size",
    "volume_min",
    "volume_max",
    "volume_step",
)


class LiveGateError(RuntimeError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class LiveOrderResult:
    approved: bool
    order_id: str
    mode: str
    message: str
    approval_id: int


def compute_policy_hash(settings: dict[str, Any]) -> str:
    canonical = json.dumps(
        {key: settings.get(key) for key in POLICY_FIELDS},
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _now() -> datetime:
    return datetime.now(UTC)


def _record_attempt(
    db: Session,
    *,
    context: ExecutionContext,
    decision: str,
    code: str,
    message: str,
    policy_hash: str,
) -> LiveOrderAttempt:
    attempt = LiveOrderAttempt(
        account=context.account,
        server=context.server,
        connection_id=context.connection_id,
        policy_hash=policy_hash,
        symbol=context.symbol,
        strategy_id=context.strategy_id,
        volume=context.volume,
        decision=decision,
        code=code,
        message=message,
        created_at=_now(),
    )
    db.add(attempt)
    db.commit()
    return attempt


def _record_event(
    db: Session,
    *,
    approval_id: int,
    action: str,
    reason: str,
    actor: str,
) -> LiveApprovalEvent:
    event = LiveApprovalEvent(
        approval_id=approval_id,
        action=action,
        reason=reason,
        actor=actor,
        created_at=_now(),
    )
    db.add(event)
    db.commit()
    return event


def save_approval(
    db: Session,
    *,
    account: str,
    server: str,
    connection_id: str,
    policy_hash: str,
    actor: str,
    reason: str = "live approval",
) -> tuple[LiveApproval, bool]:
    existing = db.scalar(
        select(LiveApproval).where(
            LiveApproval.account == account,
            LiveApproval.server == server,
            LiveApproval.connection_id == connection_id,
            LiveApproval.policy_hash == policy_hash,
            LiveApproval.active.is_(True),
        )
    )
    if existing is not None:
        return existing, False

    previous = db.scalar(
        select(LiveApproval)
        .where(
            LiveApproval.account == account,
            LiveApproval.server == server,
            LiveApproval.connection_id == connection_id,
            LiveApproval.active.is_(True),
        )
        .order_by(LiveApproval.id.desc())
        .limit(1)
    )
    if previous is not None:
        previous.active = False
        previous.revoked_at = _now()
        _record_event(
            db,
            approval_id=previous.id,
            action="rotated",
            reason=reason,
            actor=actor,
        )

    approval = LiveApproval(
        account=account,
        server=server,
        connection_id=connection_id,
        policy_hash=policy_hash,
        active=True,
        created_at=_now(),
    )
    db.add(approval)
    db.flush()
    _record_event(
        db,
        approval_id=approval.id,
        action="created",
        reason=reason,
        actor=actor,
    )
    db.commit()
    db.refresh(approval)
    return approval, True


def revoke_approval(
    db: Session,
    approval_id: int,
    *,
    actor: str,
    reason: str,
) -> LiveApproval | None:
    approval = db.get(LiveApproval, approval_id)
    if approval is None:
        return None
    approval.active = False
    approval.revoked_at = _now()
    _record_event(
        db,
        approval_id=approval.id,
        action="revoked",
        reason=reason,
        actor=actor,
    )
    db.commit()
    db.refresh(approval)
    return approval


def get_active_approval(
    db: Session,
    *,
    account: str,
    server: str,
    connection_id: str,
    policy_hash: str,
) -> LiveApproval | None:
    return db.scalar(
        select(LiveApproval).where(
            LiveApproval.account == account,
            LiveApproval.server == server,
            LiveApproval.connection_id == connection_id,
            LiveApproval.policy_hash == policy_hash,
            LiveApproval.active.is_(True),
        )
    )


def assert_live_allowed(
    db: Session,
    *,
    context: ExecutionContext,
    approval: LiveApproval | None,
) -> LiveApproval:
    if context.mode != "live":
        raise LiveGateError("mode_not_live", "order is not in live mode")
    if approval is None or not approval.active:
        raise LiveGateError("no_active_approval", "no active approval for this binding")
    if approval.account != context.account:
        raise LiveGateError("account_mismatch", "approval account does not match")
    if approval.server != context.server:
        raise LiveGateError("server_mismatch", "approval server does not match")
    if (
        approval.connection_id
        and context.connection_id
        and approval.connection_id != context.connection_id
    ):
        raise LiveGateError("connection_mismatch", "approval connection does not match")
    if approval.policy_hash != context.policy_hash:
        raise LiveGateError("policy_mismatch", "approval policy hash does not match")
    if context.kill_switch_active:
        raise LiveGateError("kill_switch_active", "kill switch is active")

    effective = replace(
        context,
        approval=Approval(
            account=approval.account,
            server=approval.server,
            policy_hash=approval.policy_hash,
            active=True,
            connection_id=approval.connection_id,
        ),
    )
    try:
        validate_order(effective)
    except ExecutionGateError as exc:
        raise LiveGateError("order_validation_failed", str(exc)) from exc

    _record_event(
        db,
        approval_id=approval.id,
        action="order_allowed",
        reason="live order validated",
        actor="system",
    )
    return approval


def execute_live_order(
    db: Session,
    *,
    context: ExecutionContext,
    settings: dict[str, Any],
) -> LiveOrderResult:
    policy_hash = compute_policy_hash(settings)
    if kill_switch_active(db):
        _record_attempt(
            db,
            context=context,
            decision="denied",
            code="kill_switch_active",
            message="kill switch is active",
            policy_hash=policy_hash,
        )
        raise LiveGateError("kill_switch_active", "kill switch is active")
    approval = get_active_approval(
        db,
        account=context.account,
        server=context.server,
        connection_id=context.connection_id,
        policy_hash=policy_hash,
    )
    if approval is None:
        _record_attempt(
            db,
            context=context,
            decision="denied",
            code="no_active_approval",
            message="no active approval for account/server/connection/policy",
            policy_hash=policy_hash,
        )
        raise LiveGateError(
            "no_active_approval",
            "no active approval for account/server/connection/policy",
        )

    try:
        assert_live_allowed(db, context=context, approval=approval)
    except LiveGateError as exc:
        _record_attempt(
            db,
            context=context,
            decision="denied",
            code=exc.code,
            message=str(exc),
            policy_hash=policy_hash,
        )
        raise

    _record_attempt(
        db,
        context=context,
        decision="allowed",
        code="ok",
        message="live order gated and accepted",
        policy_hash=policy_hash,
    )
    return LiveOrderResult(
        approved=True,
        order_id=f"live-{approval.id}-{context.symbol}",
        mode="live",
        message="live order gated and accepted",
        approval_id=approval.id,
    )