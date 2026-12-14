from __future__ import annotations

from datetime import UTC, datetime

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


def test_entry_uses_next_bar_open_not_signal_bar_close() -> None:
    bars = [
        _bar(0, 100.0, 100.0),
        _bar(1, 200.0, 200.0),
        _bar(2, 201.0, 202.0),
        _bar(3, 202.0, 203.0),
        _bar(4, 203.0, 204.0),
    ]
    signals = ["buy", "none", "none", "none", "none"]

    result = run_backtest(bars, signals)

    assert len(result.trades) == 1
    trade = result.trades[0]
    assert trade.entry_time == bars[1].time
    assert trade.entry_price == 200.0
    assert trade.exit_price == 204.0


def test_no_signals_produce_no_trades() -> None:
    bars = [
        _bar(0, 100.0, 100.0),
        _bar(1, 101.0, 102.0),
        _bar(2, 102.0, 103.0),
    ]

    result = run_backtest(bars, ["none", "none", "none"])

    assert result.trades == ()
    assert result.final_equity == 1.0


def test_signal_on_last_bar_cannot_use_a_future_bar() -> None:
    bars = [
        _bar(0, 100.0, 100.0),
        _bar(1, 101.0, 102.0),
        _bar(2, 102.0, 103.0),
        _bar(3, 103.0, 104.0),
        _bar(4, 104.0, 105.0),
    ]
    signals = ["none", "none", "none", "none", "buy"]

    result = run_backtest(bars, signals)

    assert result.trades == ()