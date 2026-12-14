from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from app.services.backtest.engine import BacktestBar
from app.services.strategies.registry import registry
from app.services.strategies.sma import SmaCross


def _bars(closes: list[float]) -> list[BacktestBar]:
    return [
        BacktestBar(
            time=datetime(2026, 1, 1, tzinfo=UTC) + timedelta(minutes=index),
            open=close,
            high=close + 1.0,
            low=close - 1.0,
            close=close,
            volume=1.0,
        )
        for index, close in enumerate(closes)
    ]


def test_registry_contains_four_builtins_and_validates_defaults() -> None:
    kinds = {strategy.kind for strategy in registry.all()}
    assert kinds == {"sma", "rsi", "macd", "donchian"}

    for strategy in registry.all():
        params = strategy.default_params()
        strategy.validate_params(params)
        assert strategy.warmup_bars(params) >= 0


def test_sma_cross_on_rising_series_buys() -> None:
    params = SmaCross.default_params()

    signals = SmaCross.generate_signals(_bars([float(index) for index in range(1, 80)]), params)

    assert "buy" in signals


def test_sma_cross_falling_blocks_short_when_disabled() -> None:
    params = {**SmaCross.default_params(), "allow_short": False}

    signals = SmaCross.generate_signals(
        _bars([float(index) for index in range(80, 0, -1)]),
        params,
    )

    assert "sell" not in signals
    assert "buy" not in signals


def test_sma_cross_allows_short_when_enabled() -> None:
    params = SmaCross.default_params()

    signals = SmaCross.generate_signals(
        _bars([float(index) for index in range(80, 0, -1)]),
        params,
    )

    assert "sell" in signals


def test_sma_scaling_preserves_signals() -> None:
    params = SmaCross.default_params()
    closes = [float(index) for index in range(1, 80)]

    base = SmaCross.generate_signals(_bars(closes), params)
    scaled = SmaCross.generate_signals(_bars([close * 1000 for close in closes]), params)

    assert base == scaled


def test_sma_rejects_invalid_periods() -> None:
    params = {**SmaCross.default_params(), "fast": 10, "slow": 10}

    with pytest.raises(ValueError):
        SmaCross.validate_params(params)


def test_all_strategies_return_full_signal_series() -> None:
    bars = _bars([float(index) for index in range(1, 120)])

    for strategy in registry.all():
        signals = strategy.generate_signals(bars, strategy.default_params())
        assert len(signals) == len(bars)
        assert set(signals) <= {"buy", "sell", "none"}