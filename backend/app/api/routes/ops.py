"""Operational status endpoint (P8-T4.2)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.routes.auth import current_user
from app.core.config import get_settings
from app.core.db import get_db
from app.models import User
from app.schemas.ops import OpsStatus
from app.services.ops import collect_ops_status

router = APIRouter(prefix="/api", tags=["ops"])
DbSession = Annotated[Session, Depends(get_db)]


@router.get("/ops/status", response_model=OpsStatus)
def ops_status(
    user: Annotated[User, Depends(current_user)],
    db: DbSession,
) -> OpsStatus:
    return collect_ops_status(db, get_settings())