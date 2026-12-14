from __future__ import annotations

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class RiskConfig:
    max_account_risk_pct: float
    max_trade_risk_pct: float
    max_positions: int
    max_drawdown_pct: float


@dataclass(frozen=True)
class AccountState:
    equity: float
    open_positions: int
    current_drawdown_pct: float


@dataclass(frozen=True)
class RiskViolation:
    violation: Literal[
        "max_account_risk",
        "max_trade_risk",
        "max_positions",
        "max_drawdown",
    ]
    limit: float
    current: float
    message: str


def check_risk(
    config: RiskConfig,
    state: AccountState,
    trade_risk_amount: float,
) -> RiskViolation | None:
    if state.equity <= 0:
        return None

    account_risk_pct = (trade_risk_amount / state.equity) * 100.0
    if account_risk_pct > config.max_account_risk_pct:
        return RiskViolation(
            violation="max_account_risk",
            limit=config.max_account_risk_pct,
            current=account_risk_pct,
            message=(
                f"account risk {account_risk_pct:.2f}% exceeds limit "
                f"{config.max_account_risk_pct:.2f}%"
            ),
        )

    trade_risk_pct = (trade_risk_amount / state.equity) * 100.0
    if trade_risk_pct > config.max_trade_risk_pct:
        return RiskViolation(
            violation="max_trade_risk",
            limit=config.max_trade_risk_pct,
            current=trade_risk_pct,
            message=(
                f"trade risk {trade_risk_pct:.2f}% exceeds limit "
                f"{config.max_trade_risk_pct:.2f}%"
            ),
        )

    if state.open_positions >= config.max_positions:
        return RiskViolation(
            violation="max_positions",
            limit=float(config.max_positions),
            current=float(state.open_positions),
            message=(
                f"open positions {state.open_positions} exceeds limit "
                f"{config.max_positions}"
            ),
        )

    if state.current_drawdown_pct > config.max_drawdown_pct:
        return RiskViolation(
            violation="max_drawdown",
            limit=config.max_drawdown_pct,
            current=state.current_drawdown_pct,
            message=(
                f"current drawdown {state.current_drawdown_pct:.2f}% exceeds limit "
                f"{config.max_drawdown_pct:.2f}%"
            ),
        )

    return None
