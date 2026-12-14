from __future__ import annotations

from datetime import UTC, datetime

from app.services.backtest.costs import CostModel
from app.services.backtest.engine import BacktestBar, run_backtest


def _bar(hour: int, open_price: float, close_price: float) -> BacktestBar:
    return BacktestBar(
        time=datetime(2026, 1, 1, hour, tzinfo=UTC),
        open=open_price,
        high=max(open_price, close_price) + 1.0,
        low=min(open_price, close_price) - 1.0,
        close=close_price,
        volume=1.0,
    )


def _run(contract_size: float) -> object:
    bars = [
        _bar(0, 100.0, 100.0),
        _bar(1, 100.0, 100.0),
        _bar(2, 101.0, 101.0),
    ]
    return run_backtest(
        bars,
        ["buy", "none", "none"],
        CostModel(contract_size=contract_size, spread=0.01),
    )


def test_contract_size_scales_gross_pnl() -> None:
    wide = _run(100)
    narrow = _run(1)

    assert len(wide.trades) == 1
    assert len(narrow.trades) == 1
    assert wide.trades[0].gross_pnl == 100.0
    assert narrow.trades[0].gross_pnl == 1.0
    assert wide.trades[0].gross_pnl == 100.0 * narrow.trades[0].gross_pnl


def test_costs_reduce_profit() -> None:
    trade = _run(100).trades[0]

    assert trade.costs == 1.0
    assert trade.net_pnl == 99.0
    assert trade.net_pnl < trade.gross_pnl