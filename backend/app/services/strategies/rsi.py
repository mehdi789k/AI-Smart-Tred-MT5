from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.services.backtest.engine import BacktestBar
from app.services.strategies.base import BaseStrategy
from app.services.strategies.registry import registry


def _rsi(closes: list[float], period: int) -> list[float | None]:
    output: list[float | None] = [None] * len(closes)
    if period <= 0 or len(closes) <= period:
        return output

    gains: list[float] = []
    losses: list[float] = []
    for index in range(1, len(closes)):
        delta = closes[index] - closes[index - 1]
        gains.append(max(delta, 0.0))
        losses.append(max(-delta, 0.0))

    average_gain = sum(gains[-period:]) / period
    average_loss = sum(losses[-period:]) / period

    def value(gain: float, loss: float) -> float:
        if loss == 0:
            return 100.0
        return 100.0 - (100.0 / (1.0 + gain / loss))

    output[period] = value(average_gain, average_loss)
    for index in range(period + 1, len(closes)):
        delta = closes[index] - closes[index - 1]
        gain = max(delta, 0.0)
        loss = max(-delta, 0.0)
        average_gain = (average_gain * (period - 1) + gain) / period
        average_loss = (average_loss * (period - 1) + loss) / period
        output[index] = value(average_gain, average_loss)

    return output


@registry.register
class RsiReversion(BaseStrategy):
    name = "RSI Mean Reversion"
    kind = "rsi"

    @classmethod
    def default_params(cls) -> dict[str, Any]:
        return {"period": 14, "entry": 30.0, "exit": 70.0, "allow_short": True}

    @classmethod
    def validate_params(cls, params: Mapping[str, Any]) -> None:
        super().validate_params(params)
        period = params["period"]
        entry = params["entry"]
        exit_ = params["exit"]
        allow_short = params["allow_short"]
        if not isinstance(period, int) or period <= 0:
            raise ValueError("period must be a positive integer")
        if not isinstance(entry, (int, float)) or not isinstance(exit_, (int, float)):
            raise ValueError("entry/exit must be numeric")
        if not 0 < entry < exit_ < 100:
            raise ValueError("entry/exit must satisfy 0 < entry < exit < 100")
        if not isinstance(allow_short, bool):
            raise ValueError("allow_short must be a boolean")

    @classmethod
    def warmup_bars(cls, params: Mapping[str, Any]) -> int:
        return int(params["period"])

    @classmethod
    def generate_signals(
        cls,
        bars: Sequence[BacktestBar],
        params: Mapping[str, Any],
    ) -> list[str]:
        cls.validate_params(params)
        closes = [bar.close for bar in bars]
        rsi_values = _rsi(closes, int(params["period"]))
        signals = ["none"] * len(bars)

        for index, value in enumerate(rsi_values):
            if value is None:
                continue
            if value < params["entry"]:
                signals[index] = "buy"
            elif value > params["exit"] and params["allow_short"]:
                signals[index] = "sell"

        return signals