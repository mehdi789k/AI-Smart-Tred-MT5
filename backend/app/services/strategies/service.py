from __future__ import annotations

from copy import deepcopy
from typing import Any

from sqlalchemy.orm import Session

from app.models.strategy import Strategy, StrategyVersion
from app.schemas.strategy import (
    StrategyCreate,
    StrategyResponse,
    StrategyUpdate,
    StrategyVersionResponse,
)
from app.services.strategies.registry import registry


class StrategyValidationError(ValueError):
    pass


class StrategyNotFoundError(LookupError):
    pass


def _validate(type_name: str, parameters: dict[str, Any]) -> None:
    try:
        strategy_cls = registry.get(type_name)
    except ValueError as exc:
        raise StrategyValidationError(str(exc)) from exc
    try:
        strategy_cls.validate_params(parameters)
    except ValueError as exc:
        raise StrategyValidationError(str(exc)) from exc


def _payload_values(payload: StrategyCreate | StrategyUpdate) -> dict[str, Any]:
    return {
        "name": payload.name,
        "type": payload.type,
        "symbol": payload.symbol,
        "timeframe": payload.timeframe,
        "parameters": deepcopy(payload.parameters),
        "enabled": payload.enabled,
        "allow_python_execution": payload.allow_python_execution,
    }


def _version_values(values: dict[str, Any]) -> dict[str, Any]:
    """StrategyVersion has no opt-in column; it inherits the strategy flag."""
    return {key: value for key, value in values.items() if key != "allow_python_execution"}


def _snapshot(strategy: Strategy) -> dict[str, Any]:
    return {
        "name": strategy.name,
        "type": strategy.type,
        "symbol": strategy.symbol,
        "timeframe": strategy.timeframe,
        "parameters": deepcopy(strategy.parameters),
        "enabled": strategy.enabled,
        "allow_python_execution": strategy.allow_python_execution,
    }


def create_strategy(
    db: Session,
    payload: StrategyCreate,
) -> StrategyResponse:
    _validate(payload.type, payload.parameters)
    values = _payload_values(payload)
    strategy = Strategy(**values, version=1)
    db.add(strategy)
    db.flush()
    db.add(StrategyVersion(strategy_id=strategy.id, version=1, **_version_values(values)))
    db.commit()
    db.refresh(strategy)
    return StrategyResponse.model_validate(strategy)


def get_strategy(db: Session, strategy_id: int) -> StrategyResponse:
    strategy = db.get(Strategy, strategy_id)
    if strategy is None:
        raise StrategyNotFoundError(strategy_id)
    return StrategyResponse.model_validate(strategy)


def list_strategies(db: Session) -> list[StrategyResponse]:
    strategies = db.query(Strategy).order_by(Strategy.id).all()
    return [StrategyResponse.model_validate(strategy) for strategy in strategies]


def update_strategy(
    db: Session,
    strategy_id: int,
    payload: StrategyUpdate,
) -> StrategyResponse:
    strategy = db.get(Strategy, strategy_id)
    if strategy is None:
        raise StrategyNotFoundError(strategy_id)
    _validate(payload.type, payload.parameters)

    values = _payload_values(payload)
    if _snapshot(strategy) == values:
        return StrategyResponse.model_validate(strategy)

    for key, value in values.items():
        setattr(strategy, key, value)
    strategy.version += 1
    db.add(
        StrategyVersion(
            strategy_id=strategy.id,
            version=strategy.version,
            **_version_values(values),
        )
    )
    db.commit()
    db.refresh(strategy)
    return StrategyResponse.model_validate(strategy)


def list_versions(db: Session, strategy_id: int) -> list[StrategyVersionResponse]:
    strategy = db.get(Strategy, strategy_id)
    if strategy is None:
        raise StrategyNotFoundError(strategy_id)
    return [StrategyVersionResponse.model_validate(version) for version in strategy.versions]


def delete_strategy(db: Session, strategy_id: int) -> None:
    strategy = db.get(Strategy, strategy_id)
    if strategy is None:
        raise StrategyNotFoundError(strategy_id)
    db.delete(strategy)
    db.commit()