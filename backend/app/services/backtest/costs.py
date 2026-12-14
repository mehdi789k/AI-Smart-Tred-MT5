from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

Side = Literal["long", "short"]


@dataclass(frozen=True)
class CostModel:
    contract_size: float = 1.0
    spread: float = 0.0
    commission: float = 0.0
    swap: float = 0.0
    slippage: float = 0.0


@dataclass(frozen=True)
class TradeCosts:
    gross_pnl: float
    costs: float
    net_pnl: float


def apply_costs(
    side: Side,
    entry_price: float,
    exit_price: float,
    model: CostModel,
) -> TradeCosts:
    """Apply spread/slippage in price units and commission/swap in cash.

    ``spread``/``slippage`` are price units per side and scale with contract
    size; ``commission``/``swap`` are cash per contract.
    """
    if model.contract_size <= 0:
        raise ValueError("contract_size must be positive")
    if model.spread < 0 or model.slippage < 0:
        raise ValueError("spread and slippage must be non-negative")
    if side == "long":
        direction = 1.0
    elif side == "short":
        direction = -1.0
    else:
        raise ValueError(f"unsupported side: {side!r}")

    gross_pnl = (exit_price - entry_price) * direction * model.contract_size
    price_cost = (model.spread + 2.0 * model.slippage) * model.contract_size
    cash_cost = model.commission + model.swap
    costs = price_cost + cash_cost
    return TradeCosts(gross_pnl=gross_pnl, costs=costs, net_pnl=gross_pnl - costs)