from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

try:
    import MetaTrader5 as mt5
except ImportError:  # pragma: no cover - Windows-only package
    mt5 = None  # type: ignore[assignment]

from app.adapters.mt5_client import (
    AccountInfo,
    OrderInfo,
    PositionInfo,
    Rate,
    SymbolInfo,
    TerminalInfo,
    Tick,
)
from app.core.config import get_settings

logger = logging.getLogger(__name__)

_TIMEFRAMES = (
    {
        "M1": mt5.TIMEFRAME_M1,
        "M5": mt5.TIMEFRAME_M5,
        "M15": mt5.TIMEFRAME_M15,
        "M30": mt5.TIMEFRAME_M30,
        "H1": mt5.TIMEFRAME_H1,
        "H4": mt5.TIMEFRAME_H4,
        "D1": mt5.TIMEFRAME_D1,
        "W1": mt5.TIMEFRAME_W1,
        "MN1": mt5.TIMEFRAME_MN1,
    }
    if mt5 is not None
    else {}
)


def _timeframe(value: str) -> int:
    try:
        return _TIMEFRAMES[value]
    except KeyError as exc:
        raise ValueError(f"unsupported MT5 timeframe: {value}") from exc


def _float(value: Any, default: float = 0.0) -> float:
    if value is None or value == "":
        return default
    return float(value)


def _int(value: Any, default: int = 0) -> int:
    if value is None or value == "":
        return default
    return int(value)


