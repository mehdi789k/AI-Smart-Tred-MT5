from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from app.services.backtest.engine import (
    BacktestBar,
    BacktestResult,
    ExitPolicy,
    exit_policy_from_params,
    run_backtest,
)


def _bar(minute: int, *, open: float, high: float, low: float, close: float) -> BacktestBar:
    return BacktestBar(
        time=datetime(2026, 1, 1, 0, 0, tzinfo=UTC) + timedelta(minutes=minute),
        open=open,
        high=high,
        low=low,
        close=close,
        volume=1.0,
    )


def _policy(**overrides: object) -> ExitPolicy:
    values = {
        "atr_period": 2,
        "atr_multiplier": 1.0,
        "take_profit_atr": 2.0,
        "max_hold_seconds": None,
    }
    values.update(overrides)
    return ExitPolicy(**values)  # type: ignore[arg-type]


def _base_bars() -> list[BacktestBar]:
    return [
        _bar(0, open=100.0, high=101.0, low=99.0, close=100.0),
        _bar(10, open=100.0, high=101.0, low=99.0, close=100.0),
        _bar(20, open=100.0, high=101.0, low=99.0, close=100.0),
    ]


def _run_with_exit(
    bars: list[BacktestBar],
    signals: list[str],
    policy: ExitPolicy,
) -> BacktestResult:
    return run_backtest(bars, signals, exit_policy=policy)


def test_stop_loss_exits_at_intrabar_stop() -> None:
    bars = _base_bars() + [
        _bar(30, open=100.0, high=101.0, low=90.0, close=95.0),
        _bar(40, open=100.0, high=101.0, low=99.0, close=100.0),
    ]
    signals = ["none", "none", "buy", "none", "none"]

    result = _run_with_exit(bars, signals, _policy())

    assert len(result.trades) == 1
    trade = result.trades[0]
    assert trade.entry_time == bars[3].time
    assert trade.entry_price == 100.0
    assert trade.exit_time == bars[3].time
    assert trade.exit_price == 98.0
    assert trade.gross_pnl == -2.0


def test_take_profit_exits_at_intrabar_target() -> None:
    bars = _base_bars() + [
        _bar(30, open=100.0, high=110.0, low=99.0, close=105.0),
        _bar(40, open=100.0, high=101.0, low=99.0, close=100.0),
    ]
    signals = ["none", "none", "buy", "none", "none"]

    result = _run_with_exit(bars, signals, _policy())

    assert len(result.trades) == 1
    trade = result.trades[0]
    assert trade.exit_time == bars[3].time
    assert trade.exit_price == 104.0
    assert trade.gross_pnl == 4.0


def test_both_stop_and_target_hit_assumes_stop() -> None:
    bars = _base_bars() + [
        _bar(30, open=100.0, high=110.0, low=90.0, close=100.0),
        _bar(40, open=100.0, high=101.0, low=99.0, close=100.0),
    ]
    signals = ["none", "none", "buy", "none", "none"]

    result = _run_with_exit(bars, signals, _policy())

    assert len(result.trades) == 1
    assert result.trades[0].exit_price == 98.0


def test_gap_through_stop_fills_at_open() -> None:
    bars = _base_bars() + [
        _bar(30, open=100.0, high=101.0, low=99.0, close=100.0),
        _bar(40, open=90.0, high=95.0, low=85.0, close=90.0),
        _bar(50, open=100.0, high=101.0, low=99.0, close=100.0),
    ]
    signals = ["none", "none", "buy", "none", "none", "none"]

    result = _run_with_exit(bars, signals, _policy())

    assert len(result.trades) == 1
    assert result.trades[0].entry_price == 100.0
    assert result.trades[0].exit_price == 90.0
    assert result.trades[0].gross_pnl == -10.0


def test_max_hold_exits_at_next_bar_open() -> None:
    bars = _base_bars() + [
        _bar(30, open=100.0, high=101.0, low=99.0, close=100.0),
        _bar(40, open=100.0, high=101.0, low=99.0, close=100.0),
    ]
    signals = ["none", "none", "buy", "none", "none"]

    result = _run_with_exit(bars, signals, _policy(max_hold_seconds=600))

    assert len(result.trades) == 1
    trade = result.trades[0]
    assert trade.exit_time == bars[4].time
    assert trade.exit_price == 100.0
    assert trade.bars_held == 1


def test_stop_and_target_use_only_bars_through_signal_bar() -> None:
    bars = _base_bars() + [
        _bar(30, open=100.0, high=200.0, low=99.0, close=150.0),
        _bar(40, open=100.0, high=101.0, low=99.0, close=100.0),
    ]
    signals = ["none", "none", "buy", "none", "none"]

    result = _run_with_exit(bars, signals, _policy())

    assert len(result.trades) == 1
    assert result.trades[0].exit_price == 104.0


def test_exit_policy_from_params_uses_m5_max_hold_bars() -> None:
    policy = exit_policy_from_params(
        {
            "fast": 20,
            "slow": 50,
            "allow_short": False,
            "atr_period": 14,
            "atr_multiplier": 1.0,
            "take_profit_atr": 2.0,
            "max_hold_bars": 48,
        },
        "M5",
    )

    assert policy is not None
    assert policy.atr_period == 14
    assert policy.atr_multiplier == 1.0
    assert policy.take_profit_atr == 2.0
    assert policy.max_hold_seconds == 14400


def test_exit_policy_none_when_no_exit_keys() -> None:
    assert exit_policy_from_params({"fast": 20, "slow": 50, "allow_short": False}, "M5") is None


def test_partial_exit_policy_raises() -> None:
    with pytest.raises(ValueError, match="missing"):
        exit_policy_from_params({"atr_period": 14}, "M5")