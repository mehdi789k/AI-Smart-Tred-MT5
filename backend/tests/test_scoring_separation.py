from __future__ import annotations

from typing import cast

import pytest
from app.services.scoring import (
    MLMetrics,
    StrategyMetrics,
    score,
)
from app.services.scoring_separation import separate_score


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


def test_neutral_ml_does_not_change_strategy_score() -> None:
    strong = score(_strategy(), _ml())
    neutral = score(
        _strategy(),
        _ml(
            confidence=0.50,
            precision=0.50,
            recall=0.50,
            calibration_error=0.25,
            drift=0.20,
        ),
    )
    # The strategy score depends only on strategy components.
    assert strong.strategy_score == pytest.approx(neutral.strategy_score)
    # The combined total is allowed to differ, but never masquerades as strategy.
    assert strong.score_total != pytest.approx(neutral.score_total)


def test_filter_role_excludes_ml_from_total() -> None:
    result = score(_strategy(), _ml())
    separated = separate_score(result, ml_role="filter")

    assert separated.ml_role == "filter"
    assert separated.combination == "strategy_only"
    assert separated.ml_counts_toward_total is False
    assert separated.total == pytest.approx(separated.strategy_score)
    assert all(item.weight == 0.0 for item in separated.ml_contributions)
    assert all(item.weighted == 0.0 for item in separated.ml_contributions)
    assert "filter" in separated.explanation.lower()
    assert "not" in separated.explanation.lower()
    # Strategy contributions still reconcile with the strategy score.
    strategy_weight_sum = sum(item.weight for item in separated.strategy_contributions)
    assert sum(item.weighted for item in separated.strategy_contributions) == (
        pytest.approx(strategy_weight_sum * separated.strategy_score)
    )


def test_component_role_keeps_weighted_total_and_contributions() -> None:
    result = score(_strategy(), _ml())
    separated = separate_score(result, ml_role="component")

    assert separated.ml_counts_toward_total is True
    assert separated.total == pytest.approx(result.score_total)
    assert separated.combination == "weighted_sum"

    total_contribution = sum(item.weighted for item in separated.strategy_contributions) + sum(
        item.weighted for item in separated.ml_contributions
    )
    assert total_contribution == pytest.approx(separated.total)
    assert all(item.weight > 0.0 for item in separated.ml_contributions)


def test_none_role_reports_ml_without_using_it() -> None:
    result = score(_strategy(), _ml())
    separated = separate_score(result, ml_role="none")

    assert separated.ml_counts_toward_total is False
    assert separated.total == pytest.approx(separated.strategy_score)
    assert separated.ml_score == pytest.approx(result.ml_score)
    assert any(item.score > 0.0 for item in separated.ml_contributions)
    assert "not used" in separated.explanation.lower()


def test_invalid_role_rejected() -> None:
    result = score(_strategy(), _ml())
    with pytest.raises(ValueError):
        separate_score(result, ml_role="performance")  # type: ignore[arg-type]