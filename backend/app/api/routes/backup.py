"""Backup/restore API for staging (P8-T5/T4.1)."""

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
    create_database_backup,
    list_backups,
    prune_backups,
    restore_backup,
    restore_postgres_staging,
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


@router.post("/backup", response_model=BackupManifest)
def create_backup_endpoint(
    user: Annotated[User, Depends(current_user)],
    db: DbSession,
) -> BackupManifest:
    # Keep the session alive; the backup reads the database/file on disk.
    settings = get_settings()
    try:
        backup = create_database_backup(settings, _backup_dir())
        prune_backups(
            _backup_dir(),
            settings.backup_retention_days,
            keep_ids={backup.id},
        )
        return backup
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
        backup for backup in list_backups(directory) if backup.id == payload.backup_id
    ]
    if not matches:
        raise HTTPException(status_code=404, detail="backup_not_found")
    backup = matches[0]
    backup_file = directory / backup.file
    if not backup_file.exists():
        raise HTTPException(status_code=404, detail="backup_file_not_found")
    if backup.engine == "postgresql":
        staging_database = settings.backup_staging_database
        try:
            restore_postgres_staging(
                backup_file,
                backup,
                staging_database=staging_database,
                source_url=settings.database_url,
            )
        except BackupError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return RestoreResponse(
            backup=backup,
            staging_path=staging_database,
            warning="staging_only",
        )
    staging = directory / "staging" / f"restored-{backup.id}.sqlite"
    try:
        restored = restore_backup(backup_file, staging)
    except BackupError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return RestoreResponse(
        backup=restored,
        staging_path=str(staging),
        warning="staging_only",
    )