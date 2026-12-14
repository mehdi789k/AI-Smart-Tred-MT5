from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Mapping, Sequence
from typing import Any, ClassVar

from app.services.backtest.engine import BacktestBar


class BaseStrategy(ABC):
    name: ClassVar[str]
    kind: ClassVar[str]

    @classmethod
    def default_params(cls) -> dict[str, Any]:
        raise NotImplementedError

    @classmethod
    def validate_params(cls, params: Mapping[str, Any]) -> None:
        missing = set(cls.default_params()) - set(params)
        if missing:
            raise ValueError(f"missing parameters: {sorted(missing)}")

    @classmethod
    def warmup_bars(cls, params: Mapping[str, Any]) -> int:
        return 0

    @classmethod
    @abstractmethod
    def generate_signals(
        cls,
        bars: Sequence[BacktestBar],
        params: Mapping[str, Any],
    ) -> list[str]:
        raise NotImplementedError