class MT5Real:
    def __init__(self) -> None:
        self._settings = get_settings()
        self._initialized = False
        self._error = ""

    def initialize(self) -> bool:
        if self._initialized:
            return True
        if mt5 is None:
            self._error = "MetaTrader5 package not available on this platform"
            return False
        try:
            if self._settings.mt5_login and self._settings.mt5_password:
                # Prefer an already logged-in terminal (no credentials). Only fall
                # back to explicit login when the no-arg connection is unavailable.
                ok = bool(mt5.initialize())
                if not ok:
                    ok = bool(
                        mt5.initialize(
                            self._settings.mt5_login,
                            self._settings.mt5_password,
                            self._settings.mt5_server or "",
                        )
                    )
            else:
                ok = bool(mt5.initialize())
        except Exception as exc:
            self._error = f"{type(exc).__name__}: {exc}"
            logger.exception("MT5 initialize failed")
            return False

        self._initialized = ok
        if not ok:
            # Some MT5 builds return -2 when a terminal is already attached. If the
            # terminal/account are readable, treat the connection as healthy.
            try:
                if mt5.terminal_info() is not None and mt5.account_info() is not None:
                    ok = True
                    self._error = ""
            except Exception:
                ok = False
        if not ok:
            self._error = self.last_error()
            logger.error("MT5 initialize failed: %s", self._error)
        return ok

    def shutdown(self) -> None:
        if not self._initialized:
            return
        try:
            mt5.shutdown()
        except Exception:
            logger.exception("MT5 shutdown failed")
        finally:
            self._initialized = False

    def last_error(self) -> str:
        if self._error:
            return self._error
        if mt5 is None:
            return "MetaTrader5 package not available on this platform"
        result = mt5.last_error()
        if isinstance(result, tuple) and len(result) >= 2:
            return f"{result[0]}: {result[1]}"
        return str(result)

    def account_info(self) -> AccountInfo | None:
        if not self._initialized:
            return None
        info = mt5.account_info()
        if info is None:
            return None
        return AccountInfo(
            login=int(getattr(info, "login", 0) or 0),
            server=str(getattr(info, "server", "")),
            company=str(getattr(info, "company", "")),
            currency=str(getattr(info, "currency", "")),
            balance=_float(getattr(info, "balance", 0.0)),
            equity=_float(getattr(info, "equity", 0.0)),
            margin=_float(getattr(info, "margin", 0.0)),
            free_margin=_float(getattr(info, "free_margin", 0.0)),
            leverage=_int(getattr(info, "leverage", 0)),
        )

    def terminal_info(self) -> TerminalInfo | None:
        if not self._initialized:
            return None
        info = mt5.terminal_info()
        if info is None:
            return None
        return TerminalInfo(
            terminal_path=str(getattr(info, "terminal_path", "")),
            data_path=str(getattr(info, "data_path", "")),
            login=_int(getattr(info, "login", 0)),
            server=str(getattr(info, "server", "")),
            company=str(getattr(info, "company", "")),
            account=_int(getattr(info, "account", 0)),
            connected=bool(getattr(info, "connected", False)),
            version=str(getattr(info, "version", "")),
            build=_int(getattr(info, "build", 0)),
        )

    def symbol_info(self, symbol: str) -> SymbolInfo | None:
        if not self._initialized:
            return None
        if not self.symbol_select(symbol):
            return None
        info = mt5.symbol_info(symbol)
        if info is None:
            return None
        trade_mode = _int(getattr(info, "trade_mode", 0))
        tradable = trade_mode in {1, 2, 4}
        return SymbolInfo(
            name=str(getattr(info, "name", symbol)),
            description=str(getattr(info, "description", "")),
            trade_mode=trade_mode,
            trade_enabled=tradable,
            order_enabled=tradable,
            session_trade=bool(getattr(info, "session_trade", True)),
            contract_size=_float(
                getattr(info, "trade_contract_size", getattr(info, "contract_size", 1.0)),
                1.0,
            ),
            volume_min=_float(getattr(info, "volume_min", 0.0)),
            volume_max=_float(getattr(info, "volume_max", 0.0)),
            volume_step=_float(getattr(info, "volume_step", 0.0)),
            digits=_int(getattr(info, "digits", 0)),
            point=_float(getattr(info, "point", 0.0)),
        )

    def symbol_select(self, symbol: str) -> bool:
        if not self._initialized:
            return False
        return bool(mt5.symbol_select(symbol, True))

    def copy_rates_range(
        self, symbol: str, timeframe: str, start: datetime, end: datetime
    ) -> list[Rate]:
        if not self._initialized:
            return []
        if start > end:
            return []
        rates = mt5.copy_rates_range(symbol, _timeframe(timeframe), start, end)
        if rates is None or len(rates) == 0:
            return []
        result: list[Rate] = []
        for row in rates:
            result.append(
                Rate(
                    time=datetime.fromtimestamp(
                        float(row[0]),
                    ),
                    open=float(row[1]),
                    high=float(row[2]),
                    low=float(row[3]),
                    close=float(row[4]),
                    tick_volume=int(row[5]),
                    real_volume=int(row[6]) if len(row) > 6 else 0,
                )
            )
        return result

    def copy_ticks_range(
        self, symbol: str, start: datetime, end: datetime
    ) -> list[Tick]:
        if not self._initialized or start > end:
            return []
        ticks = mt5.copy_ticks_range(symbol, start, end, mt5.COPY_TICKS_INFO)
        if ticks is None or len(ticks) == 0:
            return []
        result: list[Tick] = []
        for tick in ticks:
            result.append(
                Tick(
                    time=datetime.fromtimestamp(int(tick[0])),
                    bid=float(tick[1] or 0.0),
                    ask=float(tick[2] or 0.0),
                    last=float(tick[3] or 0.0),
                    volume=int(tick[4] or 0),
                )
            )
        return result

    def orders_get(self, symbol: str | None = None) -> list[OrderInfo]:
        if not self._initialized:
            return []
        orders = mt5.orders_get() or []
        result: list[OrderInfo] = []
        for order in orders:
            order_symbol = str(getattr(order, "symbol", ""))
            if symbol is not None and order_symbol != symbol:
                continue
            result.append(
                OrderInfo(
                    ticket=_int(getattr(order, "ticket", 0)),
                    symbol=order_symbol,
                    type=_int(getattr(order, "type", 0)),
                    volume=_float(getattr(order, "volume", 0.0)),
                    price=_float(getattr(order, "price_open", getattr(order, "price", 0.0))),
                    comment=str(getattr(order, "comment", "")),
                )
            )
        return result

    def positions_get(self, symbol: str | None = None) -> list[PositionInfo]:
        if not self._initialized:
            return []
        positions = mt5.positions_get() or []
        result: list[PositionInfo] = []
        for position in positions:
            position_symbol = str(getattr(position, "symbol", ""))
            if symbol is not None and position_symbol != symbol:
                continue
            result.append(
                PositionInfo(
                    ticket=_int(getattr(position, "ticket", 0)),
                    symbol=position_symbol,
                    type=_int(getattr(position, "type", 0)),
                    volume=_float(getattr(position, "volume", 0.0)),
                    open_price=_float(
                        getattr(position, "price_open", getattr(position, "open_price", 0.0))
                    ),
                    current_price=_float(
                        getattr(
                            position,
                            "price_current",
                            getattr(position, "current_price", 0.0),
                        )
                    ),
                    profit=_float(getattr(position, "profit", 0.0)),
                    swap=_float(getattr(position, "swap", 0.0)),
                    commission=_float(getattr(position, "commission", 0.0)),
                    magic=_int(getattr(position, "magic", 0)),
                    comment=str(getattr(position, "comment", "")),
                )
            )
        return result
