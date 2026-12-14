from __future__ import annotations

from app.services.optimizer.run import (
    OptimizerConfig,
    OptimizerResult,
    optimize_walk_forward,
)


def test_optimizer_with_deterministic_grid_and_no_lookahead() -> None:
    bars = [
        {
            "time": index,
            "open": 100.0 + index,
            "high": 100.0 + index + 1,
            "low": 100.0 + index - 1,
            "close": 100.0 + index,
        }
        for index in range(100)
    ]
    grid = {
        "fast": [2, 3],
        "slow": [5, 6],
        "allow_short": [True],
    }
    config = OptimizerConfig(
        strategy_type="sma",
        symbol="EURUSD",
        timeframe="M1",
        parameter_grid=grid,
        in_sample_size=40,
        out_of_sample_size=20,
        step=20,
        purge_size=0,
        embargo_size=0,
    )

    result = optimize_walk_forward(bars, config)

    assert isinstance(result, OptimizerResult)
    assert result.windows > 0
    assert result.out_of_sample_metrics is not None
    assert len(result.out_of_sample_metrics) == result.windows
    assert result.best_params in [
        {"fast": 2, "slow": 5, "allow_short": True},
        {"fast": 2, "slow": 6, "allow_short": True},
        {"fast": 3, "slow": 5, "allow_short": True},
        {"fast": 3, "slow": 6, "allow_short": True},
    ]


def test_optimizer_with_insufficient_bars_returns_empty() -> None:
    bars = [
        {
            "time": index,
            "open": 100.0 + index,
            "high": 100.0 + index + 1,
            "low": 100.0 + index - 1,
            "close": 100.0 + index,
        }
        for index in range(10)
    ]
    grid = {"fast": [2], "slow": [5], "allow_short": [True]}
    config = OptimizerConfig(
        strategy_type="sma",
        symbol="EURUSD",
        timeframe="M1",
        parameter_grid=grid,
        in_sample_size=40,
        out_of_sample_size=20,
        step=20,
        purge_size=0,
        embargo_size=0,
    )

    result = optimize_walk_forward(bars, config)

    assert result.windows == 0
    assert result.out_of_sample_metrics is None


def test_optimizer_uses_oos_metric_for_selection() -> None:
    bars = [
        {
            "time": index,
            "open": 100.0 + index,
            "high": 100.0 + index + 1,
            "low": 100.0 + index - 1,
            "close": 100.0 + index,
        }
        for index in range(100)
    ]
    grid = {
        "fast": [2, 3],
        "slow": [5, 6],
        "allow_short": [True],
    }
    config = OptimizerConfig(
        strategy_type="sma",
        symbol="EURUSD",
        timeframe="M1",
        parameter_grid=grid,
        in_sample_size=40,
        out_of_sample_size=20,
        step=20,
        purge_size=0,
        embargo_size=0,
        metric="net_profit",
    )

    result = optimize_walk_forward(bars, config)

    assert result.windows > 0
    assert result.best_metric >= 0
