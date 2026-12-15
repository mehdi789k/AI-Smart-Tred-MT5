"""Explicit strategy/ML separation and composition transparency (P6-T3).

The combined score is never the only representation: each component keeps its
score, weight, and weighted contribution. When ML is a filter or unused, it is
reported but excluded from the total so its quality metric is never presented
as independent strategy performance.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.services.scoring import (
    ML_COMPONENTS,
    STRATEGY_COMPONENTS,
    ScoreResult,
)

ML_ROLES = ("component", "filter", "none")


class InvalidMLRoleError(ValueError):
    pass


@dataclass(frozen=True)
class ComponentContribution:
    key: str
    score: float
    weight: float
    weighted: float


@dataclass(frozen=True)
class SeparatedScore:
    strategy_score: float
    ml_score: float
    total: float
    strategy_contributions: tuple[ComponentContribution, ...]
    ml_contributions: tuple[ComponentContribution, ...]
    ml_role: str
    combination: str
    explanation: str
    ml_counts_toward_total: bool


def _group_sum(weights: dict[str, float], keys: tuple[str, ...]) -> float:
    return sum(weights.get(key, 0.0) for key in keys)


def separate_score(result: ScoreResult, *, ml_role: str = "component") -> SeparatedScore:
    """Split a scored result into transparent per-component contributions."""
    if ml_role not in ML_ROLES:
        raise InvalidMLRoleError(
            f"ml_role must be one of {ML_ROLES}, got {ml_role!r}"
        )

    weights = result.weights
    strategy_contributions = tuple(
        ComponentContribution(
            key=key,
            score=result.components[key],
            weight=weights.get(key, 0.0),
            weighted=weights.get(key, 0.0) * result.components[key],
        )
        for key in STRATEGY_COMPONENTS
    )
    ml_counts = ml_role == "component"
    ml_contributions = tuple(
        ComponentContribution(
            key=key,
            score=result.components[key],
            weight=weights.get(key, 0.0) if ml_counts else 0.0,
            weighted=(
                weights.get(key, 0.0) * result.components[key] if ml_counts else 0.0
            ),
        )
        for key in ML_COMPONENTS
    )

    strategy_weight_sum = _group_sum(weights, STRATEGY_COMPONENTS)
    ml_weight_sum = _group_sum(weights, ML_COMPONENTS)
    strategy_score = (
        sum(item.weighted for item in strategy_contributions) / strategy_weight_sum
        if strategy_weight_sum > 0
        else 0.0
    )
    ml_score = (
        sum(item.weighted for item in ml_contributions) / ml_weight_sum
        if ml_counts and ml_weight_sum > 0
        else result.ml_score
    )

    if ml_role == "component":
        total = result.score_total
        combination = "weighted_sum"
        explanation = (
            "Weighted sum of strategy and ML components "
            f"(strategy weight {strategy_weight_sum:.3f}, ML weight {ml_weight_sum:.3f}); "
            "ML contributes to the total."
        )
    elif ml_role == "filter":
        total = result.strategy_score
        combination = "strategy_only"
        explanation = (
            "ML is a filter: its score is reported as filter quality and is NOT "
            "part of the total; the total equals the strategy score. ML must not "
            "be read as independent strategy performance."
        )
    else:
        total = result.strategy_score
        combination = "strategy_only"
        explanation = (
            "ML is not used: the total equals the strategy score and ML "
            "components are reported for reference only."
        )

    return SeparatedScore(
        strategy_score=strategy_score,
        ml_score=ml_score,
        total=total,
        strategy_contributions=strategy_contributions,
        ml_contributions=ml_contributions,
        ml_role=ml_role,
        combination=combination,
        explanation=explanation,
        ml_counts_toward_total=ml_counts,
    )


__all__ = [
    "ComponentContribution",
    "InvalidMLRoleError",
    "ML_ROLES",
    "SeparatedScore",
    "separate_score",
]