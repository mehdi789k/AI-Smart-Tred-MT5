"""Human-issued live approval CLI helper.

The approval is a binding to account/server/connection plus the exact strategy
policy hash. This module only calls the gated save/revoke services; it never
writes an approval row directly. The script is explicit about the binding and
supports a dry run.
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import LiveApproval, Symbol, SymbolSettings
from app.services.risk.approvals import (
    compute_policy_hash,
    live_policy_payload,
    revoke_approval,
    save_approval,
)


class ApprovalCliError(RuntimeError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class ApprovalPolicyInput:
    magic: int
    side: str
    request_id: str
    contract_size: float
    volume_min: float
    volume_max: float
    volume_step: float
    max_hold_seconds: int


@dataclass(frozen=True)
class ApprovalCliResult:
    approval_id: int
    policy_hash: str
    created: bool
    message: str


def preview_approval(
    settings: SymbolSettings,
    policy: ApprovalPolicyInput,
) -> tuple[dict, str]:
    payload = live_policy_payload(
        settings,
        magic=policy.magic,
        side=policy.side,
        request_id=policy.request_id,
        contract_size=policy.contract_size,
        volume_min=policy.volume_min,
        volume_max=policy.volume_max,
        volume_step=policy.volume_step,
        max_hold_seconds=policy.max_hold_seconds,
    )
    return payload, compute_policy_hash(payload)


def get_symbol_settings(db: Session, symbol: str) -> SymbolSettings:
    symbol_row = db.scalar(select(Symbol).where(func.lower(Symbol.mt5_symbol) == symbol.lower()))
    if symbol_row is None:
        raise ApprovalCliError("symbol_not_found", f"unknown symbol: {symbol}")
    settings = symbol_row.settings
    if settings is None:
        raise ApprovalCliError("symbol_settings_missing", f"no settings for: {symbol}")
    return settings


def create_approval(
    db: Session,
    settings: SymbolSettings,
    policy: ApprovalPolicyInput,
    *,
    account: str,
    server: str,
    connection_id: str,
    actor: str,
    reason: str,
) -> ApprovalCliResult:
    if not settings.is_enabled:
        raise ApprovalCliError("symbol_disabled", "symbol settings are disabled")
    if settings.order_type != "market":
        raise ApprovalCliError(
            "pending_not_supported",
            f"market execution only; this rule is {settings.order_type}",
        )
    if policy.side not in {"buy", "sell"}:
        raise ApprovalCliError("invalid_side", "side must be buy or sell")
    if policy.contract_size <= 0 or policy.volume_min <= 0:
        raise ApprovalCliError("invalid_limits", "contract/volume limits must be positive")
    if policy.volume_max < policy.volume_min or policy.volume_step <= 0:
        raise ApprovalCliError("invalid_volume_limits", "volume limits/step are invalid")

    _, policy_hash = preview_approval(settings, policy)
    approval, created = save_approval(
        db,
        account=account,
        server=server,
        connection_id=connection_id,
        policy_hash=policy_hash,
        actor=actor,
        reason=reason,
    )
    return ApprovalCliResult(
        approval_id=approval.id,
        policy_hash=policy_hash,
        created=created,
        message="created" if created else "existing approval unchanged",
    )


def revoke_approval_by_id(
    db: Session,
    approval_id: int,
    *,
    actor: str,
    reason: str,
) -> bool:
    approval = db.get(LiveApproval, approval_id)
    if approval is None or not approval.active:
        return False
    revoked = revoke_approval(
        db,
        approval_id,
        actor=actor,
        reason=reason,
    )
    return revoked is not None
