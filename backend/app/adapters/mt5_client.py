from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


@dataclass(frozen=True)
class SymbolInfo:
    name: str
    description: str = ""
    trade_mode: int = 0
    trade_enabled: bool = True
    order_enabled: bool = True
    session_trade: bool = True
    contract_size: float = 1.0
    volume_min: float = 0.0
    volume_max: float = 0.0
    volume_step: float = 0.0
    digits: int = 0
    point: float = 0.0


@dataclass(frozen=True)
class AccountInfo:
    login: int
    server: str
    company: str
    currency: str
    balance: float
    equity: float
    margin: float
    free_margin: float
    leverage: int


@dataclass(frozen=True)
class TerminalInfo:
    terminal_path: str
    data_path: str
    login: int
    server: str
    company: str
    account: int
    connected: bool
    version: str
    build: int


@dataclass(frozen=True)
class Rate:
    time: datetime
    open: float
    high: float
    low: float
    close: float
    tick_volume: int
    real_volume: int = 0


@dataclass(frozen=True)
class Tick:
    """One market tick; ``time`` is the naive broker/server clock."""

    time: datetime
    bid: float
    ask: float
    last: float
    volume: int


@dataclass(frozen=True)
class OrderInfo:
    ticket: int
    symbol: str
    type: int
    volume: float
    price: float
    comment: str = ""


@dataclass(frozen=True)
class PositionInfo:
    ticket: int
    symbol: str
    type: int
    volume: float
    open_price: float
    current_price: float
    profit: float
    swap: float = 0.0
    commission: float = 0.0
    magic: int = 0
    comment: str = ""


@dataclass(frozen=True)
class OrderResult:
    retcode: int
    order: int | None = None
    deal: int | None = None
    volume: float = 0.0
    price: float = 0.0
    comment: str = ""


@dataclass(frozen=True)
class DealInfo:
    ticket: int
    order_ticket: int
    position_ticket: int
    symbol: str
    type: int
    volume: float
    price: float
    profit: float
    commission: float
    swap: float
    time: datetime


class MT5Client(Protocol):
    def initialize(self) -> bool:
        ...

    def shutdown(self) -> None:
        ...

    def account_info(self) -> AccountInfo | None:
        ...

    def symbol_info(self, symbol: str) -> SymbolInfo | None:
        ...

    def copy_rates_range(
        self, symbol: str, timeframe: str, start: datetime, end: datetime
    ) -> list[Rate]:
        ...

    def copy_ticks_range(
        self, symbol: str, start: datetime, end: datetime
    ) -> list[Tick]:
        ...

    def orders_get(self, symbol: str | None = None) -> list[OrderInfo]:
        ...

    def positions_get(self, symbol: str | None = None) -> list[PositionInfo]:
        ...

    def terminal_info(self) -> TerminalInfo | None:
        ...

    def symbol_select(self, symbol: str) -> bool:
        ...

    def last_error(self) -> str:
        ...