"""Resolve live orders/trades against broker state (Phase 5).

A timeout, a lost response, or a broker-side SL/TP close is not a local truth.
This module reads broker positions/orders/history and reconciles the live ledger
without ever sending a new order. Unknown state stays explicit and blocks retry
until a human/operator resolves it; a fill is bound to the broker position/deal;
a full close is bound to the closing deal(s) and never double-closes.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select

from app.adapters.mt5_client import DealInfo, PositionInfo
from app.execution.live_broker import LiveBroker
from app.models import LiveOrder, LiveTrade, OrderReconciliation, Symbol, SymbolSettings

_VOLUME_EPS = 1e-12
_HISTORY_LOOKBACK = timedelta(minutes=5)


class LiveResolutionError(RuntimeError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class LiveResolutionResult:
    order_id: int | None
    trade_id: int | None
    action: str
    message: str
    broker_ticket: str | None = None
    deal_id: str | None = None


def _aware(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def _now() -> datetime:
    return datetime.now(UTC)


def _volume(value: float | None) -> float:
    return float(value or 0.0)


def _side_type(side: str) -> int:
    return 0 if side == "buy" else 1


def _reconciliation_for(db, order_id: int) -> OrderReconciliation | None:
    return db.scalar(
        select(OrderReconciliation)
        .where(OrderReconciliation.live_order_id == order_id)
        .order_by(OrderReconciliation.id.desc())
        .limit(1)
    )


def _record_reconciliation(
    db,
    order: LiveOrder,
    state: str,
    message: str,
    *,
    broker_ticket: str | None = None,
    deal_id: str | None = None,
    now: datetime | None = None,
) -> OrderReconciliation:
    timestamp = _aware(now or _now())
    row = _reconciliation_for(db, order.id)
    if row is None:
        row = OrderReconciliation(
            paper_order_id=None,
            live_order_id=order.id,
            broker_ref=order.request_id,
            symbol=order.symbol,
            strategy_id=order.strategy_id,
            state=state,
            broker_ticket=broker_ticket or "",
            deal_id=deal_id or "",
            message=message,
            created_at=timestamp,
        )
        db.add(row)
    else:
        row.state = state
        row.broker_ticket = broker_ticket or ""
        row.deal_id = deal_id or ""
        row.message = message
        row.created_at = timestamp
    db.commit()
    db.refresh(row)
    return row


def _contract_size(db, symbol: str) -> float:
    settings = db.scalar(
        select(SymbolSettings)
        .join(Symbol, Symbol.id == SymbolSettings.symbol_id)
        .where(Symbol.mt5_symbol == symbol)
    )
    if settings is None or float(settings.contract_size or 0) <= 0:
        return 1.0
    return float(settings.contract_size)


def _positions_for_order(broker: LiveBroker, order: LiveOrder) -> list[PositionInfo]:
    target = _volume(
        order.volume_filled if order.volume_filled is not None else order.volume_requested
    )
    positions = broker.positions(order.symbol)
    matches = [
        position
        for position in positions
        if position.symbol == order.symbol
        and int(position.magic) == int(order.magic)
        and abs(position.volume - target) <= _VOLUME_EPS
        and position.type == _side_type(order.side)
    ]
    if len(matches) == 1:
        return matches
    # A partial fill may have been persisted with a different volume; accept one
    # smaller position for the same side/magic/symbol only when it is unambiguous.
    smaller = [
        position
        for position in positions
        if position.symbol == order.symbol
        and int(position.magic) == int(order.magic)
        and position.volume <= target + _VOLUME_EPS
        and position.type == _side_type(order.side)
    ]
    if len(smaller) == 1:
        return smaller
    return matches


def _entry_deals_for_order(broker: LiveBroker, order: LiveOrder) -> list[DealInfo]:
    target = _volume(
        order.volume_filled if order.volume_filled is not None else order.volume_requested
    )
    started = _aware(order.created_at) - _HISTORY_LOOKBACK
    deals = broker.history_deals(started)
    matches: list[DealInfo] = []
    for deal in deals:
        if deal.symbol != order.symbol:
            continue
        if order.broker_ticket and str(deal.order_ticket) == order.broker_ticket:
            matches.append(deal)
            continue
        if order.deal_id and str(deal.ticket) == order.deal_id:
            matches.append(deal)
            continue
        if order.broker_ticket and str(deal.position_ticket) == order.broker_ticket:
            matches.append(deal)
            continue
        if order.broker_ticket or order.deal_id:
            continue
        if deal.type != 0:
            continue
        if abs(deal.volume - target) > _VOLUME_EPS:
            continue
        reference = _aware(order.filled_at or order.created_at)
        if abs((_aware(deal.time) - reference).total_seconds()) > 3600:
            continue
        matches.append(deal)
    unique: dict[tuple[int, int], DealInfo] = {}
    for deal in matches:
        unique[(deal.ticket, deal.position_ticket)] = deal
    return list(unique.values())


def _pending_orders_for_order(broker: LiveBroker, order: LiveOrder) -> list[Any]:
    orders = broker.orders(order.symbol)
    matches = [
        order_row
        for order_row in orders
        if order_row.symbol == order.symbol
        and abs(order_row.volume - _volume(order.volume_requested)) <= _VOLUME_EPS
        and (not order.broker_ticket or str(order_row.ticket) == order.broker_ticket)
        and (not order.comment or order.comment in (order_row.comment or ""))
    ]
    return matches


def _bind_position(
    db,
    order: LiveOrder,
    position: PositionInfo,
    deal: DealInfo | None,
    *,
    now: datetime,
) -> LiveResolutionResult:
    trade = db.scalar(select(LiveTrade).where(LiveTrade.order_id == order.id))
    bound_order_ticket = order.broker_ticket or (
        str(deal.order_ticket) if deal is not None else str(position.ticket)
    )
    bound_deal_id = order.deal_id or (str(deal.ticket) if deal is not None else None)
    if trade is not None:
        if trade.status == "closed":
            _record_reconciliation(
                db,
                order,
                "ambiguous",
                "a closed trade already exists for this order and a broker position is present",
                broker_ticket=order.broker_ticket or "",
                deal_id=order.deal_id or "",
                now=now,
            )
            return LiveResolutionResult(
                order.id, trade.id, "ambiguous", "closed trade plus live position"
            )
        if (
            trade.status == "open"
            and str(trade.position_ticket or "") == str(position.ticket)
            and abs(trade.volume - position.volume) <= _VOLUME_EPS
        ):
            order.status = "filled"
            order.volume_filled = position.volume
            order.filled_at = order.filled_at or now
            order.broker_ticket = bound_order_ticket
            order.deal_id = bound_deal_id
            order.last_error = ""
            _record_reconciliation(
                db,
                order,
                "filled",
                "order already bound to the broker position",
                broker_ticket=order.broker_ticket,
                deal_id=order.deal_id or "",
                now=now,
            )
            return LiveResolutionResult(
                order.id,
                trade.id,
                "reconciled",
                "already bound to broker position",
                order.broker_ticket,
                order.deal_id,
            )

    trade = LiveTrade(
        order_id=order.id,
        strategy_id=order.strategy_id,
        symbol=order.symbol,
        side=order.side,
        volume=position.volume,
        entry_time=order.filled_at or order.created_at,
        entry_price=position.open_price,
        stop_loss=order.stop_loss,
        take_profit=order.take_profit,
        max_hold_seconds=None,
        contract_size=_contract_size(db, order.symbol),
        magic=order.magic,
        position_ticket=str(position.ticket),
        broker_ticket=bound_order_ticket,
        deal_id=bound_deal_id,
        status="open",
        created_at=now,
    )
    db.add(trade)
    order.status = "filled"
    order.volume_filled = position.volume
    order.filled_at = order.filled_at or now
    order.broker_ticket = bound_order_ticket
    order.deal_id = bound_deal_id
    order.last_error = ""
    db.commit()
    db.refresh(order)
    db.refresh(trade)
    _record_reconciliation(
        db,
        order,
        "filled",
        "broker position/deal bound",
        broker_ticket=order.broker_ticket,
        deal_id=order.deal_id or "",
        now=now,
    )
    return LiveResolutionResult(
        order.id,
        trade.id,
        "filled",
        "broker position/deal bound",
        order.broker_ticket,
        order.deal_id,
    )


def _bind_deal(
    db,
    order: LiveOrder,
    deal: DealInfo,
    *,
    now: datetime,
) -> LiveResolutionResult:
    trade = LiveTrade(
        order_id=order.id,
        strategy_id=order.strategy_id,
        symbol=order.symbol,
        side=order.side,
        volume=deal.volume,
        entry_time=deal.time,
        entry_price=deal.price,
        stop_loss=order.stop_loss,
        take_profit=order.take_profit,
        max_hold_seconds=None,
        contract_size=_contract_size(db, order.symbol),
        magic=order.magic,
        position_ticket=str(deal.position_ticket),
        broker_ticket=order.broker_ticket or str(deal.order_ticket),
        deal_id=str(deal.ticket),
        status="open",
        created_at=now,
    )
    db.add(trade)
    order.status = "filled"
    order.volume_filled = deal.volume
    order.filled_at = deal.time
    order.broker_ticket = order.broker_ticket or str(deal.order_ticket)
    order.deal_id = str(deal.ticket)
    order.last_error = ""
    db.commit()
    db.refresh(order)
    db.refresh(trade)
    _record_reconciliation(
        db,
        order,
        "filled",
        "broker entry deal bound",
        broker_ticket=order.broker_ticket,
        deal_id=order.deal_id,
        now=now,
    )
    return LiveResolutionResult(
        order.id,
        trade.id,
        "filled",
        "broker entry deal bound",
        order.broker_ticket,
        order.deal_id,
    )


def resolve_live_order(
    db,
    *,
    order_id: int,
    broker: LiveBroker,
    actor: str,
    reason: str,
    now: datetime | None = None,
) -> LiveResolutionResult:
    """Reconcile one unknown/sent order from broker positions/orders/history."""
    timestamp = _aware(now or _now())
    order = db.get(LiveOrder, order_id)
    if order is None:
        raise LiveResolutionError("order_not_found", f"live order {order_id} not found")
    if order.status in {"filled", "closed", "rejected"}:
        return LiveResolutionResult(
            order.id,
            None,
            "already_terminal",
            f"order is {order.status}; no broker action taken",
        )
    if order.status == "intent":
        _record_reconciliation(
            db,
            order,
            "not_sent",
            "order is still an intent and was never sent",
            now=timestamp,
        )
        return LiveResolutionResult(order.id, None, "not_sent", "intent was never sent")

    positions = _positions_for_order(broker, order)
    if len(positions) == 1:
        deals = _entry_deals_for_order(broker, order)
        deal = deals[0] if len(deals) == 1 else None
        return _bind_position(db, order, positions[0], deal, now=timestamp)
    if len(positions) > 1:
        _record_reconciliation(
            db,
            order,
            "ambiguous",
            f"{len(positions)} matching broker positions; manual resolution required",
            now=timestamp,
        )
        return LiveResolutionResult(
            order.id, None, "ambiguous", "multiple matching broker positions"
        )

    deals = _entry_deals_for_order(broker, order)
    if len(deals) == 1:
        return _bind_deal(db, order, deals[0], now=timestamp)
    if len(deals) > 1:
        _record_reconciliation(
            db,
            order,
            "ambiguous",
            f"{len(deals)} matching entry deals; manual resolution required",
            now=timestamp,
        )
        return LiveResolutionResult(order.id, None, "ambiguous", "multiple matching entry deals")

    pending = _pending_orders_for_order(broker, order)
    if len(pending) == 1:
        order.status = "unknown"
        _record_reconciliation(
            db,
            order,
            "unknown",
            "pending broker order found; cancel/resolve it manually before retry",
            broker_ticket=str(pending[0].ticket),
            now=timestamp,
        )
        return LiveResolutionResult(
            order.id,
            None,
            "pending_unknown",
            "pending broker order blocks retry",
            broker_ticket=str(pending[0].ticket),
        )

    _record_reconciliation(
        db,
        order,
        "unknown",
        f"no broker fill found ({reason}); retry blocked",
        now=timestamp,
    )
    return LiveResolutionResult(order.id, None, "unknown", "no broker fill found; retry blocked")


def _trade_positions(broker: LiveBroker, trade: LiveTrade) -> list[PositionInfo]:
    positions = broker.positions(trade.symbol)
    if trade.position_ticket is not None:
        return [
            position for position in positions if str(position.ticket) == str(trade.position_ticket)
        ]
    return [
        position
        for position in positions
        if position.symbol == trade.symbol
        and int(position.magic) == int(trade.magic)
        and abs(position.volume - trade.volume) <= _VOLUME_EPS
        and position.type == _side_type(trade.side)
    ]


def _closing_deals(broker: LiveBroker, trade: LiveTrade) -> list[DealInfo]:
    started = _aware(trade.entry_time) - _HISTORY_LOOKBACK
    deals = broker.history_deals(started)
    closing = [
        deal
        for deal in deals
        if deal.symbol == trade.symbol
        and deal.type == 1
        and (
            trade.position_ticket is None or str(deal.position_ticket) == str(trade.position_ticket)
        )
    ]
    if trade.position_ticket is None:
        # Without a bound ticket, group by position and require one unambiguous
        # group whose total volume closes the trade.
        groups: dict[str, list[DealInfo]] = {}
        for deal in closing:
            groups.setdefault(str(deal.position_ticket), []).append(deal)
        if len(groups) == 1:
            position_ticket, group = next(iter(groups.items()))
            if all(str(deal.position_ticket) == position_ticket for deal in group):
                return group
        return []
    return closing


def _close_trade_from_deals(
    db,
    trade: LiveTrade,
    deals: list[DealInfo],
    *,
    now: datetime,
    bar_seconds: int | None,
) -> LiveResolutionResult:
    total_volume = sum(_volume(deal.volume) for deal in deals)
    if total_volume + _VOLUME_EPS < trade.volume:
        order = db.get(LiveOrder, trade.order_id)
        _record_reconciliation(
            db,
            order,
            "open_partial",
            "partial close detected; remaining volume needs manual/next reconciliation",
            now=now,
        )
        return LiveResolutionResult(
            trade.order_id,
            trade.id,
            "open_partial",
            "partial close detected",
        )

    last = max(deals, key=lambda deal: _aware(deal.time))
    gross = sum(float(deal.profit) for deal in deals)
    costs = sum(float(deal.commission) + float(deal.swap) for deal in deals)
    net = gross - costs
    exit_price = (
        sum(float(deal.price) * _volume(deal.volume) for deal in deals) / total_volume
        if total_volume > 0
        else float(last.price)
    )
    exit_time = max(_aware(deal.time) for deal in deals)
    elapsed = max(0.0, (exit_time - _aware(trade.entry_time)).total_seconds())
    trade.status = "closed"
    trade.exit_time = exit_time
    trade.exit_price = exit_price
    trade.gross_pnl = gross
    trade.costs = costs
    trade.net_pnl = net
    trade.bars_held = int(elapsed // bar_seconds) if bar_seconds else 0
    trade.position_ticket = trade.position_ticket or str(last.position_ticket)
    order = db.get(LiveOrder, trade.order_id)
    if order is not None:
        order.status = "closed"
    _record_reconciliation(
        db,
        order,
        "closed",
        "broker closing deal(s) bound",
        broker_ticket=order.broker_ticket if order is not None else "",
        deal_id=str(last.ticket),
        now=now,
    )
    return LiveResolutionResult(
        trade.order_id,
        trade.id,
        "closed",
        "broker closing deal(s) bound",
        order.broker_ticket if order is not None else None,
        str(last.ticket),
    )


def resolve_live_trade(
    db,
    *,
    trade_id: int,
    broker: LiveBroker,
    actor: str,
    reason: str,
    now: datetime | None = None,
    bar_seconds: int | None = None,
) -> LiveResolutionResult:
    """Reconcile one open trade against broker positions/history (never sends)."""
    timestamp = _aware(now or _now())
    trade = db.get(LiveTrade, trade_id)
    if trade is None:
        raise LiveResolutionError("trade_not_found", f"live trade {trade_id} not found")
    if trade.status == "closed":
        return LiveResolutionResult(
            trade.order_id,
            trade.id,
            "already_closed",
            "trade is already closed; no double close",
        )

    order = db.get(LiveOrder, trade.order_id)
    positions = _trade_positions(broker, trade)
    if len(positions) == 1:
        position = positions[0]
        if trade.position_ticket is None:
            trade.position_ticket = str(position.ticket)
        _record_reconciliation(
            db,
            order,
            "open",
            "broker position still open",
            broker_ticket=order.broker_ticket if order is not None else "",
            deal_id=trade.deal_id or "",
            now=timestamp,
        )
        return LiveResolutionResult(
            trade.order_id,
            trade.id,
            "open",
            "broker position still open",
            order.broker_ticket if order is not None else None,
            trade.deal_id,
        )
    if len(positions) > 1:
        _record_reconciliation(
            db,
            order,
            "ambiguous",
            f"{len(positions)} broker positions for this trade; manual resolution required",
            now=timestamp,
        )
        return LiveResolutionResult(
            trade.order_id,
            trade.id,
            "ambiguous",
            "multiple broker positions for this trade",
        )

    deals = _closing_deals(broker, trade)
    if deals:
        return _close_trade_from_deals(db, trade, deals, now=timestamp, bar_seconds=bar_seconds)

    _record_reconciliation(
        db,
        order,
        "open" if order is not None and order.status == "filled" else "unknown",
        f"no broker position or closing deal found ({reason}); remains open",
        broker_ticket=order.broker_ticket if order is not None else "",
        deal_id=trade.deal_id or "",
        now=timestamp,
    )
    return LiveResolutionResult(
        trade.order_id,
        trade.id,
        "open",
        "no broker position or closing deal; remains open",
        order.broker_ticket if order is not None else None,
        trade.deal_id,
    )


def resolve_live_orders(
    db,
    *,
    broker: LiveBroker,
    actor: str,
    reason: str,
    now: datetime | None = None,
    limit: int = 200,
) -> list[LiveResolutionResult]:
    orders = list(
        db.scalars(
            select(LiveOrder)
            .where(LiveOrder.status.in_(("unknown", "sent")))
            .order_by(LiveOrder.created_at)
            .limit(limit)
        )
    )
    results: list[LiveResolutionResult] = []
    for order in orders:
        try:
            results.append(
                resolve_live_order(
                    db,
                    order_id=order.id,
                    broker=broker,
                    actor=actor,
                    reason=reason,
                    now=now,
                )
            )
        except Exception as exc:  # keep the batch running; surface the error
            results.append(
                LiveResolutionResult(
                    order.id,
                    None,
                    "error",
                    f"{type(exc).__name__}: {exc}",
                )
            )
    return results


def resolve_open_live_trades(
    db,
    *,
    broker: LiveBroker,
    actor: str,
    reason: str,
    now: datetime | None = None,
    bar_seconds: int | None = None,
    limit: int = 200,
) -> list[LiveResolutionResult]:
    trades = list(
        db.scalars(
            select(LiveTrade)
            .where(LiveTrade.status == "open")
            .order_by(LiveTrade.entry_time)
            .limit(limit)
        )
    )
    results: list[LiveResolutionResult] = []
    for trade in trades:
        try:
            results.append(
                resolve_live_trade(
                    db,
                    trade_id=trade.id,
                    broker=broker,
                    actor=actor,
                    reason=reason,
                    now=now,
                    bar_seconds=bar_seconds,
                )
            )
        except Exception as exc:
            results.append(
                LiveResolutionResult(
                    trade.order_id,
                    trade.id,
                    "error",
                    f"{type(exc).__name__}: {exc}",
                )
            )
    return results


def resolve_live_state(
    db,
    *,
    broker: LiveBroker,
    actor: str,
    reason: str,
    now: datetime | None = None,
    bar_seconds: int | None = None,
) -> dict[str, Any]:
    """Resolve unknown/sent orders and open trades; read-only with respect to sends."""
    order_results = resolve_live_orders(db, broker=broker, actor=actor, reason=reason, now=now)
    trade_results = resolve_open_live_trades(
        db,
        broker=broker,
        actor=actor,
        reason=reason,
        now=now,
        bar_seconds=bar_seconds,
    )
    return {
        "orders": len(order_results),
        "trades": len(trade_results),
        "errors": sum(1 for item in order_results + trade_results if item.action == "error"),
        "details": order_results + trade_results,
    }
