from __future__ import annotations

from dataclasses import asdict
from datetime import UTC, datetime
from typing import Any, Literal, cast

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.backtest import BacktestEquityPoint, BacktestRun, BacktestTrade
from app.models.bar import Bar
from app.models.strategy import Strategy
from app.models.symbol import Symbol
from app.schemas.backtest import (
    BacktestCreate,
    BacktestEquityPointResponse,
    BacktestRunDetail,
    BacktestRunSummary,
    BacktestTradeResponse,
)
from app.services.backtest.costs import CostModel
from app.services.backtest.engine import (
    BacktestBar,
    BacktestResult,
    ExitPolicy,
    exit_policy_from_params,
    run_backtest,
)
from app.services.strategies.registry import registry


class BacktestValidationError(ValueError):
    pass


class StrategyNotFoundError(LookupError):
    pass


def _utc_naive(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC).replace(tzinfo=None)
    return value.astimezone(UTC).replace(tzinfo=None)


def _bars_for(
    db: Session,
    symbol: str,
    timeframe: str,
    start_time: datetime,
    end_time: datetime,
) -> list[BacktestBar]:
    symbol_row = db.execute(
        select(Symbol).where(Symbol.mt5_symbol == symbol)
    ).scalar_one_or_none()
    if symbol_row is None:
        raise BacktestValidationError(f"unknown symbol: {symbol}")

    start_naive = _utc_naive(start_time)
    end_naive = _utc_naive(end_time)
    rows = db.execute(
        select(Bar)
        .where(Bar.symbol_id == symbol_row.id, Bar.timeframe == timeframe)
        .order_by(Bar.utc_time)
    ).scalars().all()

    selected: list[BacktestBar] = []
    for row in rows:
        bar_time = row.utc_time
        if not start_naive <= _utc_naive(bar_time) <= end_naive:
            continue
        selected.append(
            BacktestBar(
                time=bar_time,
                open=row.open,
                high=row.high,
                low=row.low,
                close=row.close,
                volume=row.volume,
            )
        )

    if not selected:
        raise BacktestValidationError(
            f"no bars found for {symbol} {timeframe} in the requested range"
        )
    return selected


def _cost_model(payload: BacktestCreate) -> CostModel:
    if payload.contract_size <= 0:
        raise BacktestValidationError("contract_size must be positive")
    if payload.spread < 0 or payload.commission < 0 or payload.swap < 0 or payload.slippage < 0:
        raise BacktestValidationError("costs must be non-negative")
    return CostModel(
        contract_size=payload.contract_size,
        spread=payload.spread,
        commission=payload.commission,
        swap=payload.swap,
        slippage=payload.slippage,
    )


def _signals(
    strategy: Strategy,
    bars: list[BacktestBar],
    payload: BacktestCreate,
) -> list[str]:
    if payload.signal_source == "external":
        if not payload.external_signals:
            raise BacktestValidationError("external signals are required")
        by_time: dict[datetime, str] = {}
        for item in payload.external_signals:
            key = _utc_naive(item.time)
            if key in by_time:
                raise BacktestValidationError("duplicate external signal time")
            by_time[key] = item.signal

        signals: list[str] = []
        for bar in bars:
            key = _utc_naive(bar.time)
            if key not in by_time:
                raise BacktestValidationError(
                    f"missing external signal for {bar.time.isoformat()}"
                )
            signals.append(by_time[key])
        return signals

    strategy_cls = registry.get(strategy.type)
    strategy_cls.validate_params(strategy.parameters)
    return strategy_cls.generate_signals(bars, strategy.parameters)


def _assumptions(
    payload: BacktestCreate,
    bars: list[BacktestBar],
    result: BacktestResult,
    exit_policy: ExitPolicy | None,
) -> dict[str, Any]:
    return {
        "signal_source": payload.signal_source,
        "external_signals": [item.model_dump(mode="json") for item in payload.external_signals],
        "data_range": {
            "start": payload.start_time.isoformat(),
            "end": payload.end_time.isoformat(),
        },
        "bar_count": len(bars),
        "exit_policy": {
            "engine": "next_bar_open_or_final_close",
            "strategy": asdict(exit_policy) if exit_policy else None,
        },
        "engine_assumptions": result.assumptions,
    }


def _metrics(result: BacktestResult) -> tuple[float, int, float | None]:
    trades = result.trades
    net_profit = sum(trade.net_pnl for trade in trades)
    wins = sum(1 for trade in trades if trade.net_pnl > 0)
    win_rate = wins / len(trades) if trades else None
    return net_profit, len(trades), win_rate


