"""Append-only audit for symbol settings and whitelist changes."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.models import SettingsAudit, User


def record_settings_audit(
    db: Session,
    *,
    action: str,
    symbol: str,
    actor: User,
    changes: dict[str, Any] | list[Any] | None = None,
    detail: str | None = None,
) -> SettingsAudit:
    row = SettingsAudit(
        action=action,
        symbol=symbol,
        actor_id=actor.id,
        actor_username=actor.username,
        changes=changes,
        detail=detail,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row