from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.services.backtest.engine import BacktestBar
from app.services.strategies.base import BaseStrategy
from app.services.strategies.registry import registry


def _ema(values: list[float], period: int) -> list[float | None]:
    output: list[float | None] = [None] * len(values)
    if period <= 0 or len(values) < period:
        return output
    output[period - 1] = sum(values[:period]) / period
    alpha = 2.0 / (period + 1)
    for index in range(period, len(values)):
        previous = output[index - 1]
        if previous is None:
            continue
        output[index] = alpha * values[index] + (1.0 - alpha) * previous
    return output


def _macd(
    closes: list[float],
    fast: int,
    slow: int,
    signal_period: int,
) -> tuple[list[float | None], list[float | None]]:
    fast_ema = _ema(closes, fast)
    slow_ema = _ema(closes, slow)
    macd_line: list[float | None] = [
        fast_value - slow_value
        if fast_value is not None and slow_value is not None
        else None
        for fast_value, slow_value in zip(fast_ema, slow_ema, strict=True)
    ]

    signal_line: list[float | None] = [None] * len(macd_line)
    valid_indices = [index for index, value in enumerate(macd_line) if value is not None]
    if len(valid_indices) >= signal_period:
        seed_values: list[float] = []
        for index in valid_indices[:signal_period]:
            value = macd_line[index]
            if value is not None:
                seed_values.append(value)
        seed = sum(seed_values) / signal_period
        signal_line[valid_indices[signal_period - 1]] = seed
        alpha = 2.0 / (signal_period + 1)
        for position in range(signal_period, len(valid_indices)):
            index = valid_indices[position]
            previous_index = valid_indices[position - 1]
            previous = signal_line[previous_index]
            current = macd_line[index]
            if previous is None or current is None:
                continue
            signal_line[index] = alpha * current + (1.0 - alpha) * previous

    return macd_line, signal_line


@registry.register
class MacdCross(BaseStrategy):
    name = "MACD Cross"
    kind = "macd"

    @classmethod
    def default_params(cls) -> dict[str, Any]:
        return {"fast": 12, "slow": 26, "signal": 9, "allow_short": True}

    @classmethod
    def validate_params(cls, params: Mapping[str, Any]) -> None:
        super().validate_params(params)
        fast = params["fast"]
        slow = params["slow"]
        signal_period = params["signal"]
        allow_short = params["allow_short"]
        if not all(isinstance(value, int) for value in (fast, slow, signal_period)):
            raise ValueError("fast/slow/signal must be integers")
        if fast <= 0 or slow <= fast or signal_period <= 0:
            raise ValueError("invalid MACD period")
        if not isinstance(allow_short, bool):
            raise ValueError("allow_short must be a boolean")

    @classmethod
    def warmup_bars(cls, params: Mapping[str, Any]) -> int:
        return int(params["slow"]) + int(params["signal"]) - 1

    @classmethod
    def generate_signals(
        cls,
        bars: Sequence[BacktestBar],
        params: Mapping[str, Any],
    ) -> list[str]:
        cls.validate_params(params)
        closes = [bar.close for bar in bars]
        macd_line, signal_line = _macd(
            closes,
            int(params["fast"]),
            int(params["slow"]),
            int(params["signal"]),
        )
        signals = ["none"] * len(bars)
        previous_macd: float | None = None
        previous_signal: float | None = None

        for index in range(len(bars)):
            current_macd = macd_line[index]
            current_signal = signal_line[index]
            if current_macd is None or current_signal is None:
                continue
            if previous_macd is not None and previous_signal is not None:
                if previous_macd <= previous_signal and current_macd > current_signal:
                    signals[index] = "buy"
                elif (
                    previous_macd >= previous_signal
                    and current_macd < current_signal
                    and params["allow_short"]
                ):
                    signals[index] = "sell"
            previous_macd = current_macd
            previous_signal = current_signal

        return signals