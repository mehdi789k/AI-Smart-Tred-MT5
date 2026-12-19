"""Acceptance evaluation for shadow/manual/tiny-auto rollout.

The evaluator is deliberately evidence-only: it never writes trades or changes
arm/kill state. It consumes a JSON bundle produced from worker runs, live/paper
ledgers, and the 24h shadow comparison, then returns PASS/HOLD/NO_GO.

Shadow is zero-send by definition; manual/tiny-auto require a verified closed
and flat live order. A missing 24h window, low cycle coverage, quiet market,
incomplete paper-vs-shadow comparison, or errors are HOLD (insufficient
evidence), not a pass.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

MIN_WINDOW_HOURS = 24.0
MIN_COVERAGE = 0.95
MAX_ERROR_CYCLES = 0
MAX_DRAWDOWN_PCT = 15.0
MAX_SLIPPAGE_BPS = 10.0
SHADOW = "shadow"
MANUAL = "manual"
TINY_AUTO = "tiny_auto"
VALID_PHASES = {SHADOW, MANUAL, TINY_AUTO}

PASS = "pass"
HOLD = "hold"
NO_GO = "no_go"


@dataclass(frozen=True)
class AcceptanceCheck:
    id: str
    status: str
    message: str


@dataclass(frozen=True)
class AcceptanceReport:
    status: str
    phase: str
    window_hours: float | None
    expected_cycles: int | None
    coverage: float | None
    checks: tuple[AcceptanceCheck, ...]
    reasons: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "phase": self.phase,
            "window_hours": self.window_hours,
            "expected_cycles": self.expected_cycles,
            "coverage": self.coverage,
            "reasons": list(self.reasons),
            "checks": [check.__dict__ for check in self.checks],
        }


def _int(evidence: dict[str, Any], key: str, default: int = 0) -> int:
    try:
        return int(evidence.get(key, default))
    except (TypeError, ValueError):
        return default


def _bool(evidence: dict[str, Any], key: str, default: bool = False) -> bool:
    value = evidence.get(key, default)
    return value if isinstance(value, bool) else bool(value)


def _window_hours(evidence: dict[str, Any]) -> float | None:
    start = evidence.get("window_start")
    end = evidence.get("window_end")
    if not isinstance(start, str) or not isinstance(end, str):
        return None
    try:
        start_dt = datetime.fromisoformat(start.replace("Z", "+00:00"))
        end_dt = datetime.fromisoformat(end.replace("Z", "+00:00"))
    except ValueError:
        return None
    if end_dt <= start_dt:
        return None
    return (end_dt - start_dt).total_seconds() / 3600.0


def evaluate_acceptance(evidence: dict[str, Any]) -> AcceptanceReport:
    phase = str(evidence.get("phase", SHADOW))
    if phase not in VALID_PHASES:
        phase = SHADOW

    checks: list[AcceptanceCheck] = []

    def check(check_id: str, status: str, message: str) -> None:
        checks.append(AcceptanceCheck(check_id, status, message))

    window_hours = _window_hours(evidence)
    interval_seconds = max(1, _int(evidence, "interval_seconds", 60))
    valid_cycles = _int(evidence, "valid_cycles")
    error_cycles = _int(evidence, "error_cycles")
    expected_cycles: int | None = None
    coverage: float | None = None

    if window_hours is None:
        check("window", HOLD, "window_start/window_end missing or invalid")
    else:
        expected_cycles = max(1, int(window_hours * 3600 / interval_seconds))
        observed_cycles = valid_cycles + error_cycles
        coverage = observed_cycles / expected_cycles
        if window_hours < MIN_WINDOW_HOURS:
            check(
                "window",
                HOLD,
                f"window is {window_hours:.2f}h, below the {MIN_WINDOW_HOURS:.0f}h requirement",
            )
        elif coverage < MIN_COVERAGE:
            check(
                "window",
                HOLD,
                f"cycle coverage is {coverage:.1%}, below {MIN_COVERAGE:.0%}",
            )
        else:
            check("window", PASS, "24h window and cycle coverage are present")

    if error_cycles > MAX_ERROR_CYCLES:
        check(
            "errors",
            HOLD,
            f"{error_cycles} error cycles; shadow acceptance requires zero errors",
        )
    else:
        check("errors", PASS, "no error cycles")

    live_orders = _int(evidence, "live_orders")
    live_trades = _int(evidence, "live_trades")
    filled_live_orders = _int(evidence, "filled_live_orders")
    closed_live_orders = _int(evidence, "closed_live_orders")
    open_live_orders = _int(evidence, "open_live_orders")
    open_live_trades = _int(evidence, "open_live_trades")
    unresolved_orders = _int(evidence, "unresolved_orders")
    kill_switch_active = _bool(evidence, "kill_switch_active")

    if unresolved_orders > 0:
        check("unresolved", NO_GO, f"{unresolved_orders} unresolved order(s)")
    else:
        check("unresolved", PASS, "no unresolved orders")

    if kill_switch_active:
        check("kill_switch", NO_GO, "kill switch is active during acceptance")
    else:
        check("kill_switch", PASS, "kill switch is off")

    if phase == SHADOW:
        if live_orders > 0 or live_trades > 0:
            check(
                "live_zero",
                NO_GO,
                "shadow evidence contains live orders/trades; shadow must be zero-send",
            )
        else:
            check("live_zero", PASS, "shadow evidence has zero live orders/trades")
    else:
        if live_orders < 1:
            check("live_order", HOLD, "manual/tiny-auto evidence has no live order")
        else:
            if live_trades < 1 or open_live_trades > 0:
                check(
                    "live_trade",
                    NO_GO,
                    "live evidence has no filled/closed trade or has an open position",
                )
            elif open_live_orders > 0:
                check("live_order", NO_GO, "a live order remains open")
            elif filled_live_orders < live_orders or closed_live_orders < live_orders:
                check(
                    "live_close",
                    NO_GO,
                    "live order(s) are not fully filled/closed",
                )
            elif _bool(evidence, "flat_verified") is not True:
                check("live_close", NO_GO, "flat/verified close is missing")
            else:
                check("live_close", PASS, "live order was filled, closed, and flat")

        if _int(evidence, "active_approvals") < 1:
            check("approval", HOLD, "manual/tiny-auto evidence has no active approval")
        else:
            check("approval", PASS, "an active approval is present")

    paper_orders = _int(evidence, "paper_orders")
    paper_trades = _int(evidence, "paper_trades")
    if paper_orders < 1 or paper_trades < 1:
        check(
            "paper_evidence",
            HOLD,
            "paper ledger evidence is missing or empty",
        )
    else:
        check("paper_evidence", PASS, "paper ledger evidence is present")

    comparison_complete = _bool(evidence, "comparison_complete")
    shadow_signals = _int(evidence, "shadow_signals")
    paper_signals = _int(evidence, "paper_signals")
    matched_signals = _int(evidence, "matched_signals")
    if comparison_complete is not True:
        check(
            "comparison",
            HOLD,
            "paper-vs-shadow comparison is not complete",
        )
    elif shadow_signals < 1 or paper_signals < 1:
        check(
            "comparison",
            HOLD,
            "no non-trivial signal evidence (quiet market is not acceptance)",
        )
    elif matched_signals < min(shadow_signals, paper_signals):
        check(
            "comparison",
            NO_GO,
            "shadow/paper signal mismatch exceeds the comparison",
        )
    else:
        check("comparison", PASS, "paper-vs-shadow comparison matches")

    max_drawdown = float(evidence.get("max_drawdown_pct", 0.0) or 0.0)
    max_slippage = float(evidence.get("max_slippage_bps", 0.0) or 0.0)
    if max_drawdown > MAX_DRAWDOWN_PCT:
        check(
            "drawdown",
            NO_GO,
            f"drawdown {max_drawdown:.2f}% exceeds {MAX_DRAWDOWN_PCT:.2f}%",
        )
    else:
        check("drawdown", PASS, "drawdown is within the acceptance limit")

    if max_slippage > MAX_SLIPPAGE_BPS:
        check(
            "slippage",
            NO_GO,
            f"slippage {max_slippage:.2f} bps exceeds {MAX_SLIPPAGE_BPS:.2f} bps",
        )
    else:
        check("slippage", PASS, "slippage is within the acceptance limit")

    if _bool(evidence, "freshness_ok") is not True:
        check("freshness", HOLD, "data freshness is not confirmed")
    else:
        check("freshness", PASS, "data freshness is confirmed")

    if any(check.status == NO_GO for check in checks):
        status = NO_GO
    elif any(check.status == HOLD for check in checks):
        status = HOLD
    else:
        status = PASS

    reasons = tuple(check.message for check in checks if check.status != PASS)
    return AcceptanceReport(
        status=status,
        phase=phase,
        window_hours=window_hours,
        expected_cycles=expected_cycles,
        coverage=coverage,
        checks=tuple(checks),
        reasons=reasons,
    )