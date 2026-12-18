"""Hermetic fake MT5Live broker for execution tests."""

from __future__ import annotations

from datetime import datetime

from app.adapters.mt5_client import AccountInfo, SymbolInfo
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
    ) -> None:
        self.checks: list[LiveOrderRequest] = []
        self.sends: list[LiveOrderRequest] = []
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

    def connection_fingerprint(self) -> str:
        return "fake-fingerprint"

    def account(self) -> AccountInfo:
        return AccountInfo(
            login=91570948,
            server="SRV-1",
            company="Fake Broker",
            currency="USD",
            balance=1000.0,
            equity=1000.0,
            margin=0.0,
            free_margin=1000.0,
            leverage=100,
        )

    def symbol(self, symbol: str) -> SymbolInfo:
        return SymbolInfo(
            name=symbol,
            contract_size=100.0,
            volume_min=0.01,
            volume_max=100.0,
            volume_step=0.01,
            digits=2,
            point=0.01,
        )

    def positions(self, symbol: str | None = None) -> list:
        return []

    def orders(self, symbol: str | None = None) -> list:
        return []

    def history_deals(self, start: datetime) -> list:
        return []

    def check(self, request: LiveOrderRequest) -> LiveCheckResult:
        self.checks.append(request)
        return self.check_result

    def send(self, request: LiveOrderRequest) -> LiveSendResult:
        self.sends.append(request)
        if self.send_exception is not None:
            raise self.send_exception
        return self.send_result

    def close(self, ticket: int, volume: float) -> LiveSendResult:
        raise NotImplementedError("close is not exercised by execution tests")
