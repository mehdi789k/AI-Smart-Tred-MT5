"""Live approval and kill-switch administration (P9-T2)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.routes.auth import current_user
from app.core.db import get_db
from app.execution.reconcile import get_kill_switch, set_kill_switch
from app.models import (
    LiveApproval,
    LiveOrder,
    LiveOrderAttempt,
    LiveTrade,
    OrderReconciliation,
    User,
)
from app.schemas.live import (
    KillSwitchRequest,
    KillSwitchStateOut,
    LiveApprovalOut,
    LiveAttemptOut,
    LiveDashboardAlert,
    LiveDashboardOut,
    LiveOrderOut,
    LiveTradeOut,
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


def _order_out(order: LiveOrder) -> LiveOrderOut:
    return LiveOrderOut(
        id=order.id,
        strategy_id=order.strategy_id,
        symbol=order.symbol,
        side=order.side,
        order_type=order.order_type,
        volume_requested=order.volume_requested,
        volume_filled=order.volume_filled,
        status=order.status,
        magic=order.magic,
        broker_ticket=order.broker_ticket,
        deal_id=order.deal_id,
        approval_id=order.approval_id,
        connection_id=order.connection_id,
        policy_hash=order.policy_hash,
        request_id=order.request_id,
        created_at=order.created_at,
        filled_at=order.filled_at,
        reject_code=order.reject_code,
        reject_reason=order.reject_reason,
        last_error=order.last_error,
    )


def _trade_out(trade: LiveTrade) -> LiveTradeOut:
    return LiveTradeOut(
        id=trade.id,
        order_id=trade.order_id,
        strategy_id=trade.strategy_id,
        symbol=trade.symbol,
        side=trade.side,
        volume=trade.volume,
        entry_time=trade.entry_time,
        entry_price=trade.entry_price,
        stop_loss=trade.stop_loss,
        take_profit=trade.take_profit,
        contract_size=trade.contract_size,
        broker_ticket=trade.broker_ticket,
        deal_id=trade.deal_id,
        magic=trade.magic,
        position_ticket=trade.position_ticket,
        exit_time=trade.exit_time,
        exit_price=trade.exit_price,
        bars_held=trade.bars_held,
        gross_pnl=trade.gross_pnl,
        costs=trade.costs,
        net_pnl=trade.net_pnl,
        status=trade.status,
        created_at=trade.created_at,
    )


@router.get("/approvals", response_model=list[LiveApprovalOut])
def list_approvals(
    user: Annotated[User, Depends(current_user)],
    *,
    db: DbSession,
    limit: int = Query(default=100, ge=1, le=500),
) -> list[LiveApprovalOut]:
    approvals = db.scalars(select(LiveApproval).order_by(LiveApproval.id.desc()).limit(limit)).all()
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


@router.get("/dashboard", response_model=LiveDashboardOut)
def live_dashboard(
    user: Annotated[User, Depends(current_user)],
    *,
    db: DbSession,
    order_status: str | None = Query(default=None, max_length=32),
    trade_status: str | None = Query(default=None, max_length=32),
    symbol: str | None = Query(default=None, max_length=128),
    limit: int = Query(default=50, ge=1, le=500),
) -> LiveDashboardOut:
    """Read-only live/demo ledger view. It never calls MT5 or sends anything."""

    def _count(model, *conditions) -> int:
        statement = select(func.count()).select_from(model)
        if conditions:
            statement = statement.where(*conditions)
        return int(db.scalar(statement) or 0)

    orders_statement = (
        select(LiveOrder).order_by(LiveOrder.created_at.desc(), LiveOrder.id.desc()).limit(limit)
    )
    if order_status:
        orders_statement = orders_statement.where(LiveOrder.status == order_status)
    if symbol:
        orders_statement = orders_statement.where(func.lower(LiveOrder.symbol) == symbol.lower())
    trades_statement = (
        select(LiveTrade).order_by(LiveTrade.created_at.desc(), LiveTrade.id.desc()).limit(limit)
    )
    if trade_status:
        trades_statement = trades_statement.where(LiveTrade.status == trade_status)
    if symbol:
        trades_statement = trades_statement.where(func.lower(LiveTrade.symbol) == symbol.lower())
    approvals_statement = (
        select(LiveApproval)
        .order_by(LiveApproval.created_at.desc(), LiveApproval.id.desc())
        .limit(limit)
    )

    orders = db.scalars(orders_statement).all()
    trades = db.scalars(trades_statement).all()
    approvals = db.scalars(approvals_statement).all()
    state = get_kill_switch(db)

    orders_total = _count(LiveOrder)
    filled_orders = _count(LiveOrder, LiveOrder.status == "filled")
    unknown_orders = _count(LiveOrder, LiveOrder.status.in_(("unknown", "sent", "partial")))
    ambiguous_reconciliations = _count(
        OrderReconciliation,
        OrderReconciliation.state.in_(("ambiguous", "incomplete_history", "unknown")),
    )
    open_trades = _count(LiveTrade, LiveTrade.status == "open")
    closed_trades = _count(LiveTrade, LiveTrade.status == "closed")
    active_approvals = _count(LiveApproval, LiveApproval.active.is_(True))

    alerts: list[LiveDashboardAlert] = []
    if unknown_orders:
        alerts.append(
            LiveDashboardAlert(
                code="live_unknown_orders",
                message="سفارشهای unknown/sent/partial نیازمند بررسی یا resolution هستند",
                count=unknown_orders,
            )
        )
    if ambiguous_reconciliations:
        alerts.append(
            LiveDashboardAlert(
                code="live_ambiguous_reconciliations",
                message="روشهای همترازی ambiguous/incomplete_history نیازمند تصمیم دستی هستند",
                count=ambiguous_reconciliations,
            )
        )
    if state.active:
        alerts.append(
            LiveDashboardAlert(
                code="kill_switch_active",
                message="kill switch فعال است؛ سفارشهای live مسدود هستند",
                count=1,
            )
        )
    if active_approvals == 0:
        alerts.append(
            LiveDashboardAlert(
                code="no_active_approvals",
                message="تأیید فعال برای حساب/اتصال/پالیسی وجود ندارد",
                count=1,
            )
        )

    return LiveDashboardOut(
        generated_at=datetime.now(UTC),
        counts={
            "orders": orders_total,
            "filled_orders": filled_orders,
            "unknown_orders": unknown_orders,
            "ambiguous_reconciliations": ambiguous_reconciliations,
            "open_trades": open_trades,
            "closed_trades": closed_trades,
            "active_approvals": active_approvals,
            "kill_switch_active": state.active,
        },
        orders=[_order_out(order) for order in orders],
        trades=[_trade_out(trade) for trade in trades],
        approvals=[_approval_out(approval) for approval in approvals],
        kill_switch=KillSwitchStateOut(
            active=state.active,
            reason=state.reason,
            actor=state.actor,
            updated_at=state.updated_at,
        ),
        alerts=alerts,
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
