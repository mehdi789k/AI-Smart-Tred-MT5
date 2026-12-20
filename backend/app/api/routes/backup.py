"""Backup/restore API for staging (P8-T5/T4.1)."""

from __future__ import annotations

from dataclasses import replace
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
    create_offsite_backup,
    decrypt_file,
    list_backups,
    list_offsite_backups,
    load_encryption_key,
    prune_backups,
    restore_backup,
    restore_offsite_backup,
    restore_postgres_staging,
)

router = APIRouter(prefix="/api", tags=["backup"])
DbSession = Annotated[Session, Depends(get_db)]


class RestoreRequest(BaseModel):
    backup_id: str


class OffsiteBackupRequest(BaseModel):
    backup_id: str | None = None


class OffsiteRestoreRequest(BaseModel):
    backup_id: str


class RestoreResponse(BaseModel):
    backup: BackupManifest
    staging_path: str
    warning: str


def _backup_dir() -> Path:
    settings = get_settings()
    return Path(getattr(settings, "backup_dir", "backups"))


def _offsite_dir() -> Path:
    settings = get_settings()
    return Path(getattr(settings, "backup_offsite_dir", "backups/offsite"))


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


@router.post("/backup/offsite", response_model=BackupManifest)
def create_offsite_backup_endpoint(
    payload: OffsiteBackupRequest,
    user: Annotated[User, Depends(current_user)],
    db: DbSession,
) -> BackupManifest:
    settings = get_settings()
    key = load_encryption_key(settings)
    directory = _backup_dir()
    if payload.backup_id:
        matches = [
            backup for backup in list_backups(directory) if backup.id == payload.backup_id
        ]
        if not matches:
            raise HTTPException(status_code=404, detail="backup_not_found")
        backup = matches[0]
    else:
        backup = create_database_backup(settings, directory)
    try:
        return create_offsite_backup(
            backup,
            directory / backup.file,
            key,
            _offsite_dir(),
        )
    except BackupError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/backups/offsite", response_model=list[BackupManifest])
def get_offsite_backups(
    user: Annotated[User, Depends(current_user)],
) -> list[BackupManifest]:
    return list_offsite_backups(_offsite_dir())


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


@router.post("/restore/offsite", response_model=RestoreResponse)
def restore_offsite(
    payload: OffsiteRestoreRequest,
    user: Annotated[User, Depends(current_user)],
) -> RestoreResponse:
    settings = get_settings()
    if settings.environment == "production":
        raise HTTPException(status_code=403, detail="production_restore_disabled")
    key = load_encryption_key(settings)
    offsite = _offsite_dir()
    matches = [
        backup for backup in list_offsite_backups(offsite) if backup.id == payload.backup_id
    ]
    if not matches:
        raise HTTPException(status_code=404, detail="backup_not_found")
    backup = matches[0]
    archive = offsite / backup.file
    if backup.engine == "postgresql":
        staging_database = settings.backup_staging_database
        temp = offsite / f"restore-{backup.id}.dump"
        try:
            decrypt_file(archive, temp, key)
            if not backup.plaintext_sha256:
                raise BackupError("plaintext_checksum_missing")
            restored_manifest = replace(
                backup,
                file=temp.name,
                sha256=backup.plaintext_sha256,
            )
            restore_postgres_staging(
                temp,
                restored_manifest,
                staging_database=staging_database,
                source_url=settings.database_url,
            )
        except BackupError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        finally:
            temp.unlink(missing_ok=True)
        return RestoreResponse(
            backup=backup,
            staging_path=staging_database,
            warning="staging_only",
        )

    staging = _backup_dir() / "staging" / f"restored-offsite-{backup.id}.sqlite"
    try:
        restored = restore_offsite_backup(archive, backup, staging, key)
    except BackupError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return RestoreResponse(
        backup=restored,
        staging_path=str(staging),
        warning="staging_only",
    )
