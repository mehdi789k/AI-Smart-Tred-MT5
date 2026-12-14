from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.services.backtest.engine import BacktestBar
from app.services.strategies.base import BaseStrategy
from app.services.strategies.registry import registry


@registry.register
class DonchianBreakout(BaseStrategy):
    name = "Donchian Breakout"
    kind = "donchian"

    @classmethod
    def default_params(cls) -> dict[str, Any]:
        return {"entry_window": 20, "exit_window": 10, "allow_short": True}

    @classmethod
    def validate_params(cls, params: Mapping[str, Any]) -> None:
        super().validate_params(params)
        entry_window = params["entry_window"]
        exit_window = params["exit_window"]
        allow_short = params["allow_short"]
        if not isinstance(entry_window, int) or not isinstance(exit_window, int):
            raise ValueError("windows must be integers")
        if entry_window <= 0 or exit_window <= 0:
            raise ValueError("windows must be positive")
        if not isinstance(allow_short, bool):
            raise ValueError("allow_short must be a boolean")

    @classmethod
    def warmup_bars(cls, params: Mapping[str, Any]) -> int:
        return max(int(params["entry_window"]), int(params["exit_window"]))

    @classmethod
    def generate_signals(
        cls,
        bars: Sequence[BacktestBar],
        params: Mapping[str, Any],
    ) -> list[str]:
        cls.validate_params(params)
        entry_window = int(params["entry_window"])
        exit_window = int(params["exit_window"])
        warmup = cls.warmup_bars(params)
        signals = ["none"] * len(bars)

        for index in range(warmup, len(bars)):
            prior_entry = bars[index - entry_window : index]
            prior_exit = bars[index - exit_window : index]
            if not prior_entry or not prior_exit:
                continue
            if bars[index].close > max(bar.high for bar in prior_entry):
                signals[index] = "buy"
            elif (
                bars[index].close < min(bar.low for bar in prior_exit)
                and params["allow_short"]
            ):
                signals[index] = "sell"

        return signals