"""Hermetic fake MT5Live broker for execution tests."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime

from app.adapters.mt5_client import AccountInfo, DealInfo, OrderInfo, PositionInfo, SymbolInfo
from app.execution.live_broker import (
    LiveCheckResult,
    LiveOrderRequest,
    LiveSendResult,
)


class FakeLiveBroker:
    def __init__(
        self,
        *,
        check_accepted: bool = True,
        send_result: LiveSendResult | None = None,
        send_exception: Exception | None = None,
        echo_request: bool = False,
        equity: float = 10_000.0,
        positions: list[PositionInfo] | None = None,
        deals: list[DealInfo] | None = None,
        orders: list[OrderInfo] | None = None,
    ) -> None:
        self.checks: list[LiveOrderRequest] = []
        self.sends: list[LiveOrderRequest] = []
        self.close_calls: list[tuple[int, float]] = []
        self.history_calls: list[object] = []
        self.check_result = LiveCheckResult(
            accepted=check_accepted,
            retcode=10009 if check_accepted else 10006,
            code="ok" if check_accepted else "rejected",
            message="ok" if check_accepted else "rejected",
        )
        self.send_result = send_result or LiveSendResult(
            accepted=True,
            retcode=10009,
            order_ticket=5001,
            deal_ticket=6001,
            volume=0.01,
            price=1.10,
            code="ok",
            message="ok",
        )
        self.send_exception = send_exception
        self.echo_request = echo_request
        self.equity = equity
        self._positions = list(positions or [])
        self._deals = list(deals or [])
        self._orders = list(orders or [])
        self._next_position_ticket = 7001
        self._next_close_ticket = 8001

    def connection_fingerprint(self) -> str:
        return "fake-fingerprint"

    def account(self) -> AccountInfo:
        return AccountInfo(
            login=91570948,
            server="SRV-1",
            company="Fake Broker",
            currency="USD",
            balance=self.equity,
            equity=self.equity,
            margin=0.0,
            free_margin=self.equity,
            leverage=100,
        )

    def symbol(self, symbol: str) -> SymbolInfo:
        return SymbolInfo(
            name=symbol,
            contract_size=100_000.0,
            volume_min=0.01,
            volume_max=100.0,
            volume_step=0.01,
            digits=2,
            point=0.01,
        )

    def positions(self, symbol: str | None = None) -> list[PositionInfo]:
        if symbol is None:
            return list(self._positions)
        return [position for position in self._positions if position.symbol == symbol]

    def mark(self, price: float) -> None:
        for index, position in enumerate(self._positions):
            self._positions[index] = replace(position, current_price=float(price))

    def orders(self, symbol: str | None = None) -> list:
        if symbol is None:
            return list(self._orders)
        return [order for order in self._orders if order.symbol == symbol]

    def history_deals(self, start: datetime) -> list:
        self.history_calls.append(start)
        return [deal for deal in self._deals if deal.time >= start]

    def check(self, request: LiveOrderRequest) -> LiveCheckResult:
        self.checks.append(request)
        return self.check_result

    def send(self, request: LiveOrderRequest) -> LiveSendResult:
        self.sends.append(request)
        if self.send_exception is not None:
            raise self.send_exception
        result = self.send_result
        if result.accepted and self.echo_request:
            result = LiveSendResult(
                accepted=True,
                retcode=result.retcode,
                order_ticket=result.order_ticket,
                deal_ticket=result.deal_ticket,
                volume=request.volume,
                price=request.request_price,
                code=result.code,
                message=result.message,
            )
        if result.accepted:
            self._positions.append(
                PositionInfo(
                    ticket=self._next_position_ticket,
                    symbol=request.symbol,
                    type=0 if request.side == "buy" else 1,
                    volume=request.volume,
                    open_price=result.price or request.request_price,
                    current_price=result.price or request.request_price,
                    profit=0.0,
                    magic=request.magic,
                    comment=request.comment,
                )
            )
            self._next_position_ticket += 1
        return result

    def close(self, ticket: int, volume: float) -> LiveSendResult:
        self.close_calls.append((ticket, volume))
        for index, position in enumerate(self._positions):
            if position.ticket == ticket and abs(position.volume - volume) < 1e-12:
                self._positions.pop(index)
                return LiveSendResult(
                    accepted=True,
                    retcode=10009,
                    order_ticket=self._next_close_ticket,
                    deal_ticket=self._next_close_ticket + 1,
                    volume=volume,
                    price=position.current_price,
                    code="ok",
                    message="ok",
                )
        self._next_close_ticket += 2
        return LiveSendResult(
            accepted=False,
            retcode=10038,
            order_ticket=None,
            deal_ticket=None,
            volume=volume,
            price=0.0,
            code="position_closed",
            message="position is not open",
        )
