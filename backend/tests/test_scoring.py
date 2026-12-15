from __future__ import annotations

from typing import cast

import pytest
from app.services.scoring import (
    DEFAULT_WEIGHTS,
    ML_COMPONENTS,
    STRATEGY_COMPONENTS,
    MLMetrics,
    ScoringWeights,
    StrategyMetrics,
    score,
)


def _strategy(**overrides: object) -> StrategyMetrics:
    values: dict[str, object] = dict(
        expectancy_r=0.40,
        profit_factor=2.0,
        max_drawdown_pct=0.10,
        win_rate=0.55,
        sharpe=1.2,
        sortino=1.5,
        trade_count=200,
        cost_sensitivity=0.70,
        freshness_days=2.0,
    )
    values.update(overrides)
    return StrategyMetrics(
        expectancy_r=float(cast(float, values["expectancy_r"])),
        profit_factor=cast(float | None, values["profit_factor"]),
        max_drawdown_pct=cast(float | None, values["max_drawdown_pct"]),
        win_rate=float(cast(float, values["win_rate"])),
        sharpe=cast(float | None, values["sharpe"]),
        sortino=cast(float | None, values["sortino"]),
        trade_count=int(cast(int, values["trade_count"])),
        cost_sensitivity=float(cast(float, values["cost_sensitivity"])),
        freshness_days=cast(float | None, values["freshness_days"]),
    )


def _ml(**overrides: object) -> MLMetrics:
    values: dict[str, object] = dict(
        confidence=0.70,
        precision=0.65,
        recall=0.60,
        calibration_error=0.05,
        drift=0.05,
        sample_size=500,
        freshness_days=2.0,
    )
    values.update(overrides)
    return MLMetrics(
        confidence=float(cast(float, values["confidence"])),
        precision=cast(float | None, values["precision"]),
        recall=cast(float | None, values["recall"]),
        calibration_error=cast(float | None, values["calibration_error"]),
        drift=cast(float | None, values["drift"]),
        sample_size=int(cast(int, values["sample_size"])),
        freshness_days=cast(float | None, values["freshness_days"]),
    )


def _weights_with_strategy_share(key: str, value: float) -> ScoringWeights:
    shares = dict(DEFAULT_WEIGHTS.strategy_shares)
    rest = sum(share for name, share in shares.items() if name != key)
    shares[key] = value
    for name in shares:
        if name != key:
            shares[name] = shares[name] * (1.0 - value) / rest
    return ScoringWeights(strategy_shares=shares)


def test_weights_must_sum_to_one() -> None:
    with pytest.raises(ValueError):
        ScoringWeights(strategy_total=0.8, ml_total=0.1)
    with pytest.raises(ValueError):
        ScoringWeights(
            strategy_shares={**DEFAULT_WEIGHTS.strategy_shares, "freshness": 0.5}
        )
    with pytest.raises(ValueError):
        ScoringWeights(
            ml_shares={**DEFAULT_WEIGHTS.ml_shares, "ml_drift": 0.5}
        )
    assert abs(sum(DEFAULT_WEIGHTS.flat().values()) - 1.0) < 1e-9


def test_insufficient_samples_zero_components_and_penalize_total() -> None:
    full = score(_strategy(), _ml())
    assert full.insufficient == ()
    assert full.components["sample_size"] > 0.0
    assert full.components["ml_sample_size"] > 0.0

    thin = score(_strategy(trade_count=5), _ml(sample_size=5))
    assert "strategy_sample_size" in thin.insufficient
    assert "ml_sample_size" in thin.insufficient
    assert thin.components["sample_size"] == 0.0
    assert thin.components["ml_sample_size"] == 0.0
    assert thin.score_total < full.score_total
    # Total stays in range and components are all 0..1.
    assert 0.0 <= thin.score_total <= 1.0
    assert all(0.0 <= value <= 1.0 for value in thin.components.values())


def test_missing_ml_quality_metrics_are_reported_not_silenced() -> None:
    result = score(_strategy(), _ml(precision=None, recall=None, drift=None))
    assert "ml_precision_recall" in result.insufficient
    assert "ml_drift" in result.insufficient
    assert result.components["ml_precision_recall"] == 0.0
    assert result.components["ml_drift"] == 0.0


def test_stable_scales_and_component_ranges() -> None:
    first = score(_strategy(), _ml())
    second = score(_strategy(), _ml())
    assert first.score_total == pytest.approx(second.score_total)
    assert first.score_components == first.components
    assert set(first.components) == set(STRATEGY_COMPONENTS) | set(ML_COMPONENTS)


def test_score_from_backtest_maps_metrics() -> None:
    from types import SimpleNamespace

    from app.services.scoring import score_from_backtest

    metrics = SimpleNamespace(
        expectancy_r=0.30,
        expectancy=0.30,
        profit_factor=1.8,
        max_drawdown_pct=0.12,
        win_rate=0.52,
        sharpe=1.0,
        sortino=1.3,
        trade_count=120,
    )
    result = score_from_backtest(
        metrics,
        _ml(),
        cost_sensitivity=0.80,
        freshness_days=1.0,
    )
    expected = score(
        _strategy(
            expectancy_r=0.30,
            profit_factor=1.8,
            max_drawdown_pct=0.12,
            win_rate=0.52,
            sharpe=1.0,
            sortino=1.3,
            trade_count=120,
            cost_sensitivity=0.80,
            freshness_days=1.0,
        ),
        _ml(),
    )
    assert result.score_total == pytest.approx(expected.score_total)
    assert result.components["sample_size"] > 0.0


def test_changing_one_weight_changes_total() -> None:
    base = score(_strategy(), _ml())
    reweighted = score(
        _strategy(),
        _ml(),
        weights=_weights_with_strategy_share("expectancy_r", 0.40),
    )
    assert reweighted.score_total != pytest.approx(base.score_total)
    # Weights still valid and summing to one after the override.
    assert abs(sum(reweighted.weights.values()) - 1.0) < 1e-9
    assert reweighted.weights["expectancy_r"] > base.weights["expectancy_r"]