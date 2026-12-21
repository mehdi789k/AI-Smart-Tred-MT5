from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from typing import Any, Literal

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
    stop_loss: float | None = None
    take_profit: float | None = None
    max_hold_until: datetime | None = None


@dataclass(frozen=True)
class ExitPolicy:
    """Exit parameters mirrored from the saved Strategy row.

    The live worker derives the same defaults from the strategy parameters
    (ATR period/multiplier, target multiple, max-hold bars). Storing the tested
    values in the row keeps the historical exit policy identical to live.
    """

    atr_period: int = 14
    atr_multiplier: float = 1.0
    take_profit_atr: float = 2.0
    max_hold_seconds: int | None = None


_EXIT_POLICY_KEYS = frozenset(
    {"atr_period", "atr_multiplier", "take_profit_atr", "max_hold_bars"}
)
_REQUIRED_EXIT_KEYS = (
    "atr_period",
    "atr_multiplier",
    "take_profit_atr",
    "max_hold_bars",
)
_TIMEFRAME_SECONDS = {
    "M1": 60,
    "M5": 300,
    "M15": 900,
    "M30": 1800,
    "H1": 3600,
    "H4": 14400,
    "D1": 86400,
    "W1": 604800,
    "MN1": 2592000,
}


def exit_policy_from_params(
    params: Mapping[str, Any],
    timeframe: str,
) -> ExitPolicy | None:
    """Build the exit policy from strategy parameters, or None for signal-only.

    Partial policies are rejected instead of silently falling back to
    dangerous defaults; a strategy that stores exit keys must store all of them.
    """
    if not any(key in params for key in _EXIT_POLICY_KEYS):
        return None
    missing = [key for key in _REQUIRED_EXIT_KEYS if key not in params]
    if missing:
        raise ValueError(f"exit policy missing keys: {', '.join(missing)}")
    try:
        period_seconds = _TIMEFRAME_SECONDS[timeframe]
    except KeyError as exc:
        raise ValueError(f"unsupported timeframe: {timeframe}") from exc

    atr_period = int(params["atr_period"])
    atr_multiplier = float(params["atr_multiplier"])
    take_profit_atr = float(params["take_profit_atr"])
    max_hold_bars = int(params["max_hold_bars"])
    if atr_period <= 0:
        raise ValueError("atr_period must be positive")
    if atr_multiplier <= 0:
        raise ValueError("atr_multiplier must be positive")
    if take_profit_atr <= 0:
        raise ValueError("take_profit_atr must be positive")
    if max_hold_bars <= 0:
        raise ValueError("max_hold_bars must be positive")

    return ExitPolicy(
        atr_period=atr_period,
        atr_multiplier=atr_multiplier,
        take_profit_atr=take_profit_atr,
        max_hold_seconds=max_hold_bars * period_seconds,
    )


def _atr(bars: list[BacktestBar], period: int) -> float | None:
    if period <= 0 or len(bars) < period + 1:
        return None
    true_ranges: list[float] = []
    for previous, current in zip(bars[-period - 1 :], bars[-period:], strict=False):
        true_ranges.append(
            max(
                current.high - current.low,
                abs(current.high - previous.close),
                abs(current.low - previous.close),
            )
        )
    return sum(true_ranges) / len(true_ranges)


@dataclass(frozen=True)
class _EntryPlan:
    side: Side
    stop_loss: float | None
    take_profit: float | None
    max_hold_seconds: int | None


def _build_entry_plan(
    bars: Sequence[BacktestBar],
    signal_index: int,
    side: Side,
    policy: ExitPolicy | None,
) -> _EntryPlan:
    if policy is None:
        return _EntryPlan(
            side=side,
            stop_loss=None,
            take_profit=None,
            max_hold_seconds=None,
        )
    last = bars[signal_index]
    atr = _atr(list(bars[: signal_index + 1]), policy.atr_period)
    rng = max(last.high - last.low, abs(last.close) * 0.0001, 1e-12)
    stop_distance = atr * policy.atr_multiplier if atr is not None else rng
    side_sign = 1.0 if side == "long" else -1.0
    return _EntryPlan(
        side=side,
        stop_loss=last.close - side_sign * stop_distance,
        take_profit=last.close + side_sign * stop_distance * policy.take_profit_atr,
        max_hold_seconds=policy.max_hold_seconds,
    )


