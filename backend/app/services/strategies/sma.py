from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.services.backtest.engine import BacktestBar
from app.services.strategies.base import BaseStrategy
from app.services.strategies.registry import registry


def _sma(values: list[float], period: int) -> list[float | None]:
    output: list[float | None] = [None] * len(values)
    if period <= 0 or len(values) < period:
        return output
    output[period - 1] = sum(values[:period]) / period
    for index in range(period, len(values)):
        previous = output[index - 1]
        if previous is None:
            continue
        output[index] = previous + (values[index] - values[index - period]) / period
    return output


@registry.register
class SmaCross(BaseStrategy):
    name = "SMA Cross"
    kind = "sma"

    @classmethod
    def default_params(cls) -> dict[str, Any]:
        return {"fast": 5, "slow": 10, "allow_short": True}

    @classmethod
    def validate_params(cls, params: Mapping[str, Any]) -> None:
        super().validate_params(params)
        fast = params["fast"]
        slow = params["slow"]
        allow_short = params["allow_short"]
        if not isinstance(fast, int) or not isinstance(slow, int):
            raise ValueError("fast/slow must be integers")
        if fast <= 0 or slow <= fast:
            raise ValueError("fast must be positive and slower than slow")
        if not isinstance(allow_short, bool):
            raise ValueError("allow_short must be a boolean")

    @classmethod
    def warmup_bars(cls, params: Mapping[str, Any]) -> int:
        return int(params["slow"]) - 1

    @classmethod
    def generate_signals(
        cls,
        bars: Sequence[BacktestBar],
        params: Mapping[str, Any],
    ) -> list[str]:
        cls.validate_params(params)
        closes = [bar.close for bar in bars]
        fast = _sma(closes, int(params["fast"]))
        slow = _sma(closes, int(params["slow"]))
        signals = ["none"] * len(bars)

        for index in range(len(bars)):
            fast_value = fast[index]
            slow_value = slow[index]
            if fast_value is None or slow_value is None:
                continue
            if fast_value > slow_value:
                signals[index] = "buy"
            elif fast_value < slow_value and params["allow_short"]:
                signals[index] = "sell"

        return signals