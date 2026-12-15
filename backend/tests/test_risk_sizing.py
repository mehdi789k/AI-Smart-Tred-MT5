from __future__ import annotations

import pytest
from app.services.risk.engine import size_trade


def test_sizing_uses_contract_size_and_risk() -> None:
    # 1% of 10,000 = 100 account currency. With a 0.010 stop and contract 100,
    # one lot loses 0.010 * 100 = 1.0, so 100 lots are required.
    result = size_trade(
        equity=10_000.0,
        price=1.10,
        stop_distance=0.010,
        contract_size=100.0,
        risk_percent=1.0,
        volume_min=0.01,
        volume_max=1000.0,
        volume_step=0.01,
    )
    assert result.accepted
    assert result.volume == pytest.approx(100.0)
    assert result.risk_amount == pytest.approx(100.0)
    assert result.code is None

    # Same account/risk with contract_size=1 needs 100x the volume for the same
    # stop distance, proving the calculation uses contract size (not a guess).
    single = size_trade(
        equity=10_000.0,
        price=1.10,
        stop_distance=0.010,
        contract_size=1.0,
        risk_percent=1.0,
        volume_min=0.01,
        volume_max=20_000.0,
        volume_step=0.01,
    )
    assert single.accepted
    assert single.volume == pytest.approx(10_000.0)
    assert single.risk_amount == pytest.approx(100.0)
    assert single.volume / result.volume == pytest.approx(100.0)


def test_min_lot_above_allowed_risk_is_rejected_with_numbers() -> None:
    result = size_trade(
        equity=10_000.0,
        price=200.0,
        stop_distance=1.0,
        contract_size=100.0,
        risk_percent=0.01,  # 1.0 account currency
        volume_min=0.10,
        volume_max=10.0,
        volume_step=0.01,
    )
    assert not result.accepted
    assert result.code == "below_min_lot"
    assert result.details["computed_volume"] == pytest.approx(0.01)
    assert result.details["volume_min"] == pytest.approx(0.10)
    assert result.details["risk_at_min_lot"] == pytest.approx(10.0)


def test_cap_respects_max_volume_and_reduces_risk() -> None:
    result = size_trade(
        equity=100_000.0,
        price=1.0,
        stop_distance=0.001,
        contract_size=1.0,
        risk_percent=5.0,
        volume_min=0.01,
        volume_max=10.0,
        volume_step=0.01,
    )
    assert result.accepted
    assert result.capped is True
    assert result.volume == pytest.approx(10.0)
    assert result.risk_amount == pytest.approx(0.01)
    assert result.details["target_risk"] == pytest.approx(5_000.0)


def test_insufficient_margin_is_rejected_with_numbers() -> None:
    result = size_trade(
        equity=1_000.0,
        price=50.0,
        stop_distance=1.0,
        contract_size=10.0,
        fixed_volume=10.0,
        volume_min=0.01,
        volume_max=100.0,
        margin_rate=0.05,
        max_margin_usage_pct=10.0,
    )
    assert not result.accepted
    assert result.code == "insufficient_margin"
    assert result.margin_required == pytest.approx(250.0)  # 10*50*10*0.05
    assert result.details["margin_available"] == pytest.approx(100.0)


def test_fixed_volume_reports_risk_and_validates_limits() -> None:
    result = size_trade(
        equity=5_000.0,
        price=10.0,
        stop_distance=0.5,
        contract_size=100.0,
        fixed_volume=2.0,
        volume_min=0.01,
        volume_max=100.0,
    )
    assert result.accepted
    assert result.mode == "fixed"
    assert result.volume == pytest.approx(2.0)
    assert result.risk_amount == pytest.approx(100.0)  # 2*0.5*100
    assert result.notional == pytest.approx(2_000.0)  # 2*10*100
    assert result.margin_required == pytest.approx(0.0)  # no margin rate configured

    leveraged = size_trade(
        equity=5_000.0,
        price=10.0,
        stop_distance=0.5,
        contract_size=100.0,
        fixed_volume=2.0,
        volume_min=0.01,
        volume_max=100.0,
        margin_rate=0.05,
    )
    assert leveraged.accepted
    assert leveraged.margin_required == pytest.approx(100.0)  # 2000*0.05

    invalid = size_trade(
        equity=1_000.0,
        price=1.0,
        stop_distance=1.0,
        contract_size=1.0,
        risk_percent=1.0,
        fixed_volume=1.0,
    )
    assert not invalid.accepted
    assert invalid.code == "ambiguous_sizing"