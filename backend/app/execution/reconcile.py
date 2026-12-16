"""Kill switch and broker reconciliation for unknown orders (P7-T6).

A timeout/error must not be retried blindly: the order becomes `unknown`, a
reconciliation row is written, and retry is blocked until the broker state is
resolved. A fill binds the broker ticket/deal and marks the order filled; an
already-closed order is never closed twice. The kill switch is independent of
the live approval and blocks the live order path.
"""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    KillSwitchState,
    OrderReconciliation,
    PaperOrder,
    PaperTrade,
    Symbol,
    SymbolSettings,
)


class ReconcileError(RuntimeError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def _now() -> datetime:
    return datetime.now(UTC)


def _state_row(db: Session) -> KillSwitchState:
    state = db.get(KillSwitchState, 1)
    if state is None:
        state = KillSwitchState(id=1, active=False, reason="", actor="", updated_at=_now())
        db.add(state)
        db.flush()
    return state


def kill_switch_active(db: Session) -> bool:
    return bool(_state_row(db).active)


def get_kill_switch(db: Session) -> KillSwitchState:
    return _state_row(db)


def set_kill_switch(
    db: Session, *, active: bool, reason: str, actor: str
) -> KillSwitchState:
    state = _state_row(db)
    state.active = active
    state.reason = reason
    state.actor = actor
    state.updated_at = _now()
    db.commit()
    db.refresh(state)
    return state


def _record(
    db: Session,
    *,
    order: PaperOrder | None,
    state: str,
    message: str,
    broker_ticket: str = "",
    deal_id: str = "",
) -> OrderReconciliation:
    reconciliation = OrderReconciliation(
        paper_order_id=order.id if order is not None else None,
        broker_ref=order.broker_ref if order is not None else "",
        symbol=order.symbol if order is not None else "",
        strategy_id=order.strategy_id if order is not None else 0,
        state=state,
        broker_ticket=broker_ticket,
        deal_id=deal_id,
        message=message,
        created_at=_now(),
    )
    db.add(reconciliation)
    db.commit()
    db.refresh(reconciliation)
    return reconciliation


def _settings_for_symbol(db: Session, symbol: str) -> SymbolSettings | None:
    return db.scalar(
        select(SymbolSettings)
        .join(Symbol, Symbol.id == SymbolSettings.symbol_id)
        .where(Symbol.mt5_symbol == symbol)
    )


def reconcile_order(
    db: Session,
    *,
    order_id: int,
    filled: bool,
    fill_price: float | None = None,
    fill_volume: float | None = None,
    broker_ticket: str | None = None,
    deal_id: str | None = None,
    now: datetime | None = None,
) -> OrderReconciliation:
    timestamp = now or _now()
    order = db.get(PaperOrder, order_id)
    if order is None:
        return _record(
            db,
            order=None,
            state="not_found",
            message=f"paper order {order_id} not found",
        )

    if order.status == "closed":
        return _record(
            db,
            order=order,
            state="already_closed",
            message="order already closed; no double close",
        )

    if filled:
        order.status = "filled"
        order.broker_ticket = broker_ticket or None
        order.deal_id = deal_id or None
        if order.filled_at is None:
            order.filled_at = timestamp
        trade = db.scalar(
            select(PaperTrade).where(PaperTrade.order_id == order.id)
        )
        if trade is None:
            settings = _settings_for_symbol(db, order.symbol)
            trade = PaperTrade(
                order_id=order.id,
                strategy_id=order.strategy_id,
                symbol=order.symbol,
                side=order.side,
                volume=fill_volume if fill_volume is not None else order.volume,
                entry_time=timestamp,
                entry_price=fill_price if fill_price is not None else order.request_price,
                stop_loss=None,
                take_profit=None,
                max_hold_seconds=None,
                contract_size=settings.contract_size if settings is not None else 1.0,
                status="open",
                created_at=timestamp,
            )
            db.add(trade)
            db.flush()
        trade.broker_ticket = broker_ticket or None
        trade.deal_id = deal_id or None
        return _record(
            db,
            order=order,
            state="filled",
            message="fill reconciled and ticket/deal bound",
            broker_ticket=broker_ticket or "",
            deal_id=deal_id or "",
        )

    order.status = "unknown"
    _record(
        db,
        order=order,
        state="unknown",
        message="no fill found; retry blocked until reconciled",
    )
    raise ReconcileError(
        "unknown_order",
        "no fill found; order marked unknown and retry blocked",
    )


def assert_reconciliation_allowed(
    db: Session, *, symbol: str, strategy_id: int
) -> None:
    if kill_switch_active(db):
        raise ReconcileError("kill_switch_active", "kill switch is active")
    blocked = db.scalar(
        select(OrderReconciliation)
        .where(
            OrderReconciliation.symbol == symbol,
            OrderReconciliation.strategy_id == strategy_id,
            OrderReconciliation.state == "unknown",
        )
        .order_by(OrderReconciliation.id.desc())
        .limit(1)
    )
    if blocked is not None:
        raise ReconcileError(
            "order_unknown_retry_blocked",
            "an unknown order for this symbol/strategy must be reconciled first",
        )