def _check_bar_exit(
    position: _Position,
    bar: BacktestBar,
    policy: ExitPolicy | None,
) -> tuple[float | None, str | None]:
    """Conservative intrabar exit check; a both-hit bar assumes the stop."""
    if policy is None:
        return None, None

    if position.side == "long":
        if position.stop_loss is not None and bar.low <= position.stop_loss:
            return min(bar.open, position.stop_loss), "stop_loss"
        if position.take_profit is not None and bar.high >= position.take_profit:
            return max(bar.open, position.take_profit), "take_profit"
    else:
        if position.stop_loss is not None and bar.high >= position.stop_loss:
            return max(bar.open, position.stop_loss), "stop_loss"
        if position.take_profit is not None and bar.low <= position.take_profit:
            return min(bar.open, position.take_profit), "take_profit"

    if position.max_hold_until is not None and bar.time >= position.max_hold_until:
        return bar.open, "max_hold"
    return None, None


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


def _assumptions(
    costs: CostModel,
    exit_policy: ExitPolicy | None = None,
) -> dict[str, object]:
    return {
        "signal_timing": "close_of_bar_t",
        "entry_fill": "next_bar_open",
        "exit_fill": "next_bar_open_or_final_close",
        "position_size": 1.0,
        "exit_policy": {
            "engine": "next_bar_open_or_final_close",
            "strategy": asdict(exit_policy) if exit_policy else None,
        },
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
    exit_policy: ExitPolicy | None = None,
) -> BacktestResult:
    if len(bars) != len(signals):
        raise ValueError("bars and signals must have the same length")
    cost_model = costs if costs is not None else CostModel()
    if not bars:
        return BacktestResult((), (), 1.0, _assumptions(cost_model, exit_policy))

    pairs = sorted(zip(bars, signals, strict=False), key=lambda pair: pair[0].time)
    ordered_bars = [bar for bar, _ in pairs]
    ordered_signals = [_normalize_signal(signal) for _, signal in pairs]

    if len({bar.time for bar in ordered_bars}) != len(ordered_bars):
        raise ValueError("bar times must be unique")

    position: _Position | None = None
    realized = 0.0
    trades: list[BacktestTrade] = []
    equity_curve: list[tuple[datetime, float]] = []
    pending: tuple[Literal["enter", "exit"], Side, _EntryPlan | None] | None = None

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
            action, side, plan = pending
            pending = None
            if action == "enter":
                assert plan is not None
                position = _Position(
                    side=side,
                    entry_time=bar.time,
                    entry_price=bar.open,
                    entry_index=index,
                    stop_loss=plan.stop_loss,
                    take_profit=plan.take_profit,
                    max_hold_until=(
                        bar.time + timedelta(seconds=plan.max_hold_seconds)
                        if plan.max_hold_seconds is not None
                        else None
                    ),
                )
            else:
                close_position(bar.time, bar.open, index, cost_model)

        if position is not None:
            exit_price, _reason = _check_bar_exit(position, bar, exit_policy)
            if exit_price is not None:
                close_position(bar.time, exit_price, index, cost_model)
                position = None
                equity_curve.append((bar.time, _equity(None, realized, bar.close)))
                continue

        if index < len(ordered_bars) - 1:
            signal = ordered_signals[index]
            if position is None:
                if signal == "buy":
                    pending = (
                        "enter",
                        "long",
                        _build_entry_plan(ordered_bars, index, "long", exit_policy),
                    )
                elif signal == "sell":
                    pending = (
                        "enter",
                        "short",
                        _build_entry_plan(ordered_bars, index, "short", exit_policy),
                    )
            elif (position.side == "long" and signal == "sell") or (
                position.side == "short" and signal == "buy"
            ):
                pending = ("exit", position.side, None)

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
        assumptions=_assumptions(cost_model, exit_policy),
    )