"""Out-of-sample value comparison for ML filters (P5-T6).

Runs the same bars/costs with and without the ML filter, compares n, net,
expectancy R and max drawdown, and only accepts the filter when the model has
enough OOS samples, directional accuracy above a threshold, and a net/expectancy
improvement. Otherwise the filter is rejected (never "accepted by default").
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

from sqlalchemy.orm import Session

from app.services.backtest.costs import CostModel
from app.services.backtest.engine import BacktestBar, ExitPolicy, run_backtest
from app.services.backtest.metrics import (
    MetricsUnavailable,
    calculate_metrics,
)
from app.services.ml.decision import predict_active

Side = Literal["buy", "sell", "none"]


@dataclass(frozen=True)
class ValueComparison:
    baseline_net: float
    with_ml_net: float | None
    baseline_expectancy_r: float | None
    with_ml_expectancy_r: float | None
    baseline_max_drawdown: float | None
    with_ml_max_drawdown: float | None
    baseline_trades: int
    with_ml_trades: int | None
    ml_samples: int
    ml_accuracy: float
    net_delta: float | None
    expectancy_r_delta: float | None
    max_drawdown_delta: float | None
    verdict: Literal["accepted", "rejected"]
    reasons: list[str] = field(default_factory=list)


def _to_bar(bar: dict[str, Any]) -> BacktestBar:
    return BacktestBar(
        time=bar["time"],
        open=float(bar["open"]),
        high=float(bar["high"]),
        low=float(bar["low"]),
        close=float(bar["close"]),
        volume=float(bar.get("volume", 0.0)),
    )


def _ml_aware_signals(
    db: Session,
    *,
    symbol: str,
    timeframe: str,
    bars: list[dict[str, Any]],
    strategy_signals: list[str],
    warmup_bars: int,
    history_bars: list[dict[str, Any]] | None = None,
    model_id: int | None = None,
) -> tuple[list[str], int, list[tuple[bool, str]], list[str | None]]:
    filtered: list[str] = []
    sides: list[str | None] = []
    decisions: list[tuple[bool, str]] = []
    evaluated = 0
    history = history_bars or []
    for index, (_bar, signal) in enumerate(zip(bars, strategy_signals, strict=False)):
        if index < warmup_bars:
            filtered.append(signal)
            sides.append(None)
            decisions.append((False, "warmup"))
            continue
        if signal == "sell":
            # Exits are strategy/risk actions, not ML entries: never veto them.
            filtered.append("sell")
            sides.append(None)
            decisions.append((True, "exit"))
            continue
        if signal != "buy":
            filtered.append("none")
            sides.append(None)
            decisions.append((False, "flat"))
            continue
        prediction = predict_active(
            db,
            symbol=symbol,
            timeframe=timeframe,
            bars=history + bars[: index + 1],
            model_id=model_id,
        )
        sides.append(prediction.side if prediction.evaluated else None)
        if not prediction.evaluated:
            filtered.append("none")
            decisions.append((False, prediction.reason))
            continue
        evaluated += 1
        keep = prediction.side == "buy"
        filtered.append("buy" if keep else "none")
        decisions.append((keep, prediction.reason))
    return filtered, evaluated, decisions, sides


def _directional_accuracy(
    bars: list[dict[str, Any]], decisions: list[tuple[bool, str]], sides: list[str | None]
) -> tuple[int, float]:
    correct = 0
    total = 0
    for index, (_bar, _decision) in enumerate(zip(bars, decisions, strict=False)):
        if index + 1 >= len(bars):
            continue
        side = sides[index]
        if side is None:
            continue
        direction = 1.0 if bars[index + 1]["close"] > _bar["close"] else -1.0
        predicted = 1.0 if side == "buy" else -1.0
        correct += int(predicted == direction)
        total += 1
    if total == 0:
        return 0, 0.0
    return total, correct / total


def compare_ml_value(
    db: Session,
    *,
    symbol: str,
    timeframe: str,
    bars: list[dict[str, Any]],
    strategy_signals: list[str],
    warmup_bars: int = 60,
    min_samples: int = 30,
    min_accuracy: float = 0.55,
    require_improvement: bool = True,
    risk_per_trade: float = 1.0,
    costs: CostModel | None = None,
    exit_policy: ExitPolicy | None = None,
    evaluate_from_index: int = 0,
    history_bars: list[dict[str, Any]] | None = None,
    model_id: int | None = None,
) -> ValueComparison:
    """Compare baseline vs ML-filtered backtest on a window and return a verdict.

    ``bars``/``strategy_signals`` are the full series. ``evaluate_from_index``
    starts the backtest window there; ``history_bars`` (or the prefix before the
    window) is available only to the model for causal features. The metrics use
    the window, not the history. ``costs``/``exit_policy`` mirror the tested
    strategy so baseline and filtered runs use the same execution assumptions.
    ``model_id`` evaluates a specific candidate without switching the active
    model; by default the active model is used.
    """
    if len(bars) != len(strategy_signals):
        raise ValueError("bars and strategy_signals must have the same length")
    if not bars:
        raise ValueError("bars must not be empty")
    if evaluate_from_index < 0 or evaluate_from_index >= len(bars):
        raise ValueError("evaluate_from_index must be within bars")

    window_bars = bars[evaluate_from_index:]
    window_signals = strategy_signals[evaluate_from_index:]
    history = history_bars if history_bars is not None else bars[:evaluate_from_index]
    backtest_bars = [_to_bar(bar) for bar in window_bars]
    baseline_result = run_backtest(
        backtest_bars, window_signals, costs=costs, exit_policy=exit_policy
    )
    baseline = calculate_metrics(
        baseline_result.trades,
        baseline_result.equity_curve,
        risk_per_trade=risk_per_trade,
    )

    filtered, evaluated, decisions, sides = _ml_aware_signals(
        db,
        symbol=symbol,
        timeframe=timeframe,
        bars=window_bars,
        strategy_signals=window_signals,
        warmup_bars=0 if history_bars is not None else warmup_bars,
        history_bars=history,
        model_id=model_id,
    )

    ml_samples, ml_accuracy = _directional_accuracy(window_bars, decisions, sides)

    reasons: list[str] = []
    if ml_samples < min_samples:
        reasons.append(f"insufficient_ml_samples:{ml_samples}<{min_samples}")

    filtered_result = run_backtest(
        backtest_bars, filtered, costs=costs, exit_policy=exit_policy
    )
    try:
        with_ml = calculate_metrics(
            filtered_result.trades,
            filtered_result.equity_curve,
            risk_per_trade=risk_per_trade,
        )
    except MetricsUnavailable:
        with_ml = None
        reasons.append("ml_filter_no_trades")

    net_delta = None if with_ml is None else with_ml.net_profit - baseline.net_profit
    expectancy_r_delta = (
        None
        if with_ml is None or with_ml.expectancy_r is None or baseline.expectancy_r is None
        else with_ml.expectancy_r - baseline.expectancy_r
    )
    max_drawdown_delta = (
        None
        if with_ml is None or with_ml.max_drawdown is None or baseline.max_drawdown is None
        else with_ml.max_drawdown - baseline.max_drawdown
    )

    if require_improvement and net_delta is not None and net_delta <= 0:
        reasons.append(f"no_net_improvement:{net_delta:.6f}")
    if (
        require_improvement
        and expectancy_r_delta is not None
        and expectancy_r_delta <= 0
    ):
        reasons.append(f"no_expectancy_improvement:{expectancy_r_delta:.6f}")
    if ml_accuracy < min_accuracy:
        reasons.append(f"ml_accuracy_below_threshold:{ml_accuracy:.3f}<{min_accuracy:.2f}")

    verdict = "accepted" if not reasons else "rejected"
    return ValueComparison(
        baseline_net=baseline.net_profit,
        with_ml_net=None if with_ml is None else with_ml.net_profit,
        baseline_expectancy_r=baseline.expectancy_r,
        with_ml_expectancy_r=None if with_ml is None else with_ml.expectancy_r,
        baseline_max_drawdown=baseline.max_drawdown,
        with_ml_max_drawdown=None if with_ml is None else with_ml.max_drawdown,
        baseline_trades=baseline.trade_count,
        with_ml_trades=None if with_ml is None else with_ml.trade_count,
        ml_samples=ml_samples,
        ml_accuracy=ml_accuracy,
        net_delta=net_delta,
        expectancy_r_delta=expectancy_r_delta,
        max_drawdown_delta=max_drawdown_delta,
        verdict=verdict,
        reasons=reasons,
    )