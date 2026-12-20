from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import numpy as np
import pytest
from app.models import Base
from app.services.backtest.costs import CostModel
from app.services.backtest.engine import BacktestBar, ExitPolicy, run_backtest
from app.services.backtest.metrics import calculate_metrics
from app.services.ml import value as value_module
from app.services.ml.decision import Prediction
from app.services.ml.scheduler import run_training_job
from app.services.ml.value import compare_ml_value
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker


def _bars(n_rows: int, returns: list[float]) -> list[dict[str, Any]]:
    price = 100.0
    bars: list[dict[str, Any]] = []
    start = datetime(2026, 1, 1, tzinfo=UTC)
    for index, change in enumerate(returns):
        price *= 1.0 + change
        bars.append(
            {
                "time": start + timedelta(minutes=index),
                "open": price / (1.0 + change / 2.0),
                "high": price * 1.001,
                "low": price * 0.999,
                "close": price,
                "volume": 1000.0 + index,
                "spread": 0.0001,
            }
        )
    return bars


def _random_returns(n_rows: int, seed: int) -> list[float]:
    rng = np.random.default_rng(seed)
    return [float(value) for value in rng.normal(0, 0.004, n_rows)]


def _momentum_signals(bars: list[dict[str, Any]]) -> list[str]:
    signals = ["none"]
    for index in range(1, len(bars)):
        previous = float(bars[index - 1]["close"])
        current = float(bars[index]["close"])
        signals.append("buy" if current > previous else "sell")
    return signals


@pytest.fixture()
def session_factory(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'value.db'}")
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    yield factory
    engine.dispose()


def _promote_model(session, bars, symbol="EURUSD", timeframe="M1", seed=1) -> None:
    result = run_training_job(
        session,
        symbol=symbol,
        timeframe=timeframe,
        bars=bars,
        owner="w1",
        auto_promote=True,
    )
    assert result["status"] == "trained", result


def test_random_data_never_shows_false_improvement(session_factory) -> None:
    session = session_factory()
    try:
        bars = _bars(500, _random_returns(500, seed=21))
        _promote_model(session, bars)

        comparison = compare_ml_value(
            session,
            symbol="EURUSD",
            timeframe="M1",
            bars=bars,
            strategy_signals=_momentum_signals(bars),
            warmup_bars=60,
            min_samples=50,
            min_accuracy=0.55,
        )

        assert comparison.verdict == "rejected"
        assert comparison.reasons
        # No simultaneous evidence: accuracy below threshold or no net/expectancy gain.
        assert not (
            comparison.ml_accuracy >= 0.55
            and (comparison.net_delta is None or comparison.net_delta > 0)
            and (comparison.expectancy_r_delta is None or comparison.expectancy_r_delta > 0)
        )
        if comparison.net_delta is not None:
            assert comparison.net_delta == pytest.approx(
                (comparison.with_ml_net or 0.0) - comparison.baseline_net
            )
        assert 0.0 <= comparison.ml_accuracy <= 1.0
        assert comparison.ml_samples > 0
    finally:
        session.close()


def test_real_signal_computes_deltas_and_consistent_verdict(session_factory) -> None:
    session = session_factory()
    try:
        # Deterministic pattern: alternating trend chunks, learnable but not trivial.
        returns: list[float] = []
        for chunk in range(40):
            direction = 1.0 if chunk % 2 == 0 else -1.0
            returns.extend([0.002 * direction] * 12)
        bars = _bars(480, returns)
        _promote_model(session, bars, seed=22)

        comparison = compare_ml_value(
            session,
            symbol="EURUSD",
            timeframe="M1",
            bars=bars,
            strategy_signals=_momentum_signals(bars),
            warmup_bars=60,
            min_samples=50,
            min_accuracy=0.55,
        )

        assert comparison.baseline_trades > 0
        assert comparison.with_ml_trades is not None
        assert comparison.net_delta is not None
        assert comparison.expectancy_r_delta is not None
        assert comparison.max_drawdown_delta is not None
        with_ml_net = comparison.with_ml_net
        baseline_net = comparison.baseline_net
        with_ml_expectancy = comparison.with_ml_expectancy_r
        baseline_expectancy = comparison.baseline_expectancy_r
        with_ml_dd = comparison.with_ml_max_drawdown
        baseline_dd = comparison.baseline_max_drawdown
        assert with_ml_net is not None
        assert baseline_net is not None
        assert with_ml_expectancy is not None
        assert baseline_expectancy is not None
        assert with_ml_dd is not None
        assert baseline_dd is not None
        assert comparison.net_delta == pytest.approx(with_ml_net - baseline_net)
        assert comparison.expectancy_r_delta == pytest.approx(
            with_ml_expectancy - baseline_expectancy
        )
        assert comparison.max_drawdown_delta == pytest.approx(with_ml_dd - baseline_dd)
        # Verdict and reasons must agree.
        if comparison.verdict == "accepted":
            assert comparison.reasons == []
            assert comparison.ml_accuracy >= 0.55
            assert comparison.net_delta > 0
            assert comparison.expectancy_r_delta > 0
        else:
            assert comparison.reasons
    finally:
        session.close()


