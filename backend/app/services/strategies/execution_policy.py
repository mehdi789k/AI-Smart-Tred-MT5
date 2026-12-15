"""strategy execution policy and audit (P4-T4)

Arbitrary Python from a strategy version is NOT executed by default. Even when the
global opt-in is on, a strategy must explicitly allow it, and every decision is
audited. This module only evaluates the policy and records the decision; it never
compiles or runs user code.
"""

from __future__ import annotations

import hashlib
from typing import Any

from app.core.config import Settings
from app.models.execution_log import StrategyExecutionLog
from app.models.strategy import Strategy, StrategyVersion


def _sha256(code: str) -> str:
    return hashlib.sha256(code.encode("utf-8")).hexdigest()


def evaluate_execution(
    db,
    strategy: Strategy,
    version: StrategyVersion,
    code: str,
    settings: Settings,
) -> dict[str, Any]:
    """Return an execution decision and persist it. Never executes code."""
    digest = _sha256(code)
    if not settings.custom_strategy_execution_enabled:
        allowed, reason = False, "custom python execution is disabled globally"
    elif not strategy.allow_python_execution:
        allowed, reason = False, "strategy does not opt in to python execution"
    elif version.code != code:
        allowed, reason = False, "code does not match the stored version"
    else:
        allowed, reason = True, "policy allows audit-only evaluation"

    log = StrategyExecutionLog(
        strategy_id=strategy.id,
        strategy_version=version.version,
        code_sha256=digest,
        allowed=allowed,
        reason=reason,
    )
    db.add(log)
    db.commit()
    return {
        "strategy_id": strategy.id,
        "version": version.version,
        "allowed": allowed,
        "reason": reason,
        "executed": False,
        "audit_id": log.id,
    }