from __future__ import annotations

from app.services.risk.gates import (
    AccountState,
    RiskConfig,
    check_risk,
)


def test_risk_allows_when_within_limits() -> None:
    config = RiskConfig(
        max_account_risk_pct=2.0,
        max_trade_risk_pct=1.0,
        max_positions=5,
        max_drawdown_pct=10.0,
    )
    state = AccountState(
        equity=10000.0,
        open_positions=2,
        current_drawdown_pct=3.0,
    )
    trade_risk = 80.0  # 0.8% of equity

    result = check_risk(config, state, trade_risk)

    assert result is None


def test_risk_blocks_on_account_risk_exceeded() -> None:
    config = RiskConfig(
        max_account_risk_pct=2.0,
        max_trade_risk_pct=1.0,
        max_positions=5,
        max_drawdown_pct=10.0,
    )
    state = AccountState(
        equity=10000.0,
        open_positions=2,
        current_drawdown_pct=3.0,
    )
    trade_risk = 250.0  # 2.5% of equity

    result = check_risk(config, state, trade_risk)

    assert result is not None
    assert result.violation == "max_account_risk"
    assert result.limit == 2.0
    assert result.current > 2.0


def test_risk_blocks_on_trade_risk_exceeded() -> None:
    config = RiskConfig(
        max_account_risk_pct=2.0,
        max_trade_risk_pct=1.0,
        max_positions=5,
        max_drawdown_pct=10.0,
    )
    state = AccountState(
        equity=10000.0,
        open_positions=2,
        current_drawdown_pct=3.0,
    )
    trade_risk = 150.0  # 1.5% of equity (trade risk)

    result = check_risk(config, state, trade_risk)

    assert result is not None
    assert result.violation == "max_trade_risk"
    assert result.limit == 1.0


def test_risk_blocks_on_max_positions() -> None:
    config = RiskConfig(
        max_account_risk_pct=2.0,
        max_trade_risk_pct=1.0,
        max_positions=2,
        max_drawdown_pct=10.0,
    )
    state = AccountState(
        equity=10000.0,
        open_positions=2,
        current_drawdown_pct=3.0,
    )
    trade_risk = 50.0

    result = check_risk(config, state, trade_risk)

    assert result is not None
    assert result.violation == "max_positions"
    assert result.limit == 2


def test_risk_blocks_on_drawdown_exceeded() -> None:
    config = RiskConfig(
        max_account_risk_pct=2.0,
        max_trade_risk_pct=1.0,
        max_positions=5,
        max_drawdown_pct=5.0,
    )
    state = AccountState(
        equity=10000.0,
        open_positions=2,
        current_drawdown_pct=7.0,
    )
    trade_risk = 50.0

    result = check_risk(config, state, trade_risk)

    assert result is not None
    assert result.violation == "max_drawdown"
    assert result.limit == 5.0


def test_risk_with_zero_equity_returns_none() -> None:
    config = RiskConfig(
        max_account_risk_pct=2.0,
        max_trade_risk_pct=1.0,
        max_positions=5,
        max_drawdown_pct=10.0,
    )
    state = AccountState(
        equity=0.0,
        open_positions=0,
        current_drawdown_pct=0.0,
    )
    trade_risk = 10.0

    result = check_risk(config, state, trade_risk)

    assert result is None