def test_compare_ml_value_window_uses_costs_exit_policy_and_history(session_factory) -> None:
    session = session_factory()
    try:
        returns: list[float] = []
        for chunk in range(40):
            direction = 1.0 if chunk % 2 == 0 else -1.0
            returns.extend([0.002 * direction] * 12)
        bars = _bars(480, returns)
        _promote_model(session, bars, seed=22)
        signals = _momentum_signals(bars)

        history = bars[:240]
        window = bars[240:]
        costs = CostModel(contract_size=10_000.0, spread=0.002765)
        exit_policy = ExitPolicy(
            atr_period=14,
            atr_multiplier=1.0,
            take_profit_atr=2.0,
            max_hold_seconds=43_200,
        )

        comparison = compare_ml_value(
            session,
            symbol="EURUSD",
            timeframe="M1",
            bars=bars,
            strategy_signals=signals,
            evaluate_from_index=len(history),
            history_bars=history,
            costs=costs,
            exit_policy=exit_policy,
            min_samples=20,
            min_accuracy=0.5,
        )

        window_bars = [
            BacktestBar(
                time=bar["time"],
                open=float(bar["open"]),
                high=float(bar["high"]),
                low=float(bar["low"]),
                close=float(bar["close"]),
                volume=float(bar.get("volume", 0.0)),
            )
            for bar in window
        ]
        baseline_result = run_backtest(
            window_bars,
            signals[len(history) :],
            costs=costs,
            exit_policy=exit_policy,
        )
        baseline = calculate_metrics(
            baseline_result.trades,
            baseline_result.equity_curve,
            risk_per_trade=1.0,
        )

        assert comparison.baseline_net == pytest.approx(baseline.net_profit)
        assert comparison.baseline_trades == baseline.trade_count
        assert 0 < comparison.ml_samples <= len(window) - 1
    finally:
        session.close()


def test_compare_ml_value_keeps_exits_and_counts_entries(
    monkeypatch, session_factory
) -> None:
    session = session_factory()
    try:
        returns: list[float] = []
        for chunk in range(20):
            direction = 1.0 if chunk % 2 == 0 else -1.0
            returns.extend([0.002 * direction] * 4)
        bars = _bars(80, returns)
        signals = (
            ["none"] * 10
            + ["buy"]
            + ["none"] * 5
            + ["sell"]
            + ["none"] * 10
            + ["buy"]
            + ["none"] * 5
            + ["sell"]
            + ["none"] * 40
            + ["none"] * 6
        )
        assert len(signals) == len(bars)

        def fake_predict(
            db,
            *,
            symbol: str,
            timeframe: str,
            bars: list[dict[str, Any]],
            model_id: int | None = None,
        ):
            return Prediction(
                evaluated=True,
                side="buy",
                score=0.6,
                confidence=0.2,
                reason="fake",
            )

        monkeypatch.setattr(value_module, "predict_active", fake_predict)
        comparison = compare_ml_value(
            session,
            symbol="EURUSD",
            timeframe="M1",
            bars=bars,
            strategy_signals=signals,
            evaluate_from_index=0,
            history_bars=[],
            min_samples=1,
            min_accuracy=0.0,
            require_improvement=False,
        )

        assert comparison.with_ml_trades == comparison.baseline_trades
        assert comparison.ml_samples == 2
        assert comparison.ml_accuracy > 0.0
    finally:
        session.close()