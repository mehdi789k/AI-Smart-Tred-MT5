from __future__ import annotations

import difflib
from typing import Any

from sqlalchemy.orm import Session

from app.models.strategy import Strategy, StrategyVersion
from app.services.strategies import service as strategy_service


class StrategyCodeError(ValueError):
    pass


def _get_strategy(db: Session, strategy_id: int) -> Strategy:
    strategy = db.get(Strategy, strategy_id)
    if strategy is None:
        raise strategy_service.StrategyNotFoundError(strategy_id)
    return strategy


def _get_version(db: Session, strategy: Strategy, version: int) -> StrategyVersion:
    for item in strategy.versions:
        if item.version == version:
            return item
    raise StrategyCodeError(f"strategy version {version} not found")


def upload_code(
    db: Session,
    strategy_id: int,
    version: int,
    code: str,
    filename: str | None = None,
) -> dict[str, Any]:
    if not code.strip():
        raise StrategyCodeError("code must not be empty")
    if filename is not None and not filename.lower().endswith(".py"):
        raise StrategyCodeError("only .py files are accepted")

    strategy = _get_strategy(db, strategy_id)
    if version < 1:
        raise StrategyCodeError("version must be positive")

    if version > strategy.version:
        values = {
            "name": strategy.name,
            "type": strategy.type,
            "symbol": strategy.symbol,
            "timeframe": strategy.timeframe,
            "parameters": strategy.parameters,
            "enabled": strategy.enabled,
        }
        new_version = StrategyVersion(strategy_id=strategy.id, version=version, **values)
        new_version.code = code
        db.add(new_version)
        strategy.version = version
    else:
        target = _get_version(db, strategy, version)
        target.code = code

    db.commit()
    db.refresh(strategy)
    return {
        "strategy_id": strategy.id,
        "version": strategy.version,
        "code_version": version,
        "stored": True,
    }


def download_code(db: Session, strategy_id: int, version: int) -> str:
    strategy = _get_strategy(db, strategy_id)
    target = _get_version(db, strategy, version)
    if target.code is None:
        raise StrategyCodeError(f"strategy version {version} has no code")
    return target.code


def diff_codes(
    db: Session,
    strategy_id: int,
    version_from: int,
    version_to: int,
) -> dict[str, Any]:
    strategy = _get_strategy(db, strategy_id)
    old = _get_version(db, strategy, version_from).code or ""
    new = _get_version(db, strategy, version_to).code or ""
    diff = difflib.unified_diff(
        old.splitlines(keepends=True),
        new.splitlines(keepends=True),
        fromfile=f"v{version_from}",
        tofile=f"v{version_to}",
        lineterm="",
    )
    added: list[str] = []
    removed: list[str] = []
    for line in diff:
        if line.startswith("+") and not line.startswith("+++"):
            added.append(line[1:])
        elif line.startswith("-") and not line.startswith("---"):
            removed.append(line[1:])
    return {
        "from_version": version_from,
        "to_version": version_to,
        "added": added,
        "removed": removed,
        "has_changes": bool(added or removed),
    }