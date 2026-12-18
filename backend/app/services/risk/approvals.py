"""Account/server/connection-bound live approvals and the order-path gate (P7-T5).

A live approval is a binding: account + server + connection + policy hash. Any
meaningful settings change produces a new policy hash and therefore invalidates
the old approval. Saving the same binding is a no-op and does not rotate it.
Every allowed/denied live attempt is audited.
"""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.execution.live_broker import LiveBroker, LiveOrderRequest
from app.execution.reconcile import (
    ReconcileError,
    assert_reconciliation_allowed,
    kill_switch_active,
)
from app.models import (
    LiveApproval,
    LiveApprovalEvent,
    LiveOrder,
    LiveOrderAttempt,
    LiveTrade,
    OrderReconciliation,
    SymbolSettings,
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
    broker_ticket: str | None = None
    deal_id: str | None = None
    volume_filled: float | None = None
    status: str = "filled"


def live_policy_payload(
    settings: SymbolSettings,
    *,
    magic: int,
    side: str,
    request_id: str,
    contract_size: float,
    volume_min: float,
    volume_max: float,
    volume_step: float,
    max_hold_seconds: int | None,
) -> dict[str, Any]:
    """Build the policy-bound settings for one live order.

    Only POLICY_FIELDS participate in the hash; side/magic/request_id are part
    of the concrete request but do not authorize a different strategy policy.
    """
    return {
        "is_enabled": settings.is_enabled,
        "fixed_volume": settings.fixed_volume,
        "risk_percent": settings.risk_percent,
        "order_type": "market",
        "timeout_seconds": None,
        "break_even_trigger": None,
        "break_even_amount": None,
        "session_start": settings.session_start,
        "session_end": settings.session_end,
        "session_overnight": settings.session_overnight,
        "weekdays": list(settings.weekdays),
        "max_hold_seconds": max_hold_seconds,
        "allow_short": settings.allow_short,
        "contract_size": float(contract_size),
        "volume_min": float(volume_min),
        "volume_max": float(volume_max),
        "volume_step": float(volume_step),
        "side": side,
        "magic": int(magic),
        "comment": "ai-live",
        "deviation_points": 20,
        "request_id": request_id,
    }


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


def _build_live_request(context: ExecutionContext, settings: dict[str, Any]) -> LiveOrderRequest:
    side = settings.get("side")
    if side not in ("buy", "sell"):
        raise LiveGateError("invalid_settings", "settings.side must be buy or sell")
    order_type = str(settings.get("order_type", "market"))
    if order_type != "market":
        raise LiveGateError("pending_not_supported", "market execution only in this phase")
    return LiveOrderRequest(
        strategy_id=context.strategy_id,
        symbol=context.symbol,
        side=side,
        order_type=order_type,
        volume=context.volume,
        request_price=context.price,
        stop_loss=context.stop_loss,
        take_profit=context.take_profit,
        magic=int(settings.get("magic") or 0),
        comment=str(settings.get("comment", "live"))[:31],
        deviation_points=int(settings.get("deviation_points", 20)),
    )


def _live_request_id(
    context: ExecutionContext,
    settings: dict[str, Any],
    policy_hash: str,
) -> str:
    explicit = settings.get("request_id")
    if isinstance(explicit, str) and explicit.strip():
        return explicit.strip()[:64]
    payload = "|".join(
        [
            context.account,
            context.server,
            context.connection_id,
            context.policy_hash or "",
            context.symbol,
            str(context.strategy_id),
            str(context.volume),
            str(context.price),
            str(context.stop_loss),
            str(context.take_profit),
            str(settings.get("side", "")),
            str(settings.get("order_type", "market")),
            str(settings.get("magic", 0)),
            policy_hash,
        ]
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:64]


def _replay(order: LiveOrder, message: str) -> LiveOrderResult:
    return LiveOrderResult(
        approved=order.status in ("filled", "closed"),
        order_id=str(order.id),
        mode="live",
        message=message,
        approval_id=order.approval_id or 0,
        broker_ticket=order.broker_ticket,
        deal_id=order.deal_id,
        volume_filled=order.volume_filled,
        status=order.status,
    )


def _reject_order(db: Session, order: LiveOrder, code: str, message: str) -> None:
    order.status = "rejected"
    order.reject_code = code
    order.reject_reason = message
    order.last_error = message
    db.commit()
    db.refresh(order)


def _mark_unknown(db: Session, order: LiveOrder, message: str) -> None:
    order.status = "unknown"
    order.last_error = message
    db.add(
        OrderReconciliation(
            paper_order_id=None,
            live_order_id=order.id,
            broker_ref=order.request_id,
            symbol=order.symbol,
            strategy_id=order.strategy_id,
            state="unknown",
            broker_ticket="",
            deal_id="",
            message=message,
            created_at=_now(),
        )
    )
    db.commit()
    db.refresh(order)


def _int_or_none(value: object) -> int | None:
    return int(value) if value is not None else None


def _validate_volume_policy(context: ExecutionContext, settings: dict[str, Any]) -> None:
    minimum = float(settings.get("volume_min") or 0.0)
    maximum = float(settings.get("volume_max") or math.inf)
    step = float(settings.get("volume_step") or 0.0)
    if context.volume < minimum or context.volume > maximum:
        raise LiveGateError(
            "volume_outside_policy",
            f"volume {context.volume} outside [{minimum}, {maximum}]",
        )
    if step > 0:
        steps = context.volume / step
        if not math.isclose(steps, round(steps), rel_tol=0, abs_tol=1e-9):
            raise LiveGateError(
                "volume_outside_policy",
                f"volume {context.volume} is not a multiple of step {step}",
            )


def execute_live_order(
    db: Session,
    *,
    context: ExecutionContext,
    settings: dict[str, Any],
    broker: LiveBroker | None = None,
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

    _validate_volume_policy(context, settings)
    if broker is None:
        _record_attempt(
            db,
            context=context,
            decision="denied",
            code="broker_unavailable",
            message="a live broker is required to execute",
            policy_hash=policy_hash,
        )
        raise LiveGateError("broker_unavailable", "a live broker is required to execute")

    try:
        assert_reconciliation_allowed(db, symbol=context.symbol, strategy_id=context.strategy_id)
    except ReconcileError as exc:
        _record_attempt(
            db,
            context=context,
            decision="denied",
            code=exc.code,
            message=str(exc),
            policy_hash=policy_hash,
        )
        raise LiveGateError(exc.code, str(exc)) from exc

    try:
        request = _build_live_request(context, settings)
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

    request_id = _live_request_id(context, settings, policy_hash)
    _record_attempt(
        db,
        context=context,
        decision="allowed",
        code="ok",
        message="live order gated and accepted",
        policy_hash=policy_hash,
    )
    order = LiveOrder(
        strategy_id=context.strategy_id,
        symbol=context.symbol,
        side=request.side,
        order_type=request.order_type,
        volume_requested=request.volume,
        volume_filled=None,
        status="intent",
        request_price=request.request_price,
        limit_price=None,
        stop_loss=request.stop_loss,
        take_profit=request.take_profit,
        magic=request.magic,
        comment=request.comment,
        approval_id=approval.id,
        connection_id=context.connection_id,
        policy_hash=policy_hash,
        request_id=request_id,
        created_at=_now(),
    )
    db.add(order)
    try:
        db.flush()
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = db.scalar(select(LiveOrder).where(LiveOrder.request_id == request_id))
        if existing is None:
            raise
        if existing.status in ("filled", "closed", "rejected"):
            return _replay(existing, f"idempotent replay ({existing.status})")
        _record_attempt(
            db,
            context=context,
            decision="denied",
            code="order_unknown_retry_blocked",
            message=f"existing {existing.status} order {existing.id} requires reconciliation",
            policy_hash=policy_hash,
        )
        raise LiveGateError(
            "order_unknown_retry_blocked",
            f"existing {existing.status} order {existing.id} requires reconciliation",
        ) from None

    check = broker.check(request)
    if not check.accepted:
        _reject_order(db, order, check.code, check.message)
        _record_attempt(
            db,
            context=context,
            decision="denied",
            code=check.code,
            message=check.message,
            policy_hash=policy_hash,
        )
        raise LiveGateError(check.code, check.message)

    order.status = "sent"
    db.commit()

    try:
        send = broker.send(request)
    except Exception as exc:  # timeout/network/connection: unknown, never retry blind
        message = f"{type(exc).__name__}: {exc}"
        _mark_unknown(db, order, message)
        _record_attempt(
            db,
            context=context,
            decision="unknown",
            code="unknown_order",
            message=message,
            policy_hash=policy_hash,
        )
        raise LiveGateError(
            "unknown_order", "broker send outcome is unknown; retry blocked"
        ) from exc

    if not send.accepted:
        if send.retcode in (10011, 10031) or send.code in ("timeout", "connection"):
            _mark_unknown(db, order, send.message or send.code)
            _record_attempt(
                db,
                context=context,
                decision="unknown",
                code="unknown_order",
                message=send.message or send.code,
                policy_hash=policy_hash,
            )
            raise LiveGateError("unknown_order", send.message or send.code)
        _reject_order(db, order, send.code, send.message)
        _record_attempt(
            db,
            context=context,
            decision="denied",
            code=send.code,
            message=send.message,
            policy_hash=policy_hash,
        )
        raise LiveGateError(send.code, send.message)

    if send.order_ticket is None:
        _mark_unknown(db, order, "broker accepted without a ticket")
        _record_attempt(
            db,
            context=context,
            decision="unknown",
            code="unknown_order",
            message="broker accepted without a ticket",
            policy_hash=policy_hash,
        )
        raise LiveGateError("unknown_order", "broker accepted without a ticket; retry blocked")

    now = _now()
    order.status = "filled"
    order.broker_ticket = str(send.order_ticket)
    order.deal_id = str(send.deal_ticket) if send.deal_ticket is not None else None
    order.volume_filled = send.volume if send.volume > 0 else request.volume
    order.filled_at = now
    order.last_error = ""
    db.add(
        LiveTrade(
            order_id=order.id,
            strategy_id=context.strategy_id,
            symbol=context.symbol,
            side=request.side,
            volume=order.volume_filled,
            entry_time=now,
            entry_price=send.price or request.request_price,
            stop_loss=request.stop_loss,
            take_profit=request.take_profit,
            max_hold_seconds=_int_or_none(settings.get("max_hold_seconds")),
            contract_size=float(settings.get("contract_size", 1.0)),
            magic=request.magic,
            position_ticket=None,
            broker_ticket=order.broker_ticket,
            deal_id=order.deal_id,
            status="open",
            created_at=now,
        )
    )
    db.add(
        OrderReconciliation(
            paper_order_id=None,
            live_order_id=order.id,
            broker_ref=order.request_id,
            symbol=context.symbol,
            strategy_id=context.strategy_id,
            state="filled",
            broker_ticket=order.broker_ticket or "",
            deal_id=order.deal_id or "",
            message="filled and ticket/deal bound",
            created_at=now,
        )
    )
    db.commit()
    db.refresh(order)
    return LiveOrderResult(
        approved=True,
        order_id=str(order.id),
        mode="live",
        message="live order filled",
        approval_id=order.approval_id or approval.id,
        broker_ticket=order.broker_ticket,
        deal_id=order.deal_id,
        volume_filled=order.volume_filled,
        status=order.status,
    )
