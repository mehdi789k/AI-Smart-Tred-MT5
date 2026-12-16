"""Backup/restore API for staging (P8-T5)."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.routes.auth import current_user
from app.core.config import get_settings
from app.core.db import get_db
from app.models import User
from app.services.backup import (
    BackupError,
    BackupManifest,
    create_backup,
    list_backups,
    restore_backup,
)

router = APIRouter(prefix="/api", tags=["backup"])
DbSession = Annotated[Session, Depends(get_db)]


class RestoreRequest(BaseModel):
    backup_id: str


class RestoreResponse(BaseModel):
    backup: BackupManifest
    staging_path: str
    warning: str


def _backup_dir() -> Path:
    settings = get_settings()
    return Path(getattr(settings, "backup_dir", "backups"))


def _database_path() -> Path:
    url = get_settings().database_url
    if not url.startswith("sqlite:///"):
        raise HTTPException(status_code=422, detail="only_sqlite_supported")
    return Path(url.removeprefix("sqlite:///"))


@router.post("/backup", response_model=BackupManifest)
def create_backup_endpoint(
    user: Annotated[User, Depends(current_user)],
    db: DbSession,
) -> BackupManifest:
    # Keep the session alive; the backup reads the same SQLite file on disk.
    try:
        return create_backup(_database_path(), _backup_dir())
    except BackupError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/backups", response_model=list[BackupManifest])
def get_backups(user: Annotated[User, Depends(current_user)]) -> list[BackupManifest]:
    return list_backups(_backup_dir())


@router.post("/restore", response_model=RestoreResponse)
def restore_staging(
    payload: RestoreRequest,
    user: Annotated[User, Depends(current_user)],
) -> RestoreResponse:
    settings = get_settings()
    if settings.environment == "production":
        raise HTTPException(status_code=403, detail="production_restore_disabled")
    directory = _backup_dir()
    matches = [
        backup
        for backup in list_backups(directory)
        if backup.id == payload.backup_id
    ]
    if not matches:
        raise HTTPException(status_code=404, detail="backup_not_found")
    backup = matches[0]
    staging = directory / "staging" / f"restored-{backup.id}.sqlite"
    try:
        restored = restore_backup(directory / backup.file, staging)
    except BackupError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return RestoreResponse(
        backup=restored,
        staging_path=str(staging),
        warning="staging_only",
    )