from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import datetime
from statistics import fmean, pstdev

from app.services.backtest.engine import BacktestResult, BacktestTrade


class MetricsUnavailable(ValueError):
    pass


@dataclass(frozen=True)
class BacktestMetrics:
    trade_count: int
    winning_trades: int
    losing_trades: int
    gross_profit: float
    gross_loss: float
    net_profit: float
    profit_factor: float | None
    win_rate: float
    expectancy: float
    expectancy_r: float | None
    average_trade: float
    max_drawdown: float | None
    max_drawdown_pct: float | None
    sharpe: float | None
    sortino: float | None


def _profit_factor(gross_profit: float, gross_loss: float) -> float | None:
    if gross_loss == 0:
        return math.inf if gross_profit > 0 else None
    if gross_profit == 0:
        return 0.0
    return gross_profit / abs(gross_loss)


def _drawdown(
    equity_curve: Sequence[tuple[datetime, float]],
    initial_equity: float,
) -> tuple[float | None, float | None]:
    if not equity_curve:
        return None, None
    peak = max(initial_equity, equity_curve[0][1])
    max_drawdown = 0.0
    peak_at_drawdown = peak
    for _, equity in equity_curve:
        peak = max(peak, equity)
        drawdown = peak - equity
        if drawdown > max_drawdown:
            max_drawdown = drawdown
            peak_at_drawdown = peak
    percent = max_drawdown / peak_at_drawdown if peak_at_drawdown > 0 else None
    return max_drawdown, percent


def _risk_adjusted(
    equity_curve: Sequence[tuple[datetime, float]],
    periods_per_year: int | None,
    interval_seconds: int | None,
) -> tuple[float | None, float | None]:
    if len(equity_curve) < 2:
        return None, None
    if periods_per_year is None:
        if interval_seconds is None or interval_seconds <= 0:
            return None, None
        periods_per_year = int((365.25 * 24 * 3600) / interval_seconds)
    if periods_per_year <= 0:
        return None, None

    equities = [equity for _, equity in equity_curve]
    returns = [
        equities[index] / equities[index - 1] - 1.0
        for index in range(1, len(equities))
        if equities[index - 1] != 0
    ]
    if len(returns) < 2:
        return None, None

    mean = fmean(returns)
    standard_deviation = pstdev(returns)
    sharpe = (
        mean / standard_deviation * math.sqrt(periods_per_year)
        if standard_deviation > 0
        else None
    )

    downside = [value for value in returns if value < 0]
    downside_deviation = (
        math.sqrt(fmean(value * value for value in downside)) if downside else 0.0
    )
    sortino = (
        mean / downside_deviation * math.sqrt(periods_per_year)
        if downside_deviation > 0
        else None
    )
    return sharpe, sortino


def calculate_metrics(
    trades: Sequence[BacktestTrade],
    equity_curve: Sequence[tuple[datetime, float]] | None = None,
    *,
    initial_equity: float = 1.0,
    risk_per_trade: float | None = None,
    periods_per_year: int | None = None,
    interval_seconds: int | None = None,
) -> BacktestMetrics:
    if not trades:
        raise MetricsUnavailable("no trades")

    if risk_per_trade is not None and risk_per_trade <= 0:
        raise ValueError("risk_per_trade must be positive")

    net_profit = sum(trade.net_pnl for trade in trades)
    gross_profit = sum(trade.gross_pnl for trade in trades if trade.gross_pnl > 0)
    gross_loss = sum(trade.gross_pnl for trade in trades if trade.gross_pnl < 0)
    winning_trades = sum(1 for trade in trades if trade.net_pnl > 0)
    losing_trades = sum(1 for trade in trades if trade.net_pnl < 0)
    trade_count = len(trades)
    expectancy = net_profit / trade_count

    expectancy_r = None
    if risk_per_trade is not None:
        expectancy_r = fmean(trade.net_pnl / risk_per_trade for trade in trades)

    curve: list[tuple[datetime, float]] = (
        list(equity_curve) if equity_curve is not None else []
    )
    max_drawdown, max_drawdown_pct = _drawdown(curve, initial_equity)
    sharpe, sortino = _risk_adjusted(curve, periods_per_year, interval_seconds)

    return BacktestMetrics(
        trade_count=trade_count,
        winning_trades=winning_trades,
        losing_trades=losing_trades,
        gross_profit=gross_profit,
        gross_loss=gross_loss,
        net_profit=net_profit,
        profit_factor=_profit_factor(gross_profit, gross_loss),
        win_rate=winning_trades / trade_count,
        expectancy=expectancy,
        expectancy_r=expectancy_r,
        average_trade=expectancy,
        max_drawdown=max_drawdown,
        max_drawdown_pct=max_drawdown_pct,
        sharpe=sharpe,
        sortino=sortino,
    )


def cost_sensitivity(
    trades: Sequence[BacktestTrade],
    equity_curve: Sequence[tuple[datetime, float]] | None,
    extra_cost_per_trade: float,
    *,
    initial_equity: float = 1.0,
    risk_per_trade: float | None = None,
    periods_per_year: int | None = None,
    interval_seconds: int | None = None,
) -> BacktestMetrics:
    if extra_cost_per_trade < 0:
        raise ValueError("extra_cost_per_trade must be non-negative")
    adjusted = [
        replace(
            trade,
            costs=trade.costs + extra_cost_per_trade,
            net_pnl=trade.net_pnl - extra_cost_per_trade,
        )
        for trade in trades
    ]
    return calculate_metrics(
        adjusted,
        equity_curve,
        initial_equity=initial_equity,
        risk_per_trade=risk_per_trade,
        periods_per_year=periods_per_year,
        interval_seconds=interval_seconds,
    )


def metrics_from_result(
    result: BacktestResult,
    *,
    risk_per_trade: float | None = None,
    initial_equity: float = 1.0,
    periods_per_year: int | None = None,
    interval_seconds: int | None = None,
) -> BacktestMetrics:
    return calculate_metrics(
        result.trades,
        result.equity_curve,
        initial_equity=initial_equity,
        risk_per_trade=risk_per_trade,
        periods_per_year=periods_per_year,
        interval_seconds=interval_seconds,
    )