def _persist(
    db: Session,
    payload: BacktestCreate,
    bars: list[BacktestBar],
    result: BacktestResult,
    exit_policy: ExitPolicy | None,
) -> BacktestRunDetail:
    net_profit, trade_count, win_rate = _metrics(result)
    run = BacktestRun(
        strategy_id=payload.strategy_id,
        symbol=payload.symbol,
        timeframe=payload.timeframe,
        start_time=payload.start_time,
        end_time=payload.end_time,
        status="succeeded",
        final_equity=result.final_equity,
        trade_count=trade_count,
        win_rate=win_rate,
        net_profit=net_profit,
        assumptions=_assumptions(payload, bars, result, exit_policy),
        error=None,
    )
    db.add(run)
    db.flush()

    for index, trade in enumerate(result.trades, start=1):
        db.add(
            BacktestTrade(
                run_id=run.id,
                trade_index=index,
                side=trade.side,
                entry_time=trade.entry_time,
                entry_price=trade.entry_price,
                exit_time=trade.exit_time,
                exit_price=trade.exit_price,
                bars_held=trade.bars_held,
                gross_pnl=trade.gross_pnl,
                contract_size=trade.contract_size,
                costs=trade.costs,
                net_pnl=trade.net_pnl,
            )
        )

    for point_time, equity in result.equity_curve:
        db.add(
            BacktestEquityPoint(
                run_id=run.id,
                time=point_time,
                equity=equity,
            )
        )

    db.commit()
    db.refresh(run)
    return _detail(run)


def _detail(run: BacktestRun) -> BacktestRunDetail:
    return BacktestRunDetail(
        id=run.id,
        strategy_id=run.strategy_id,
        symbol=run.symbol,
        timeframe=run.timeframe,
        start_time=run.start_time,
        end_time=run.end_time,
        status=cast(
            Literal["running", "succeeded", "failed"], run.status
        ),
        final_equity=run.final_equity,
        trade_count=run.trade_count,
        win_rate=run.win_rate,
        net_profit=run.net_profit,
        assumptions=run.assumptions or {},
        error=run.error,
        created_at=run.created_at,
        updated_at=run.updated_at,
        trades=[
            BacktestTradeResponse(
                side=cast(Literal["long", "short"], trade.side),
                entry_time=trade.entry_time,
                entry_price=trade.entry_price,
                exit_time=trade.exit_time,
                exit_price=trade.exit_price,
                bars_held=trade.bars_held,
                gross_pnl=trade.gross_pnl,
                contract_size=trade.contract_size,
                costs=trade.costs,
                net_pnl=trade.net_pnl,
            )
            for trade in run.trades
        ],
        equity_curve=[
            BacktestEquityPointResponse(time=point.time, equity=point.equity)
            for point in run.equity_points
        ],
    )


def _summary(run: BacktestRun) -> BacktestRunSummary:
    return BacktestRunSummary(
        id=run.id,
        strategy_id=run.strategy_id,
        symbol=run.symbol,
        timeframe=run.timeframe,
        start_time=run.start_time,
        end_time=run.end_time,
        status=cast(
            Literal["running", "succeeded", "failed"], run.status
        ),
        final_equity=run.final_equity,
        trade_count=run.trade_count,
        win_rate=run.win_rate,
        net_profit=run.net_profit,
        assumptions=run.assumptions or {},
        error=run.error,
        created_at=run.created_at,
        updated_at=run.updated_at,
    )


def create_backtest(
    db: Session,
    payload: BacktestCreate,
) -> BacktestRunDetail:
    strategy = db.get(Strategy, payload.strategy_id)
    if strategy is None:
        raise StrategyNotFoundError(payload.strategy_id)

    bars = _bars_for(db, payload.symbol, payload.timeframe, payload.start_time, payload.end_time)
    cost_model = _cost_model(payload)
    signals = _signals(strategy, bars, payload)
    try:
        exit_policy = exit_policy_from_params(strategy.parameters or {}, payload.timeframe)
    except ValueError as exc:
        raise BacktestValidationError(str(exc)) from exc
    result: BacktestResult = run_backtest(bars, signals, cost_model, exit_policy)
    return _persist(db, payload, bars, result, exit_policy)


def list_runs(db: Session) -> list[BacktestRunSummary]:
    runs = db.execute(
        select(BacktestRun).order_by(BacktestRun.id.desc())
    ).scalars().all()
    return [_summary(run) for run in runs]


def get_run(db: Session, run_id: int) -> BacktestRunDetail:
    run = db.get(BacktestRun, run_id)
    if run is None:
        raise LookupError(run_id)
    return _detail(run)


def delete_run(db: Session, run_id: int) -> None:
    run = db.get(BacktestRun, run_id)
    if run is None:
        raise LookupError(run_id)
    db.delete(run)
    db.commit()