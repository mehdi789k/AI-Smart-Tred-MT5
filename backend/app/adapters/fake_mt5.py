from __future__ import annotations

from datetime import datetime

from app.adapters.mt5_client import (
    AccountInfo,
    OrderInfo,
    PositionInfo,
    Rate,
    SymbolInfo,
    TerminalInfo,
    Tick,
)


class FakeMT5:
    def __init__(self) -> None:
        self._account = AccountInfo(
            login=123456,
            server="Fake-Demo-Server",
            company="Fake Brokerage",
            currency="USD",
            balance=10000.0,
            equity=10000.0,
            margin=0.0,
            free_margin=10000.0,
            leverage=100,
        )
        self._symbols = {
            "EURUSD": SymbolInfo(
                name="EURUSD",
                description="Fake Euro/US Dollar",
                trade_mode=4,
                contract_size=100000.0,
                volume_min=0.01,
                volume_max=100.0,
                volume_step=0.01,
                digits=5,
                point=0.00001,
            ),
            "XAUUSD": SymbolInfo(
                name="XAUUSD",
                description="Fake Gold Spot",
                trade_mode=4,
                contract_size=100.0,
                volume_min=0.01,
                volume_max=100.0,
                volume_step=0.01,
                digits=2,
                point=0.01,
            ),
        }
        self._rates: dict[tuple[str, str], list[Rate]] = {
            ("EURUSD", "M1"): [
                Rate(
                    time=datetime(
                        2026,
                        1,
                        1,
                        0,
                        0,
                    ),
                    open=1.1000,
                    high=1.1010,
                    low=1.0990,
                    close=1.1005,
                    tick_volume=12,
                ),
                Rate(
                    time=datetime(
                        2026,
                        1,
                        1,
                        0,
                        1,
                    ),
                    open=1.1005,
                    high=1.1020,
                    low=1.1000,
                    close=1.1015,
                    tick_volume=20,
                ),
                Rate(
                    time=datetime(
                        2026,
                        1,
                        1,
                        0,
                        2,
                    ),
                    open=1.1015,
                    high=1.1025,
                    low=1.1010,
                    close=1.1020,
                    tick_volume=15,
                ),
            ],
            ("EURUSD", "H1"): [
                Rate(
                    time=datetime(
                        2025,
                        12,
                        31,
                        20,
                        0,
                    ),
                    open=1.0990,
                    high=1.1010,
                    low=1.0980,
                    close=1.1000,
                    tick_volume=100,
                ),
                Rate(
                    time=datetime(
                        2025,
                        12,
                        31,
                        21,
                        0,
                    ),
                    open=1.1000,
                    high=1.1030,
                    low=1.0995,
                    close=1.1020,
                    tick_volume=120,
                ),
            ],
            ("XAUUSD", "M1"): [
                Rate(
                    time=datetime(
                        2026,
                        1,
                        1,
                        0,
                        0,
                    ),
                    open=2000.00,
                    high=2010.00,
                    low=1990.00,
                    close=2005.00,
                    tick_volume=7,
                ),
                Rate(
                    time=datetime(
                        2026,
                        1,
                        1,
                        0,
                        1,
                    ),
                    open=2005.00,
                    high=2015.00,
                    low=2002.00,
                    close=2012.00,
                    tick_volume=9,
                ),
            ],
        }
        self._orders = [
            OrderInfo(
                ticket=100,
                symbol="EURUSD",
                type=0,
                volume=0.10,
                price=1.1000,
                comment="fake order",
            )
        ]
        self._positions = [
            PositionInfo(
                ticket=1,
                symbol="EURUSD",
                type=0,
                volume=0.10,
                open_price=1.1000,
                current_price=1.1015,
                profit=1.50,
            )
        ]
        self._initialized = False
        self._terminal = TerminalInfo(
            terminal_path=r"C:\Program Files\MetaTrader 5\terminal64.exe",
            data_path=r"C:\fake\terminal",
            login=123456,
            server="Fake-Demo-Server",
            company="Fake Brokerage",
            account=123456,
            connected=True,
            version="Fake",
            build=0,
        )

    def initialize(self) -> bool:
        self._initialized = True
        return True

    def shutdown(self) -> None:
        self._initialized = False

    def account_info(self) -> AccountInfo | None:
        return self._account if self._initialized else None

    def symbol_info(self, symbol: str) -> SymbolInfo | None:
        for candidate in self._symbols.values():
            if candidate.name.upper() == symbol.upper():
                return candidate
        return None

    def copy_rates_range(
        self, symbol: str, timeframe: str, start: datetime, end: datetime
    ) -> list[Rate]:
        if start > end:
            return []
        rates = self._rates.get((symbol, timeframe), [])
        return sorted(
            (rate for rate in rates if start <= rate.time <= end),
            key=lambda rate: rate.time,
        )

    def copy_ticks_range(
        self, symbol: str, start: datetime, end: datetime
    ) -> list[Tick]:
        return []

    def orders_get(self, symbol: str | None = None) -> list[OrderInfo]:
        return [order for order in self._orders if symbol is None or order.symbol == symbol]

    def positions_get(self, symbol: str | None = None) -> list[PositionInfo]:
        return [
            position for position in self._positions if symbol is None or position.symbol == symbol
        ]

    def terminal_info(self) -> TerminalInfo | None:
        return self._terminal if self._initialized else None

    def symbol_select(self, symbol: str) -> bool:
        return self.symbol_info(symbol) is not None

    def last_error(self) -> str:
        return ""
