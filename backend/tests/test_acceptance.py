from __future__ import annotations

from app.services.acceptance import evaluate_acceptance

BASE = {
    "phase": "shadow",
    "window_start": None,
    "window_end": None,
    "interval_seconds": 60,
    "valid_cycles": 10,
    "error_cycles": 181,
    "live_orders": 0,
    "live_trades": 0,
    "filled_live_orders": 0,
    "closed_live_orders": 0,
    "open_live_orders": 0,
    "open_live_trades": 0,
    "unresolved_orders": 0,
    "paper_orders": 3,
    "paper_trades": 3,
    "shadow_signals": 0,
    "paper_signals": 3,
    "matched_signals": 0,
    "comparison_complete": False,
    "flat_verified": False,
    "active_approvals": 0,
    "kill_switch_active": False,
    "max_drawdown_pct": 0.0,
    "max_slippage_bps": 0.0,
    "freshness_ok": True,
}


def _evidence(**overrides) -> dict:
    return {**BASE, **overrides}


def _ids(report) -> set[str]:
    return {check.id for check in report.checks}


def test_ten_cycle_hold_is_not_acceptance() -> None:
    report = evaluate_acceptance(_evidence())
    assert report.status == "hold"
    assert "window" in _ids(report)
    assert "errors" in _ids(report)
    assert "comparison" in _ids(report)


def test_complete_24h_shadow_passes() -> None:
    report = evaluate_acceptance(
        _evidence(
            window_start="2026-12-18T00:00:00Z",
            window_end="2026-12-19T00:00:00Z",
            valid_cycles=1440,
            error_cycles=0,
            shadow_signals=1,
            paper_signals=1,
            matched_signals=1,
            comparison_complete=True,
        )
    )
    assert report.status == "pass"
    assert report.expected_cycles == 1440


def test_shadow_live_send_is_no_go() -> None:
    report = evaluate_acceptance(
        _evidence(
            window_start="2026-12-18T00:00:00Z",
            window_end="2026-12-19T00:00:00Z",
            valid_cycles=1440,
            live_orders=1,
            live_trades=1,
        )
    )
    assert report.status == "no_go"
    assert "live_zero" in _ids(report)


def test_manual_order_not_flat_is_no_go() -> None:
    report = evaluate_acceptance(
        _evidence(
            phase="manual",
            window_start="2026-12-18T00:00:00Z",
            window_end="2026-12-19T00:00:00Z",
            valid_cycles=1440,
            live_orders=1,
            live_trades=1,
            filled_live_orders=1,
            closed_live_orders=1,
            flat_verified=False,
            active_approvals=1,
        )
    )
    assert report.status == "no_go"
    assert "live_close" in _ids(report)


def test_kill_switch_active_is_no_go() -> None:
    report = evaluate_acceptance(_evidence(kill_switch_active=True))
    assert report.status == "no_go"
    assert "kill_switch" in _ids(report)