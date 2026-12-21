from __future__ import annotations

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.routes.auth import current_user
from app.core.db import get_db
from app.models import SettingsAudit, User

router = APIRouter(prefix="/api/settings", tags=["settings"])

DbSession = Annotated[Session, Depends(get_db)]

INVENTORY = [
    {
        "id": "symbols",
        "title_key": "settings.inventory.symbols",
        "path": "/settings",
        "editable": True,
        "audit": True,
    },
    {
        "id": "strategies",
        "title_key": "settings.inventory.strategies",
        "path": "/strategies",
        "editable": True,
        "audit": False,
    },
    {
        "id": "optimization",
        "title_key": "settings.inventory.optimization",
        "path": "/optimization",
        "editable": True,
        "audit": False,
    },
    {
        "id": "models",
        "title_key": "settings.inventory.models",
        "path": "/models",
        "editable": True,
        "audit": False,
    },
    {
        "id": "scoring",
        "title_key": "settings.inventory.scoring",
        "path": "/scoring",
        "editable": True,
        "audit": False,
    },
    {
        "id": "risk",
        "title_key": "settings.inventory.risk",
        "path": "/risk",
        "editable": True,
        "audit": False,
    },
    {
        "id": "live",
        "title_key": "settings.inventory.live",
        "path": "/live",
        "editable": True,
        "audit": False,
    },
    {
        "id": "backups",
        "title_key": "settings.inventory.backups",
        "path": "/backups",
        "editable": True,
        "audit": False,
    },
    {
        "id": "logs",
        "title_key": "settings.inventory.logs",
        "path": "/logs",
        "editable": False,
        "audit": False,
    },
]


class SettingsAuditItem(BaseModel):
    id: int
    created_at: datetime
    action: str
    symbol: str
    actor_id: int | None
    actor_username: str | None
    changes: dict | list | None
    detail: str | None


class SettingsAuditPage(BaseModel):
    items: list[SettingsAuditItem]
    total: int


@router.get("/inventory")
def settings_inventory(
    user: Annotated[User, Depends(current_user)],
) -> list[dict]:
    return INVENTORY


@router.get("/audit", response_model=SettingsAuditPage)
def settings_audit(
    user: Annotated[User, Depends(current_user)],
    db: DbSession,
    symbol: str | None = Query(default=None),
    action: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> SettingsAuditPage:
    statement = select(SettingsAudit)
    count_statement = select(func.count()).select_from(SettingsAudit)
    if symbol is not None:
        statement = statement.where(SettingsAudit.symbol == symbol)
        count_statement = count_statement.where(SettingsAudit.symbol == symbol)
    if action is not None:
        statement = statement.where(SettingsAudit.action == action)
        count_statement = count_statement.where(SettingsAudit.action == action)
    total = int(db.scalar(count_statement) or 0)
    rows = db.scalars(
        statement.order_by(SettingsAudit.created_at.desc(), SettingsAudit.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return SettingsAuditPage(
        items=[
            SettingsAuditItem(
                **{key: value for key, value in row.__dict__.items() if not key.startswith("_")}
            )
            for row in rows
        ],
        total=total,
    )
