"""Fail-closed configuration gate for the demo live execution path.

The runtime defaults are paper-only. Live execution requires an explicit demo
opt-in, an approval-enabled policy, and (later) an active approval binding.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.core.config import Settings


@dataclass(frozen=True)
class LiveConfigCheck:
    allowed: bool
    code: str
    message: str


def live_execution_gate(settings: Settings, shadow: bool = False) -> LiveConfigCheck:
    if shadow:
        return LiveConfigCheck(True, "shadow_mode", "shadow mode: observation only, no sends")
    if settings.paper_only:
        return LiveConfigCheck(False, "paper_only", "paper mode is enabled")
    if not settings.live_demo:
        return LiveConfigCheck(False, "live_demo_disabled", "live demo execution is disabled")
    if not settings.live_approval_enabled:
        return LiveConfigCheck(False, "approval_disabled", "live approval is disabled")
    return LiveConfigCheck(True, "ok", "live demo enabled")
