from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from app.services.backtest.costs import CostModel, apply_costs

Side = Literal["long", "short"]
Signal = Literal["buy", "sell", "none"]


@dataclass(frozen=True)
class BacktestBar:
    time: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float = 0.0


@dataclass(frozen=True)
class BacktestTrade:
    side: Side
    entry_time: datetime
    entry_price: float
    exit_time: datetime
    exit_price: float
    bars_held: int
    gross_pnl: float
    contract_size: float
    costs: float
    net_pnl: float


@dataclass(frozen=True)
class BacktestResult:
    trades: tuple[BacktestTrade, ...]
    equity_curve: tuple[tuple[datetime, float], ...]
    final_equity: float
    assumptions: dict[str, object]


@dataclass(frozen=True)
class _Position:
    side: Side
    entry_time: datetime
    entry_price: float
    entry_index: int


def _normalize_signal(signal: object) -> Signal:
    value = str(signal).strip().lower()
    if value in {"buy", "sell", "none"}:
        return value  # type: ignore[return-value]
    if value in {"long", "short"}:
        return "buy" if value == "long" else "sell"
    raise ValueError(f"unsupported signal: {signal!r}")


def _equity(position: _Position | None, realized: float, close: float) -> float:
    if position is None:
        return 1.0 + realized
    if position.side == "long":
        return 1.0 + realized + (close - position.entry_price)
    return 1.0 + realized + (position.entry_price - close)


def _assumptions(costs: CostModel) -> dict[str, object]:
    return {
        "signal_timing": "close_of_bar_t",
        "entry_fill": "next_bar_open",
        "exit_fill": "next_bar_open_or_final_close",
        "position_size": 1.0,
        "costs": {
            "contract_size": costs.contract_size,
            "spread": costs.spread,
            "commission": costs.commission,
            "swap": costs.swap,
            "slippage": costs.slippage,
        },
        "price_source": "bar.open/bar.close",
    }


def run_backtest(
    bars: Sequence[BacktestBar],
    signals: Sequence[object],
    costs: CostModel | None = None,
) -> BacktestResult:
    if len(bars) != len(signals):
        raise ValueError("bars and signals must have the same length")
    cost_model = costs if costs is not None else CostModel()
    if not bars:
        return BacktestResult((), (), 1.0, _assumptions(cost_model))

    pairs = sorted(zip(bars, signals, strict=False), key=lambda pair: pair[0].time)
    ordered_bars = [bar for bar, _ in pairs]
    ordered_signals = [_normalize_signal(signal) for _, signal in pairs]

    if len({bar.time for bar in ordered_bars}) != len(ordered_bars):
        raise ValueError("bar times must be unique")

    position: _Position | None = None
    realized = 0.0
    trades: list[BacktestTrade] = []
    equity_curve: list[tuple[datetime, float]] = []
    pending: tuple[Literal["enter", "exit"], Side] | None = None

    def close_position(
        exit_time: datetime,
        exit_price: float,
        exit_index: int,
        cost_model: CostModel,
    ) -> None:
        nonlocal position, realized
        if position is None:
            return
        result = apply_costs(
            position.side,
            position.entry_price,
            exit_price,
            cost_model,
        )
        trades.append(
            BacktestTrade(
                side=position.side,
                entry_time=position.entry_time,
                entry_price=position.entry_price,
                exit_time=exit_time,
                exit_price=exit_price,
                bars_held=exit_index - position.entry_index,
                gross_pnl=result.gross_pnl,
                contract_size=cost_model.contract_size,
                costs=result.costs,
                net_pnl=result.net_pnl,
            )
        )
        realized += result.net_pnl
        position = None

    for index, bar in enumerate(ordered_bars):
        if pending is not None:
            action, side = pending
            pending = None
            if action == "enter":
                position = _Position(
                    side=side,
                    entry_time=bar.time,
                    entry_price=bar.open,
                    entry_index=index,
                )
            else:
                close_position(bar.time, bar.open, index, cost_model)

        if index < len(ordered_bars) - 1:
            signal = ordered_signals[index]
            if position is None:
                if signal == "buy":
                    pending = ("enter", "long")
                elif signal == "sell":
                    pending = ("enter", "short")
            elif (position.side == "long" and signal == "sell") or (
                position.side == "short" and signal == "buy"
            ):
                pending = ("exit", "long")

        equity_curve.append((bar.time, _equity(position, realized, bar.close)))

    if position is not None:
        close_position(
            ordered_bars[-1].time,
            ordered_bars[-1].close,
            len(ordered_bars) - 1,
            cost_model,
        )
        equity_curve[-1] = (ordered_bars[-1].time, 1.0 + realized)

    return BacktestResult(
        trades=tuple(trades),
        equity_curve=tuple(equity_curve),
        final_equity=1.0 + realized,
        assumptions=_assumptions(cost_model),
    )