"""Built-in strategy registry and strategy implementations."""

from app.services.strategies.base import BaseStrategy
from app.services.strategies.donchian import DonchianBreakout
from app.services.strategies.macd import MacdCross
from app.services.strategies.registry import registry
from app.services.strategies.rsi import RsiReversion
from app.services.strategies.sma import SmaCross

__all__ = [
    "BaseStrategy",
    "registry",
    "SmaCross",
    "RsiReversion",
    "MacdCross",
    "DonchianBreakout",
]