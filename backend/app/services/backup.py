"""Staging-only backup/restore helpers (P8-T5/T4.1).

SQLite backups are file copies with a manifest and SHA-256 checksum. PostgreSQL
backups use ``pg_dump`` custom format. Restore always targets a staging database
(or staging SQLite file) and refuses to touch production unless explicitly
allowed; the backup API never allows production restore.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import shutil
import sqlite3
import subprocess
import uuid
from dataclasses import asdict, dataclass, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine, make_url

_PG_NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,62}$")
_ENCRYPTION_MAGIC = b"ASTAENC1\n"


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
    engine: str = "sqlite"
    database: str | None = None
    retention_days: int = 14
    table_count: int | None = None
    scope: str = "full"
    encrypted: bool = False
    offsite: bool = False
    plaintext_sha256: str | None = None


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_encryption_key(settings: Any) -> bytes:
    """Load a 32-byte key from the configured environment variable."""
    variable = getattr(settings, "backup_encryption_key_env", "BACKUP_ENCRYPTION_KEY")
    value = os.environ.get(variable)
    if not value:
        raise BackupError("encryption_key_missing")
    try:
        key = base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))
    except Exception as exc:  # noqa: BLE001 - normalize malformed key
        raise BackupError("encryption_key_invalid") from exc
    if len(key) != 32:
        raise BackupError("encryption_key_invalid")
    return key


def encrypt_bytes(plaintext: bytes, key: bytes) -> bytes:
    nonce = os.urandom(12)
    ciphertext = AESGCM(key).encrypt(nonce, plaintext, _ENCRYPTION_MAGIC)
    return _ENCRYPTION_MAGIC + nonce + ciphertext


def decrypt_bytes(blob: bytes, key: bytes) -> bytes:
    if not blob.startswith(_ENCRYPTION_MAGIC):
        raise BackupError("bad_encryption_magic")
    nonce = blob[len(_ENCRYPTION_MAGIC): len(_ENCRYPTION_MAGIC) + 12]
    ciphertext = blob[len(_ENCRYPTION_MAGIC) + 12:]
    try:
        return AESGCM(key).decrypt(nonce, ciphertext, _ENCRYPTION_MAGIC)
    except InvalidTag as exc:
        raise BackupError("decryption_failed") from exc


def encrypt_file(source: Path, target: Path, key: bytes) -> tuple[str, int]:
    blob = encrypt_bytes(source.read_bytes(), key)
    target.write_bytes(blob)
    return _sha256(target), len(blob)


def decrypt_file(source: Path, target: Path, key: bytes) -> str:
    plaintext = decrypt_bytes(source.read_bytes(), key)
    target.write_bytes(plaintext)
    return _sha256(target)


def create_offsite_backup(
    backup: BackupManifest,
    backup_path: Path,
    key: bytes,
    offsite_dir: Path,
) -> BackupManifest:
    """Encrypt a staging backup into the configured offsite directory."""
    backup_path = Path(backup_path)
    plaintext_sha = _sha256(backup_path)
    if plaintext_sha != backup.sha256:
        raise BackupError("checksum_mismatch")
    offsite_dir.mkdir(parents=True, exist_ok=True)
    archive = offsite_dir / f"{backup.id}.enc"
    cipher_sha, size = encrypt_file(backup_path, archive, key)
    manifest = replace(
        backup,
        file=archive.name,
        sha256=cipher_sha,
        size_bytes=size,
        encrypted=True,
        offsite=True,
        plaintext_sha256=plaintext_sha,
    )
    _write_manifest(offsite_dir, manifest)
    return manifest


def list_offsite_backups(offsite_dir: Path) -> list[BackupManifest]:
    if not offsite_dir.exists():
        return []
    manifests: list[BackupManifest] = []
    for path in sorted(offsite_dir.glob("manifest-*.json")):
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
            manifest = _manifest_from_payload(payload)
        except (OSError, json.JSONDecodeError, KeyError, ValueError):
            continue
        if manifest.offsite and manifest.encrypted and (offsite_dir / manifest.file).exists():
            manifests.append(manifest)
    return manifests


def restore_offsite_backup(
    archive: Path,
    manifest: BackupManifest,
    target: Path,
    key: bytes,
    *,
    allow_production: bool = False,
) -> BackupManifest:
    """Decrypt an offsite archive and restore it to a staging target."""
    if not allow_production and "production" in str(target).lower():
        raise BackupError("production_restore_blocked")
    if _sha256(Path(archive)) != manifest.sha256:
        raise BackupError("checksum_mismatch")
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.with_name(f"{target.name}.decrypt.tmp")
    try:
        decrypt_file(Path(archive), temp, key)
        if manifest.plaintext_sha256 and _sha256(temp) != manifest.plaintext_sha256:
            raise BackupError("plaintext_checksum_mismatch")
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(temp, target)
    finally:
        temp.unlink(missing_ok=True)
    return replace(
        manifest,
        file=target.name,
        sha256=_sha256(target),
        size_bytes=target.stat().st_size,
    )


def _aware(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def _manifest_path(directory: Path, backup_id: str) -> Path:
    return directory / f"manifest-{backup_id}.json"


def _write_manifest(directory: Path, manifest: BackupManifest) -> None:
    payload = asdict(manifest)
    _manifest_path(directory, manifest.id).write_text(
        json.dumps(payload, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


def _manifest_from_payload(payload: dict) -> BackupManifest:
    return BackupManifest(
        id=str(payload["id"]),
        created_at=str(payload["created_at"]),
        source=str(payload["source"]),
        file=str(payload["file"]),
        sha256=str(payload["sha256"]),
        size_bytes=int(payload["size_bytes"]),
        engine=str(payload.get("engine", "sqlite")),
        database=payload.get("database"),
        retention_days=int(payload.get("retention_days", 14)),
        table_count=int(payload["table_count"]) if payload.get("table_count") is not None else None,
        scope=str(payload.get("scope", "full")),
        encrypted=bool(payload.get("encrypted", False)),
        offsite=bool(payload.get("offsite", False)),
        plaintext_sha256=payload.get("plaintext_sha256"),
    )


def create_backup(
    source: Path,
    directory: Path,
    *,
    retention_days: int = 14,
    engine: str = "sqlite",
    database: str | None = None,
    table_count: int | None = None,
    scope: str = "full",
) -> BackupManifest:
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
        engine=engine,
        database=database,
        retention_days=retention_days,
        table_count=table_count,
        scope=scope,
    )
    _write_manifest(directory, manifest)
    return manifest


def list_backups(directory: Path) -> list[BackupManifest]:
    if not directory.exists():
        return []
    manifests: list[BackupManifest] = []
    for path in sorted(directory.iterdir(), reverse=True):
        if path.suffix not in {".sqlite", ".dump"} or not path.is_file():
            continue
        manifest_path = directory / f"manifest-{path.stem}.json"
        if not manifest_path.exists():
            continue
        try:
            payload = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest = _manifest_from_payload(payload)
        except (OSError, json.JSONDecodeError, KeyError, ValueError):
            continue
        if manifest.file != path.name:
            continue
        manifests.append(manifest)
    return manifests


def restore_backup(
    backup_file: Path,
    target: Path,
    *,
    allow_production: bool = False,
) -> BackupManifest:
    if not allow_production and "production" in str(target).lower():
        raise BackupError("production_restore_blocked")
    manifest_path = backup_file.with_name(f"manifest-{backup_file.stem}.json")
    if not manifest_path.exists():
        raise BackupError("manifest_not_found")
    try:
        payload = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest = _manifest_from_payload(payload)
    except (OSError, json.JSONDecodeError, KeyError, ValueError) as exc:
        raise BackupError("manifest_not_found") from exc
    if _sha256(backup_file) != manifest.sha256:
        raise BackupError("checksum_mismatch")
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.with_name(f"{target.name}.tmp")
    shutil.copy2(backup_file, temp)
    os.replace(temp, target)
    return BackupManifest(
        id=manifest.id,
        created_at=manifest.created_at,
        source=manifest.source,
        file=target.name,
        sha256=_sha256(target),
        size_bytes=target.stat().st_size,
        engine=manifest.engine,
        database=manifest.database,
        retention_days=manifest.retention_days,
        table_count=manifest.table_count,
        scope=manifest.scope,
    )


def _run_command(cmd: list[str], env: dict[str, str] | None = None):
    return subprocess.run(cmd, env=env, capture_output=True, text=True)


def _pg_env(source_url: str) -> tuple[dict[str, str], Any]:
    parsed = make_url(source_url)
    env = os.environ.copy()
    if parsed.password:
        env["PGPASSWORD"] = parsed.password
    return env, parsed


def _pg_conninfo(parsed: object, database: str | None = None) -> str:
    host = getattr(parsed, "host", None) or "localhost"
    port = getattr(parsed, "port", None)
    user = getattr(parsed, "username", None)
    dbname = database or getattr(parsed, "database", None)

    def quote(value: object) -> str:
        text_value = str(value)
        if re.fullmatch(r"[A-Za-z0-9_.-]+", text_value):
            return text_value
        return "'" + text_value.replace("\\", "\\\\").replace("'", "\\'") + "'"

    parts = [f"host={quote(host)}"]
    if port:
        parts.append(f"port={quote(port)}")
    if user:
        parts.append(f"user={quote(user)}")
    parts.append(f"dbname={quote(dbname)}")
    return " ".join(parts)


def _redacted_url(source_url: str) -> str:
    return str(make_url(source_url).set(password="***"))


def _pg_scalar(source_url: str, query: str) -> int:
    engine: Engine = create_engine(source_url, isolation_level="AUTOCOMMIT")
    try:
        with engine.connect() as conn:
            value = conn.execute(text(query)).scalar()
            return int(value or 0)
    finally:
        engine.dispose()


def _quote_identifier(name: str) -> str:
    if not _PG_NAME_RE.fullmatch(name):
        raise BackupError("invalid_identifier")
    return '"' + name.replace('"', '""') + '"'


def _create_staging_database(source_url: str, staging_database: str) -> None:
    ident = _quote_identifier(staging_database)
    engine: Engine = create_engine(source_url, isolation_level="AUTOCOMMIT")
    try:
        with engine.connect() as conn:
            conn.execute(text(f"DROP DATABASE IF EXISTS {ident} WITH (FORCE)"))
            conn.execute(text(f"CREATE DATABASE {ident}"))
    finally:
        engine.dispose()


def _drop_staging_database(source_url: str, staging_database: str) -> None:
    ident = _quote_identifier(staging_database)
    engine: Engine = create_engine(source_url, isolation_level="AUTOCOMMIT")
    try:
        with engine.connect() as conn:
            conn.execute(text(f"DROP DATABASE IF EXISTS {ident} WITH (FORCE)"))
    finally:
        engine.dispose()


def _validate_staging(staging_url: Any, expected_tables: int | None) -> int:
    engine: Engine = create_engine(staging_url)
    try:
        with engine.connect() as conn:
            actual = int(
                conn.execute(
                    text(
                        "SELECT count(*) FROM information_schema.tables "
                        "WHERE table_schema = 'public' AND table_type = 'BASE TABLE'"
                    )
                ).scalar()
                or 0
            )
    finally:
        engine.dispose()
    if expected_tables is not None and actual != int(expected_tables):
        raise BackupError("staging_validation_failed")
    return actual


def create_postgres_backup(
    source_url: str,
    directory: Path,
    *,
    retention_days: int = 14,
) -> BackupManifest:
    if shutil.which("pg_dump") is None:
        raise BackupError("pg_dump_not_found")
    parsed = make_url(source_url)
    if parsed.database is None:
        raise BackupError("invalid_database_url")
    directory.mkdir(parents=True, exist_ok=True)
    backup_id = f"{datetime.now(UTC):%Y%m%dT%H%M%SZ}-{uuid.uuid4().hex[:8]}"
    target = directory / f"{backup_id}.dump"
    env, parsed = _pg_env(source_url)
    cmd = [
        "pg_dump",
        "--format=custom",
        "--no-owner",
        "--no-privileges",
        "--dbname",
        _pg_conninfo(parsed),
        "--file",
        str(target),
    ]
    try:
        proc = _run_command(cmd, env)
        if proc.returncode != 0:
            raise BackupError(f"pg_dump_failed: {(proc.stderr or proc.stdout)[:500]}")
        table_count = _pg_scalar(
            source_url,
            "SELECT count(*) FROM information_schema.tables "
            "WHERE table_schema = 'public' AND table_type = 'BASE TABLE'",
        )
        manifest = BackupManifest(
            id=backup_id,
            created_at=datetime.now(UTC).isoformat(),
            source=_redacted_url(source_url),
            file=target.name,
            sha256=_sha256(target),
            size_bytes=target.stat().st_size,
            engine="postgresql",
            database=parsed.database,
            retention_days=retention_days,
            table_count=table_count,
            scope="full",
        )
        _write_manifest(directory, manifest)
        return manifest
    except Exception:
        target.unlink(missing_ok=True)
        raise


def restore_postgres_staging(
    dump_path: Path,
    manifest: BackupManifest,
    *,
    staging_database: str,
    source_url: str,
) -> BackupManifest:
    if shutil.which("pg_restore") is None:
        raise BackupError("pg_restore_not_found")
    if _sha256(dump_path) != manifest.sha256:
        raise BackupError("checksum_mismatch")
    _quote_identifier(staging_database)
    _create_staging_database(source_url, staging_database)
    try:
        env, parsed = _pg_env(source_url)
        cmd = [
            "pg_restore",
            "--clean",
            "--if-exists",
            "--no-owner",
            "--no-privileges",
            "--dbname",
            _pg_conninfo(parsed, staging_database),
            str(dump_path),
        ]
        proc = _run_command(cmd, env)
        if proc.returncode != 0:
            raise BackupError(f"pg_restore_failed: {(proc.stderr or proc.stdout)[:500]}")
        staging_url = make_url(source_url).set(database=staging_database)
        _validate_staging(staging_url, manifest.table_count)
    except Exception:
        _drop_staging_database(source_url, staging_database)
        raise
    return manifest


def prune_backups(
    directory: Path,
    retention_days: int,
    *,
    keep_ids: set[str] | None = None,
    now: datetime | None = None,
) -> list[str]:
    if not directory.exists():
        return []
    keep = keep_ids or set()
    cutoff = _aware(now or datetime.now(UTC)) - timedelta(days=retention_days)
    removed: list[str] = []
    for manifest in list_backups(directory):
        if manifest.id in keep:
            continue
        try:
            created = _aware(datetime.fromisoformat(manifest.created_at))
        except ValueError:
            continue
        if created >= cutoff:
            continue
        backup_file = directory / manifest.file
        if backup_file.exists():
            backup_file.unlink()
        manifest_path = _manifest_path(directory, manifest.id)
        if manifest_path.exists():
            manifest_path.unlink()
        removed.append(manifest.id)
    return removed


def create_database_backup(settings, directory: Path) -> BackupManifest:
    url = settings.database_url
    if url.startswith("sqlite:///"):
        path = Path(url.removeprefix("sqlite:///"))
        if not str(path):
            raise BackupError("invalid_sqlite_url")
        return create_backup(
            path,
            directory,
            retention_days=settings.backup_retention_days,
        )
    if url.startswith(("postgresql+psycopg://", "postgresql://")):
        return create_postgres_backup(
            url,
            directory,
            retention_days=settings.backup_retention_days,
        )
    raise BackupError("unsupported_database_engine")