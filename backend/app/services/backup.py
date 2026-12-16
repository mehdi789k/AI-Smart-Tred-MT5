"""Staging-only backup/restore helpers (P8-T5).

Backups are SQLite copies with a manifest and SHA-256 checksum. Restore always
targets a staging path and refuses to touch production unless explicitly
allowed (the API never does).
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import sqlite3
import uuid
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path


class BackupError(RuntimeError):
    pass


@dataclass(frozen=True)
class BackupManifest:
    id: str
    created_at: str
    source: str
    file: str
    sha256: str
    size_bytes: int


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _manifest_path(directory: Path, backup_id: str) -> Path:
    return directory / f"manifest-{backup_id}.json"


def _write_manifest(directory: Path, manifest: BackupManifest) -> None:
    payload = asdict(manifest)
    _manifest_path(directory, manifest.id).write_text(
        json.dumps(payload, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


def create_backup(source: Path, directory: Path) -> BackupManifest:
    if not source.exists():
        raise BackupError("source_database_not_found")
    directory.mkdir(parents=True, exist_ok=True)
    backup_id = f"{datetime.now(UTC):%Y%m%dT%H%M%SZ}-{uuid.uuid4().hex[:8]}"
    target = directory / f"{backup_id}.sqlite"
    source_conn = sqlite3.connect(source)
    target_conn = sqlite3.connect(target)
    try:
        source_conn.backup(target_conn)
    finally:
        target_conn.close()
        source_conn.close()

    manifest = BackupManifest(
        id=backup_id,
        created_at=datetime.now(UTC).isoformat(),
        source=str(source),
        file=target.name,
        sha256=_sha256(target),
        size_bytes=target.stat().st_size,
    )
    _write_manifest(directory, manifest)
    return manifest


def list_backups(directory: Path) -> list[BackupManifest]:
    if not directory.exists():
        return []
    manifests: list[BackupManifest] = []
    for path in sorted(directory.glob("*.sqlite"), reverse=True):
        manifest_path = directory / f"manifest-{path.stem}.json"
        if not manifest_path.exists():
            continue
        try:
            payload = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if payload.get("file") != path.name:
            continue
        manifests.append(
            BackupManifest(
                id=str(payload["id"]),
                created_at=str(payload["created_at"]),
                source=str(payload["source"]),
                file=path.name,
                sha256=str(payload["sha256"]),
                size_bytes=int(payload["size_bytes"]),
            )
        )
    return manifests


def restore_backup(
    backup_file: Path,
    target: Path,
    *,
    allow_production: bool = False,
) -> BackupManifest:
    if not allow_production:
        if "production" in str(target).lower():
            raise BackupError("production_restore_blocked")
    manifest_path = backup_file.with_name(f"manifest-{backup_file.stem}.json")
    if not manifest_path.exists():
        raise BackupError("manifest_not_found")
    payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    if _sha256(backup_file) != str(payload.get("sha256")):
        raise BackupError("checksum_mismatch")
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.with_name(f"{target.name}.tmp")
    shutil.copy2(backup_file, temp)
    os.replace(temp, target)
    return BackupManifest(
        id=str(payload["id"]),
        created_at=str(payload["created_at"]),
        source=str(payload["source"]),
        file=target.name,
        sha256=_sha256(target),
        size_bytes=target.stat().st_size,
    )