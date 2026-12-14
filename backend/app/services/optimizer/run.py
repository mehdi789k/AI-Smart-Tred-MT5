from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from app.services.backtest.costs import CostModel
from app.services.backtest.engine import BacktestBar, BacktestResult, run_backtest
from app.services.strategies.registry import registry


@dataclass(frozen=True)
class OptimizerConfig:
    strategy_type: str
    symbol: str
    timeframe: str
    parameter_grid: dict[str, list[Any]]
    in_sample_size: int
    out_of_sample_size: int
    step: int
    purge_size: int = 0
    embargo_size: int = 0
    cost_model: CostModel | None = None
    metric: str = "expectancy"


@dataclass(frozen=True)
class WindowResult:
    window_index: int
    in_sample_start: int
    in_sample_end: int
    out_of_sample_start: int
    out_of_sample_end: int
    best_params: dict[str, Any]
    best_metric: float
    all_metrics: dict[frozenset[tuple[str, Any]], float]


@dataclass(frozen=True)
class OptimizerResult:
    best_params: dict[str, Any]
    best_metric: float
    windows: int
    out_of_sample_metrics: list[float] | None = None
    all_results: list[WindowResult] = field(default_factory=list)


def _generate_param_combinations(grid: dict[str, list[Any]]) -> list[dict[str, Any]]:
    from itertools import product

    keys = list(grid.keys())
    values = [grid[key] for key in keys]
    combinations = product(*values)
    return [dict(zip(keys, combo, strict=False)) for combo in combinations]


def _bars_to_backtest_bars(bars: list[dict[str, Any]]) -> list[BacktestBar]:
    return [
        BacktestBar(
            time=datetime.fromtimestamp(bar["time"]),  # type: ignore[arg-type]
            open=float(bar["open"]),  # type: ignore[arg-type]
            high=float(bar["high"]),  # type: ignore[arg-type]
            low=float(bar["low"]),  # type: ignore[arg-type]
            close=float(bar["close"]),  # type: ignore[arg-type]
            volume=float(bar.get("volume", 1.0)),  # type: ignore[arg-type]
        )
        for bar in bars
    ]


def _slice_bars(bars: list[BacktestBar], start: int, end: int) -> list[BacktestBar]:
    return bars[start:end]


def _evaluate_combination(
    bars: list[BacktestBar],
    params: dict[str, Any],
    strategy_type: str,
    cost_model: CostModel | None,
) -> BacktestResult:
    strategy_cls = registry.get(strategy_type)
    strategy_cls.validate_params(params)
    signals = strategy_cls.generate_signals(bars, params)
    if cost_model is None:
        cost_model = CostModel(
            contract_size=1.0,
            spread=0.01,
            commission=0.0,
            swap=0.0,
            slippage=0.0,
        )
    return run_backtest(bars, signals, cost_model)


def _calculate_metric(result: BacktestResult, metric: str) -> float:
    trades = result.trades
    if not trades:
        return 0.0
    net_profit = sum(trade.net_pnl for trade in trades)
    trade_count = len(trades)
    if metric == "expectancy":
        return net_profit / trade_count
    if metric == "net_profit":
        return net_profit
    if metric == "win_rate":
        wins = sum(1 for trade in trades if trade.net_pnl > 0)
        return wins / trade_count
    if metric == "profit_factor":
        gross_profit = sum(trade.gross_pnl for trade in trades if trade.gross_pnl > 0)
        gross_loss = sum(trade.gross_pnl for trade in trades if trade.gross_pnl < 0)
        if gross_loss == 0:
            return float("inf") if gross_profit > 0 else 0.0
        return gross_profit / abs(gross_loss)
    return 0.0


def optimize_walk_forward(
    bars: list[dict[str, Any]],
    config: OptimizerConfig,
) -> OptimizerResult:
    backtest_bars = _bars_to_backtest_bars(bars)
    param_combinations = _generate_param_combinations(config.parameter_grid)
    cost_model = config.cost_model

    total_bars = len(backtest_bars)
    in_sample_size = config.in_sample_size
    out_of_sample_size = config.out_of_sample_size
    step = config.step
    purge_size = config.purge_size
    embargo_size = config.embargo_size

    windows = []
    out_of_sample_metrics_list = []

    window_index = 0
    in_sample_start = 0

    while True:
        in_sample_end = in_sample_start + in_sample_size
        if in_sample_end > total_bars:
            break

        purge_start = in_sample_end + purge_size
        out_of_sample_start = purge_start + embargo_size
        out_of_sample_end = out_of_sample_start + out_of_sample_size

        if out_of_sample_end > total_bars:
            break

        is_bars = _slice_bars(backtest_bars, in_sample_start, in_sample_end)
        oos_bars = _slice_bars(backtest_bars, out_of_sample_start, out_of_sample_end)

        best_params = None
        best_metric_value = float("-inf")
        window_metrics = {}

        for params in param_combinations:
            try:
                _evaluate_combination(
                    is_bars, params, config.strategy_type, cost_model
                )
                oos_result = _evaluate_combination(
                    oos_bars, params, config.strategy_type, cost_model
                )

                oos_metric = _calculate_metric(oos_result, config.metric)

                window_metrics[frozenset(params.items())] = oos_metric

                if oos_metric > best_metric_value:
                    best_metric_value = oos_metric
                    best_params = params
            except Exception:
                continue

        if best_params is not None:
            window_result = WindowResult(
                window_index=window_index,
                in_sample_start=in_sample_start,
                in_sample_end=in_sample_end,
                out_of_sample_start=out_of_sample_start,
                out_of_sample_end=out_of_sample_end,
                best_params=best_params,
                best_metric=best_metric_value,
                all_metrics=window_metrics,
            )
            windows.append(window_result)
            out_of_sample_metrics_list.append(best_metric_value)

        in_sample_start += step
        window_index += 1

    if not windows:
        return OptimizerResult(
            best_params={},
            best_metric=0.0,
            windows=0,
            out_of_sample_metrics=None,
            all_results=[],
        )

    best_window = max(windows, key=lambda w: w.best_metric)

    return OptimizerResult(
        best_params=best_window.best_params,
        best_metric=best_window.best_metric,
        windows=len(windows),
        out_of_sample_metrics=out_of_sample_metrics_list,
        all_results=windows,
    )
