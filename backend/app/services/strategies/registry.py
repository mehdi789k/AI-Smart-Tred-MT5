from __future__ import annotations

from typing import Any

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

    def metadata(self) -> list[dict[str, Any]]:
        result: list[dict[str, Any]] = []
        for strategy_cls in self.all():
            params = strategy_cls.default_params()
            result.append(
                {
                    "type": strategy_cls.kind,
                    "label": strategy_cls.name,
                    "parameters": params,
                    "warmup_bars": strategy_cls.warmup_bars(params),
                }
            )
        return result


registry = StrategyRegistry()