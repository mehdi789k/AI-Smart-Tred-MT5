from __future__ import annotations

from app.services.strategies.base import BaseStrategy


class StrategyRegistry:
    def __init__(self) -> None:
        self._classes: dict[str, type[BaseStrategy]] = {}

    def register(self, strategy_cls: type[BaseStrategy]) -> type[BaseStrategy]:
        self._classes[strategy_cls.kind] = strategy_cls
        return strategy_cls

    def get(self, kind: str) -> type[BaseStrategy]:
        try:
            return self._classes[kind]
        except KeyError as exc:
            raise ValueError(f"unknown strategy: {kind!r}") from exc

    def all(self) -> list[type[BaseStrategy]]:
        return [self._classes[kind] for kind in sorted(self._classes)]


registry = StrategyRegistry()