"""Live broker port and result types for demo execution.

The port is deliberately small: the worker owns strategy/sizing/state, the
adapter owns MT5-specific request/response mapping, and the execution service
owns gates/idempotency/persistence. Nothing here writes to the database.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from app.adapters.mt5_client import AccountInfo, DealInfo, OrderInfo, PositionInfo, SymbolInfo
from app.execution.orders import Side

RETCODE_CODES = {
    10009: "ok",
    10010: "partial",
    10004: "requote",
    10006: "rejected",
    10007: "off_price",
    10008: "buy_without_sell",
    10011: "timeout",
    10012: "invalid",
    10013: "invalid_request",
    10014: "invalid_volume",
    10015: "invalid_price",
    10016: "invalid_stops",
    10017: "trade_disabled",
    10018: "market_closed",
    10019: "no_money",
    10020: "price_changed",
    10021: "price_off",
    10022: "invalid_order",
    10023: "invalid_trade_request",
    10024: "buy_only",
    10025: "long_only",
    10026: "short_only",
    10027: "disables_at",
    10028: "fifo_close",
    10029: "close_only",
    10030: "invalid_fill",
    10031: "connection",
    10033: "limit_orders",
    10034: "limit_volume",
    10035: "invalid_order",
    10036: "limit_positions",
    10037: "reject_cancel",
    10038: "position_closed",
    10039: "invalid_close_volume",
    10040: "close_order_exist",
    10041: "limit_positions",
    10042: "reject_cancel",
    10043: "long_only",
    10044: "short_only",
    10045: "close_only",
    10046: "fifo_close",
    10047: "hedge_prohibited",
    10048: "freeze",
    10049: "invalid",
}


def retcode_code(retcode: int) -> str:
    return RETCODE_CODES.get(int(retcode), f"retcode_{int(retcode)}")


@dataclass(frozen=True)
class LiveOrderRequest:
    strategy_id: int
    symbol: str
    side: Side
    order_type: str
    volume: float
    request_price: float
    stop_loss: float | None
    take_profit: float | None
    magic: int
    comment: str
    deviation_points: int = 20


@dataclass(frozen=True)
class LiveCheckResult:
    accepted: bool
    retcode: int
    code: str
    message: str
    volume: float = 0.0
    price: float = 0.0


@dataclass(frozen=True)
class LiveSendResult:
    accepted: bool
    retcode: int
    order_ticket: int | None
    deal_ticket: int | None
    volume: float
    price: float
    code: str
    message: str


class LiveBroker(Protocol):
    def connection_fingerprint(self) -> str: ...

    def account(self) -> AccountInfo | None: ...

    def symbol(self, symbol: str) -> SymbolInfo | None: ...

    def positions(self, symbol: str | None = None) -> list[PositionInfo]: ...

    def orders(self, symbol: str | None = None) -> list[OrderInfo]: ...

    def history_deals(self, start: datetime) -> list[DealInfo]: ...

    def check(self, request: LiveOrderRequest) -> LiveCheckResult: ...

    def send(self, request: LiveOrderRequest) -> LiveSendResult: ...

    def close(self, ticket: int, volume: float) -> LiveSendResult: ...
