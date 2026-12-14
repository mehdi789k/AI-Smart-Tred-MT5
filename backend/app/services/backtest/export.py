from __future__ import annotations

import csv
import math
from collections.abc import Mapping, Sequence
from dataclasses import asdict
from datetime import datetime
from io import StringIO
from typing import cast

from app.services.backtest.engine import BacktestTrade
from app.services.backtest.metrics import BacktestMetrics


def _json_safe(value: object) -> object:
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, datetime):
        return value.isoformat()
    return value


def _r_multiple(net_pnl: float, risk_per_trade: float | None) -> float | None:
    if risk_per_trade is None or risk_per_trade <= 0:
        return None
    return net_pnl / risk_per_trade


def trades_to_csv(
    trades: Sequence[BacktestTrade],
    *,
    risk_per_trade: float | None = None,
) -> str:
    if risk_per_trade is not None and risk_per_trade <= 0:
        raise ValueError("risk_per_trade must be positive")

    fieldnames = [
        "trade_index",
        "side",
        "entry_time",
        "exit_time",
        "entry_price",
        "exit_price",
        "bars_held",
        "size",
        "contract_size",
        "gross_pnl",
        "costs",
        "net_pnl",
        "r_multiple",
    ]
    buffer = StringIO()
    writer = csv.DictWriter(buffer, fieldnames=fieldnames, extrasaction="ignore")
    writer.writeheader()

    for index, trade in enumerate(trades, start=1):
        r_multiple = _r_multiple(trade.net_pnl, risk_per_trade)
        writer.writerow(
            {
                "trade_index": index,
                "side": trade.side,
                "entry_time": trade.entry_time.isoformat(),
                "exit_time": trade.exit_time.isoformat(),
                "entry_price": trade.entry_price,
                "exit_price": trade.exit_price,
                "bars_held": trade.bars_held,
                "size": trade.contract_size,
                "contract_size": trade.contract_size,
                "gross_pnl": trade.gross_pnl,
                "costs": trade.costs,
                "net_pnl": trade.net_pnl,
                "r_multiple": "" if r_multiple is None else r_multiple,
            }
        )
    return buffer.getvalue()


def _trade_payload(
    trade: BacktestTrade,
    index: int,
    risk_per_trade: float | None,
) -> dict[str, object]:
    return {
        "trade_index": index,
        "side": trade.side,
        "entry_time": trade.entry_time.isoformat(),
        "exit_time": trade.exit_time.isoformat(),
        "entry_price": trade.entry_price,
        "exit_price": trade.exit_price,
        "bars_held": trade.bars_held,
        "size": trade.contract_size,
        "contract_size": trade.contract_size,
        "gross_pnl": trade.gross_pnl,
        "costs": trade.costs,
        "net_pnl": trade.net_pnl,
        "r_multiple": _r_multiple(trade.net_pnl, risk_per_trade),
    }


def build_export_json(
    *,
    summary: Mapping[str, object],
    assumptions: Mapping[str, object],
    trades: Sequence[BacktestTrade],
    equity_curve: Sequence[tuple[datetime, float]],
    metrics: BacktestMetrics,
    risk_per_trade: float | None = None,
) -> dict[str, object]:
    payload = {
        "format": "ai-smart-trade/backtest-export/v1",
        "summary": summary,
        "assumptions": assumptions,
        "metrics": asdict(metrics),
        "trades": [
            _trade_payload(trade, index, risk_per_trade)
            for index, trade in enumerate(trades, start=1)
        ],
        "equity_curve": [
            {"time": time.isoformat(), "equity": equity}
            for time, equity in equity_curve
        ],
    }
    return cast(dict[str, object], _json_safe(payload))