"""Order construction and pre-trade validation for paper execution (P7-T4).

Validation is pure: it never writes. Paper execution records the resulting
order/trade; live execution must call the same gate before any broker call.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, time
from typing import Any, Literal

from app.models import SymbolSettings

Side = Literal["buy", "sell"]
ORDER_STATUSES = (
    "intent",
    "sent",
    "unknown",
    "filled",
    "rejected",
    "cancelled",
    "closed",
)


class InvalidSignalError(ValueError):
    pass


@dataclass(frozen=True)
class Signal:
    strategy_id: int
    symbol: str
    side: Side
    bar_time: datetime
    price: float
    stop_loss: float
    take_profit: float
    max_hold_seconds: int | None = None
    reason: str = ""


@dataclass(frozen=True)
class OrderRequest:
    strategy_id: int
    symbol: str
    side: Side
    order_type: str
    volume: float
    request_price: float
    limit_price: float | None
    stop_loss: float
    take_profit: float
    max_hold_seconds: int | None
    created_at: datetime


@dataclass(frozen=True)
class OrderResult:
    accepted: bool
    status: str
    request: OrderRequest | None
    reason: str | None
    code: str | None


def _utc(value: datetime) -> datetime:
    return value.astimezone(UTC) if value.tzinfo else value


def _session_ok(bar_time: datetime, settings: SymbolSettings) -> bool:
    local = _utc(bar_time)
    if local.weekday() not in settings.weekdays:
        return False
    current = local.time()
    start = time.fromisoformat(settings.session_start)
    end = time.fromisoformat(settings.session_end)
    if settings.session_overnight:
        return current >= start or current < end
    return start <= current < end


def validate_signal(
    signal: Signal,
    settings: SymbolSettings,
    sizing: Any,
) -> OrderResult:
    if signal.side not in {"buy", "sell"}:
        return OrderResult(False, "rejected", None, "side must be buy or sell", "invalid_side")
    if not settings.is_enabled:
        return OrderResult(False, "rejected", None, "symbol settings are disabled", "disabled")
    if not _session_ok(signal.bar_time, settings):
        return OrderResult(
            False,
            "rejected",
            None,
            f"bar_time {signal.bar_time.isoformat()} is outside the symbol session",
            "outside_session",
        )
    if signal.side == "sell" and not settings.allow_short:
        return OrderResult(
            False,
            "rejected",
            None,
            "short selling is disabled for this symbol",
            "short_disabled",
        )
    if not sizing.accepted:
        return OrderResult(
            False,
            "rejected",
            None,
            sizing.reason or "sizing rejected the order",
            sizing.code or "sizing_rejected",
        )
    return OrderResult(True, "intent", None, None, None)


def build_order_request(
    signal: Signal,
    settings: SymbolSettings,
    sizing: Any,
    now: datetime,
) -> OrderRequest:
    order_type = settings.order_type
    limit_price = signal.price if order_type in {"limit", "both"} else None
    max_hold = signal.max_hold_seconds or settings.max_hold_seconds
    return OrderRequest(
        strategy_id=signal.strategy_id,
        symbol=signal.symbol,
        side=signal.side,
        order_type=order_type,
        volume=sizing.volume,
        request_price=signal.price,
        limit_price=limit_price,
        stop_loss=signal.stop_loss,
        take_profit=signal.take_profit,
        max_hold_seconds=max_hold,
        created_at=now,
    )


def describe_settings(settings: SymbolSettings) -> dict[str, Any]:
    return {
        "is_enabled": settings.is_enabled,
        "fixed_volume": settings.fixed_volume,
        "risk_percent": settings.risk_percent,
        "order_type": settings.order_type,
        "session_start": settings.session_start,
        "session_end": settings.session_end,
        "session_overnight": settings.session_overnight,
        "weekdays": list(settings.weekdays),
        "allow_short": settings.allow_short,
    }