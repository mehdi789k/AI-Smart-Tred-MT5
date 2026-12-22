"""Real MT5 order adapter (demo/live execution).

The adapter owns only the broker boundary: request building, RETCODE mapping,
ticket/deal extraction and closes. The execution service owns gates,
idempotency, persistence and reconciliation. Market execution only in this
phase; limit/pending orders are rejected explicitly.
"""

from __future__ import annotations

import hashlib
import math
from datetime import UTC, datetime
from typing import Any

try:
    import MetaTrader5 as mt5
except ImportError:  # pragma: no cover - Windows-only package
    mt5 = None  # type: ignore[assignment]

from app.adapters.mt5_client import AccountInfo, DealInfo, OrderInfo, PositionInfo, SymbolInfo
from app.adapters.mt5_real import MT5Real
from app.execution.live_broker import (
    LiveCheckResult,
    LiveOrderRequest,
    LiveSendResult,
    retcode_code,
)

_DONE = int(getattr(mt5, "TRADE_RETCODE_DONE", 10009)) if mt5 is not None else 10009
_DONE_PARTIAL = (
    int(getattr(mt5, "TRADE_RETCODE_DONE_PARTIAL", 10010)) if mt5 is not None else 10010
)


def _trade_request(
    *,
    action: int,
    magic: int,
    order: int,
    symbol: str,
    volume: float,
    price: float,
    sl: float | None,
    tp: float | None,
    deviation: int,
    type_: int,
    type_filling: int,
    type_time: int,
    expiration: int,
    comment: str,
    position: int,
    position_by: int,
) -> Any:
    # This MT5 build exposes TradeRequest as a positional structseq.
    return mt5.TradeRequest(
        (
            int(action),
            int(magic),
            int(order),
            symbol,
            float(volume),
            float(price),
            0.0,
            0.0 if sl is None else float(sl),
            0.0 if tp is None else float(tp),
            int(deviation),
            int(type_),
            int(type_filling),
            int(type_time),
            int(expiration),
            (comment or "")[:31],
            int(position),
            int(position_by),
        )
    )


def _opt_int(value: Any) -> int | None:
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _opt_float(value: Any) -> float:
    try:
        return float(value or 0.0)
    except (TypeError, ValueError):
        return 0.0


