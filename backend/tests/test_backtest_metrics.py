from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from app.services.backtest.engine import BacktestTrade
from app.services.backtest.metrics import MetricsUnavailable, calculate_metrics, cost_sensitivity

T0 = datetime(2026, 1, 1, tzinfo=UTC)


def _trade(net_pnl: float, *, contract_size: float = 1.0, index: int = 0) -> BacktestTrade:
    entry_time = T0 + timedelta(minutes=index)
    exit_time = entry_time + timedelta(minutes=1)
    return BacktestTrade(
        side="long",
        entry_time=entry_time,
        entry_price=100.0,
        exit_time=exit_time,
        exit_price=100.0 + net_pnl,
        bars_held=1,
        gross_pnl=net_pnl,
        contract_size=contract_size,
        costs=0.0,
        net_pnl=net_pnl,
    )


def test_metrics_known_profit_loss_drawdown_and_profit_factor() -> None:
    trades = [_trade(100.0, index=0), _trade(-50.0, index=1), _trade(75.0, index=2)]
    curve = [
        (T0, 1000.0),
        (T0 + timedelta(minutes=1), 1100.0),
        (T0 + timedelta(minutes=2), 1050.0),
        (T0 + timedelta(minutes=3), 1125.0),
    ]

    metrics = calculate_metrics(trades, curve, initial_equity=1000.0)

    assert metrics.trade_count == 3
    assert metrics.winning_trades == 2
    assert metrics.losing_trades == 1
    assert metrics.gross_profit == 175.0
    assert metrics.gross_loss == -50.0
    assert metrics.net_profit == 125.0
    assert metrics.profit_factor == 3.5
    assert metrics.win_rate == pytest.approx(2 / 3)
    assert metrics.expectancy == pytest.approx(125 / 3)
    assert metrics.average_trade == pytest.approx(125 / 3)
    assert metrics.max_drawdown == 50.0
    assert metrics.max_drawdown_pct == pytest.approx(50 / 1100)


def test_metrics_without_trades_is_an_explicit_error() -> None:
    with pytest.raises(MetricsUnavailable, match="no trades"):
        calculate_metrics([], [(T0, 1000.0)])


def test_expectancy_r_uses_risk_and_contract_size() -> None:
    trades = [
        _trade(150.0, contract_size=100.0, index=0),
        _trade(-50.0, contract_size=100.0, index=1),
    ]

    metrics = calculate_metrics(trades, risk_per_trade=100.0)

    assert metrics.net_profit == 100.0
    assert metrics.expectancy_r == pytest.approx(0.5)


def test_all_wins_yield_infinite_profit_factor() -> None:
    trades = [_trade(10.0, index=0), _trade(20.0, index=1)]
    curve = [(T0, 100.0), (T0 + timedelta(minutes=1), 110.0), (T0 + timedelta(minutes=2), 130.0)]

    metrics = calculate_metrics(trades, curve)

    assert metrics.profit_factor == float("inf")


def test_cost_sensitivity_adjusts_net_profit() -> None:
    trades = [_trade(100.0, index=0), _trade(-50.0, index=1)]
    curve = [(T0, 1000.0), (T0 + timedelta(minutes=1), 1100.0), (T0 + timedelta(minutes=2), 1050.0)]

    metrics = cost_sensitivity(trades, curve, extra_cost_per_trade=10.0)

    assert metrics.net_profit == 30.0
    assert metrics.profit_factor == 2.0