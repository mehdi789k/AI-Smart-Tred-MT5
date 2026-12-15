"""Configurable strategy/ML scoring (P6-T1).

Components are explicitly mapped to 0..1 scores, weighted, and the weights must
sum to 1 (group totals and per-group shares are validated). Insufficient samples
zero the sample component and are reported instead of silently passing.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass, field

STRATEGY_COMPONENTS: tuple[str, ...] = (
    "expectancy_r",
    "profit_factor",
    "max_drawdown",
    "win_rate",
    "risk_adjusted",
    "sample_size",
    "cost_sensitivity",
    "freshness",
)

ML_COMPONENTS: tuple[str, ...] = (
    "ml_confidence",
    "ml_precision_recall",
    "ml_calibration",
    "ml_drift",
    "ml_sample_size",
    "ml_freshness",
)


def _clip01(value: float) -> float:
    return min(1.0, max(0.0, value))


def _isclose(value: float, target: float) -> bool:
    return math.isclose(value, target, rel_tol=0.0, abs_tol=1e-9)


@dataclass(frozen=True)
class StrategyMetrics:
    expectancy_r: float
    profit_factor: float | None
    max_drawdown_pct: float | None
    win_rate: float
    sharpe: float | None
    sortino: float | None
    trade_count: int
    # Net profit retained when costs are doubled (0..1).
    cost_sensitivity: float
    freshness_days: float | None


@dataclass(frozen=True)
class MLMetrics:
    confidence: float
    precision: float | None
    recall: float | None
    calibration_error: float | None
    drift: float | None
    sample_size: int
    freshness_days: float | None


@dataclass(frozen=True)
class ScoringWeights:
    strategy_total: float = 0.75
    ml_total: float = 0.25
    strategy_shares: Mapping[str, float] = field(
        default_factory=lambda: {
            "expectancy_r": 0.14,
            "profit_factor": 0.14,
            "max_drawdown": 0.14,
            "win_rate": 0.14,
            "risk_adjusted": 0.14,
            "sample_size": 0.10,
            "cost_sensitivity": 0.10,
            "freshness": 0.10,
        }
    )
    ml_shares: Mapping[str, float] = field(
        default_factory=lambda: {
            "ml_confidence": 0.15,
            "ml_precision_recall": 0.25,
            "ml_calibration": 0.15,
            "ml_drift": 0.15,
            "ml_sample_size": 0.15,
            "ml_freshness": 0.15,
        }
    )

    def __post_init__(self) -> None:
        if not _isclose(self.strategy_total + self.ml_total, 1.0):
            raise ValueError(
                "strategy_total + ml_total must sum to 1, got "
                f"{self.strategy_total + self.ml_total!r}"
            )
        missing_strategy = [key for key in STRATEGY_COMPONENTS if key not in self.strategy_shares]
        missing_ml = [key for key in ML_COMPONENTS if key not in self.ml_shares]
        if missing_strategy or missing_ml:
            raise ValueError(
                f"missing weight shares: strategy={missing_strategy} ml={missing_ml}"
            )
        if not _isclose(sum(self.strategy_shares.values()), 1.0):
            raise ValueError("strategy weight shares must sum to 1")
        if not _isclose(sum(self.ml_shares.values()), 1.0):
            raise ValueError("ml weight shares must sum to 1")

    def flat(self) -> dict[str, float]:
        weights: dict[str, float] = {}
        for key in STRATEGY_COMPONENTS:
            weights[key] = self.strategy_total * self.strategy_shares[key]
        for key in ML_COMPONENTS:
            weights[key] = self.ml_total * self.ml_shares[key]
        return weights


DEFAULT_WEIGHTS = ScoringWeights()


@dataclass(frozen=True)
class ScoringConfig:
    min_strategy_trades: int = 30
    min_ml_samples: int = 30
    max_freshness_days: float = 30.0
    max_drawdown_budget: float = 0.30
    max_calibration_error: float = 0.25
    max_drift: float = 0.20


DEFAULT_CONFIG = ScoringConfig()


@dataclass(frozen=True)
class ScoreResult:
    components: dict[str, float]
    weights: dict[str, float]
    score_total: float
    strategy_score: float
    ml_score: float
    insufficient: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()

    @property
    def score_components(self) -> dict[str, float]:
        return dict(self.components)


def _expectancy_score(expectancy_r: float) -> float:
    # +0.5R -> 1.0, -0.5R -> 0.0.
    return _clip01(0.5 + expectancy_r)


def _profit_factor_score(profit_factor: float | None) -> float:
    if profit_factor is None or profit_factor <= 0:
        return 0.0
    if profit_factor >= 3.0:
        return 1.0
    return math.log(profit_factor) / math.log(3.0)


def _drawdown_score(max_drawdown_pct: float | None, budget: float) -> float:
    if max_drawdown_pct is None:
        return 0.5  # unknown, neutral
    return 1.0 - _clip01(max_drawdown_pct / budget if budget > 0 else 1.0)


def _win_rate_score(win_rate: float) -> float:
    # 40% -> 0.0, 60% -> 1.0.
    return _clip01((win_rate - 0.40) / 0.20)


def _risk_score(value: float | None) -> float:
    if value is None:
        return 0.5  # unknown, neutral
    return _clip01(0.5 + value / 2.0)


def _sample_score(count: int, minimum: int) -> float:
    if count < minimum:
        return 0.0
    return _clip01(count / max(minimum * 2, 1))


def _freshness_score(freshness_days: float | None, max_days: float) -> float:
    if freshness_days is None:
        return 0.5  # unknown, neutral
    if max_days <= 0:
        return 0.0
    return 1.0 - _clip01(freshness_days / max_days)


def _risk_adjusted(sharpe: float | None, sortino: float | None) -> float | None:
    values = [value for value in (sharpe, sortino) if value is not None]
    if not values:
        return None
    return sum(values) / len(values)


def _ml_precision_recall(precision: float | None, recall: float | None) -> float | None:
    if precision is None or recall is None:
        return None
    denominator = precision + recall
    if denominator == 0:
        return 0.0
    return 2.0 * precision * recall / denominator


def score(
    strategy: StrategyMetrics,
    ml: MLMetrics,
    weights: ScoringWeights = DEFAULT_WEIGHTS,
    config: ScoringConfig = DEFAULT_CONFIG,
) -> ScoreResult:
    """Compute weighted strategy/ML components and the combined total."""
    flat_weights = weights.flat()
    components: dict[str, float] = {}
    insufficient: list[str] = []
    warnings: list[str] = []

    components["expectancy_r"] = _expectancy_score(strategy.expectancy_r)
    components["profit_factor"] = _profit_factor_score(strategy.profit_factor)
    components["max_drawdown"] = _drawdown_score(
        strategy.max_drawdown_pct, config.max_drawdown_budget
    )
    components["win_rate"] = _win_rate_score(strategy.win_rate)

    risk_value = _risk_adjusted(strategy.sharpe, strategy.sortino)
    if risk_value is None:
        warnings.append("risk_adjusted_missing")
    components["risk_adjusted"] = _risk_score(risk_value)

    if strategy.trade_count < config.min_strategy_trades:
        components["sample_size"] = 0.0
        insufficient.append("strategy_sample_size")
    else:
        components["sample_size"] = _sample_score(
            strategy.trade_count, config.min_strategy_trades
        )

    components["cost_sensitivity"] = _clip01(strategy.cost_sensitivity)
    components["freshness"] = _freshness_score(
        strategy.freshness_days, config.max_freshness_days
    )

    components["ml_confidence"] = _clip01(ml.confidence)

    precision_recall = _ml_precision_recall(ml.precision, ml.recall)
    if precision_recall is None:
        components["ml_precision_recall"] = 0.0
        insufficient.append("ml_precision_recall")
    else:
        components["ml_precision_recall"] = precision_recall

    if ml.calibration_error is None:
        components["ml_calibration"] = 0.0
        insufficient.append("ml_calibration")
    else:
        components["ml_calibration"] = 1.0 - _clip01(
            ml.calibration_error / config.max_calibration_error
            if config.max_calibration_error > 0
            else 1.0
        )

    if ml.drift is None:
        components["ml_drift"] = 0.0
        insufficient.append("ml_drift")
    else:
        components["ml_drift"] = 1.0 - _clip01(
            ml.drift / config.max_drift if config.max_drift > 0 else 1.0
        )

    if ml.sample_size < config.min_ml_samples:
        components["ml_sample_size"] = 0.0
        insufficient.append("ml_sample_size")
    else:
        components["ml_sample_size"] = _sample_score(
            ml.sample_size, config.min_ml_samples
        )

    components["ml_freshness"] = _freshness_score(
        ml.freshness_days, config.max_freshness_days
    )

    total = sum(flat_weights[key] * components[key] for key in flat_weights)
    strategy_weight_sum = sum(
        flat_weights[key] for key in STRATEGY_COMPONENTS
    )
    ml_weight_sum = sum(flat_weights[key] for key in ML_COMPONENTS)
    strategy_score = (
        sum(flat_weights[key] * components[key] for key in STRATEGY_COMPONENTS)
        / strategy_weight_sum
        if strategy_weight_sum > 0
        else 0.0
    )
    ml_score = (
        sum(flat_weights[key] * components[key] for key in ML_COMPONENTS)
        / ml_weight_sum
        if ml_weight_sum > 0
        else 0.0
    )

    return ScoreResult(
        components=components,
        weights=flat_weights,
        score_total=total,
        strategy_score=strategy_score,
        ml_score=ml_score,
        insufficient=tuple(insufficient),
        warnings=tuple(warnings),
    )


def score_from_backtest(
    metrics: object,
    ml: MLMetrics,
    *,
    cost_sensitivity: float,
    freshness_days: float | None,
    weights: ScoringWeights = DEFAULT_WEIGHTS,
    config: ScoringConfig = DEFAULT_CONFIG,
) -> ScoreResult:
    """Map a backtest metrics object onto :class:`StrategyMetrics`."""
    expectancy_r = getattr(metrics, "expectancy_r", None)
    if expectancy_r is None:
        expectancy_r = getattr(metrics, "expectancy", 0.0)
    strategy = StrategyMetrics(
        expectancy_r=float(expectancy_r),
        profit_factor=getattr(metrics, "profit_factor", None),
        max_drawdown_pct=getattr(metrics, "max_drawdown_pct", None),
        win_rate=float(getattr(metrics, "win_rate", 0.0)),
        sharpe=getattr(metrics, "sharpe", None),
        sortino=getattr(metrics, "sortino", None),
        trade_count=int(getattr(metrics, "trade_count", 0)),
        cost_sensitivity=cost_sensitivity,
        freshness_days=freshness_days,
    )
    return score(strategy, ml, weights=weights, config=config)


__all__ = [
    "DEFAULT_CONFIG",
    "DEFAULT_WEIGHTS",
    "ML_COMPONENTS",
    "STRATEGY_COMPONENTS",
    "MLMetrics",
    "ScoreResult",
    "ScoringConfig",
    "ScoringWeights",
    "StrategyMetrics",
    "score",
    "score_from_backtest",
]