class MT5Live(MT5Real):
    def symbol(self, symbol: str) -> SymbolInfo | None:
        return self.symbol_info(symbol)

    def account(self) -> AccountInfo | None:
        return self.account_info()

    def positions(self, symbol: str | None = None) -> list[PositionInfo]:
        return self.positions_get(symbol)

    def orders(self, symbol: str | None = None) -> list[OrderInfo]:
        return self.orders_get(symbol)

    def connection_fingerprint(self) -> str:
        if not self._initialized:
            return ""
        account = self.account_info()
        terminal = self.terminal_info()
        if account is None or terminal is None:
            return ""
        raw = f"{terminal.terminal_path}|{account.login}|{account.server}|{terminal.server}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def _filling_mode(self, symbol: str) -> int | None:
        info = mt5.symbol_info(symbol)
        if info is None:
            return None
        mode = int(getattr(info, "filling_mode", 0) or 0)
        if mode & 1:
            return int(mt5.ORDER_FILLING_FOK)
        if mode & 2:
            return int(mt5.ORDER_FILLING_IOC)
        if mode & 4:
            return int(mt5.ORDER_FILLING_RETURN)
        return None

    def _build_request(self, request: LiveOrderRequest) -> tuple[Any | None, str | None]:
        if request.order_type != "market":
            return None, "pending_not_supported"
        symbol_info = self.symbol(request.symbol)
        if symbol_info is None:
            # Symbols in the terminal's history are not always in Market Watch;
            # order_check/order_send fail with -2 until they are selected.
            if not mt5.symbol_select(request.symbol, True):
                return None, "symbol_not_found"
            symbol_info = self.symbol(request.symbol)
        if symbol_info is None:
            return None, "symbol_not_found"
        if request.volume <= 0:
            return None, "invalid_volume"
        if symbol_info.volume_min > 0 and request.volume < symbol_info.volume_min:
            return None, "invalid_volume"
        if symbol_info.volume_max > 0 and request.volume > symbol_info.volume_max:
            return None, "invalid_volume"
        if symbol_info.volume_step > 0:
            steps = request.volume / symbol_info.volume_step
            if not math.isclose(steps, round(steps), rel_tol=0, abs_tol=1e-9):
                return None, "invalid_volume"
        tick = mt5.symbol_info_tick(request.symbol)
        if tick is None:
            return None, "no_tick"
        price = float(tick.ask if request.side == "buy" else tick.bid)
        if price <= 0:
            return None, "no_tick"
        filling = self._filling_mode(request.symbol)
        if filling is None:
            return None, "no_filling_mode"
        trade_request = _trade_request(
            action=mt5.TRADE_ACTION_DEAL,
            magic=request.magic,
            order=0,
            symbol=request.symbol,
            volume=request.volume,
            price=price,
            sl=request.stop_loss,
            tp=request.take_profit,
            deviation=request.deviation_points,
            type_=mt5.ORDER_TYPE_BUY if request.side == "buy" else mt5.ORDER_TYPE_SELL,
            type_filling=filling,
            type_time=mt5.ORDER_TIME_GTC,
            expiration=0,
            comment=request.comment,
            position=0,
            position_by=0,
        )
        return trade_request, None

    def check(self, request: LiveOrderRequest) -> LiveCheckResult:
        trade_request, error = self._build_request(request)
        if error is not None or trade_request is None:
            return LiveCheckResult(
                accepted=False,
                retcode=-1,
                code=error or "invalid_request",
                message=error or "invalid_request",
            )
        result = mt5.order_check(trade_request)
        if result is None:
            return LiveCheckResult(
                accepted=False,
                retcode=-1,
                code="order_check_none",
                message="order_check returned None: " + self.last_error(),
            )
        retcode = int(result[0])
        return LiveCheckResult(
            accepted=retcode == _DONE,
            retcode=retcode,
            code=retcode_code(retcode),
            message=str(result[4] or ""),
            volume=_opt_float(result[2]),
            price=_opt_float(result[3]),
        )

    @staticmethod
    def _map_result(result: Any) -> LiveSendResult:
        retcode = int(getattr(result, "retcode", -1))
        accepted = retcode in {_DONE, _DONE_PARTIAL}
        return LiveSendResult(
            accepted=accepted,
            retcode=retcode,
            order_ticket=_opt_int(getattr(result, "order", None)),
            deal_ticket=_opt_int(getattr(result, "deal", None)),
            volume=_opt_float(getattr(result, "volume", None)),
            price=_opt_float(getattr(result, "price", None)),
            code=retcode_code(retcode),
            message=str(getattr(result, "comment", "") or ""),
        )

    def send(self, request: LiveOrderRequest) -> LiveSendResult:
        trade_request, error = self._build_request(request)
        if error is not None or trade_request is None:
            return LiveSendResult(
                False,
                -1,
                None,
                None,
                0.0,
                0.0,
                error or "invalid_request",
                error or "invalid_request",
            )
        return self._map_result(mt5.order_send(trade_request))

    def close(self, ticket: int, volume: float) -> LiveSendResult:
        # This MT5 build has no order_close(); close the position with a DEAL
        # request that names the position ticket, then verify by reconciliation.
        position = next((item for item in self.positions() if item.ticket == int(ticket)), None)
        if position is None:
            return LiveSendResult(
                False,
                -1,
                None,
                None,
                0.0,
                0.0,
                "position_not_found",
                "position not found",
            )
        tick = mt5.symbol_info_tick(position.symbol)
        if tick is None:
            return LiveSendResult(False, -1, None, None, 0.0, 0.0, "no_tick", "no tick")
        close_type = (
            mt5.ORDER_TYPE_SELL if position.type == mt5.POSITION_TYPE_BUY else mt5.ORDER_TYPE_BUY
        )
        price = float(tick.bid if close_type == mt5.ORDER_TYPE_SELL else tick.ask)
        filling = self._filling_mode(position.symbol)
        if filling is None:
            return LiveSendResult(
                False,
                -1,
                None,
                None,
                0.0,
                0.0,
                "no_filling_mode",
                "no filling mode",
            )
        trade_request = _trade_request(
            action=mt5.TRADE_ACTION_DEAL,
            magic=0,
            order=0,
            symbol=position.symbol,
            volume=float(volume),
            price=price,
            sl=None,
            tp=None,
            deviation=20,
            type_=close_type,
            type_filling=filling,
            type_time=mt5.ORDER_TIME_GTC,
            expiration=0,
            comment="CLOSE",
            position=int(ticket),
            position_by=0,
        )
        return self._map_result(mt5.order_send(trade_request))

    def history_deals(self, start: datetime) -> list[DealInfo]:
        if not self._initialized:
            return []
        rows = mt5.history_deals_get(start, datetime.now(UTC)) or []
        deals: list[DealInfo] = []
        for row in rows:
            deals.append(
                DealInfo(
                    ticket=_opt_int(getattr(row, "ticket", None)) or 0,
                    order_ticket=_opt_int(getattr(row, "order", None)) or 0,
                    position_ticket=_opt_int(getattr(row, "position", None)) or 0,
                    symbol=str(getattr(row, "symbol", "")),
                    type=int(getattr(row, "type", 0) or 0),
                    volume=_opt_float(getattr(row, "volume", None)),
                    price=_opt_float(getattr(row, "price", None)),
                    profit=_opt_float(getattr(row, "profit", None)),
                    commission=_opt_float(getattr(row, "commission", None)),
                    swap=_opt_float(getattr(row, "swap", None)),
                    time=datetime.fromtimestamp(float(getattr(row, "time", 0) or 0), tz=UTC),
                )
            )
        return deals
