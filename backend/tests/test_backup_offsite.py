from __future__ import annotations

import hashlib
import os
import sqlite3
from pathlib import Path

import pytest
from app.services.backup import (
    BackupError,
    create_backup,
    create_offsite_backup,
    decrypt_bytes,
    encrypt_bytes,
    list_offsite_backups,
    load_encryption_key,
    restore_offsite_backup,
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _sqlite_source(path: Path) -> None:
    conn = sqlite3.connect(path)
    try:
        conn.execute("CREATE TABLE t (v INTEGER NOT NULL)")
        conn.executemany("INSERT INTO t (v) VALUES (?)", [(1,), (2,), (3,)])
        conn.commit()
    finally:
        conn.close()


def test_encryption_roundtrip_and_tamper_detection() -> None:
    key = os.urandom(32)
    plaintext = b"backup payload"
    blob = encrypt_bytes(plaintext, key)

    assert blob.startswith(b"ASTAENC1\n")
    assert decrypt_bytes(blob, key) == plaintext

    tampered = bytearray(blob)
    tampered[-1] ^= 0x01
    with pytest.raises(BackupError, match="decryption_failed"):
        decrypt_bytes(bytes(tampered), key)


def test_offsite_backup_is_encrypted_and_restores_to_staging(tmp_path: Path) -> None:
    source = tmp_path / "source.sqlite"
    _sqlite_source(source)
    staging_dir = tmp_path / "staging"
    offsite_dir = tmp_path / "offsite"
    key = os.urandom(32)

    backup = create_backup(source, staging_dir)
    manifest = create_offsite_backup(
        backup,
        staging_dir / backup.file,
        key,
        offsite_dir,
    )

    assert manifest.encrypted is True
    assert manifest.offsite is True
    assert manifest.plaintext_sha256 == backup.sha256
    assert manifest.sha256 != backup.sha256
    assert (offsite_dir / manifest.file).read_bytes() != (staging_dir / backup.file).read_bytes()
    assert len(list_offsite_backups(offsite_dir)) == 1

    target = tmp_path / "restored.sqlite"
    restored = restore_offsite_backup(
        offsite_dir / manifest.file,
        manifest,
        target,
        key,
    )
    assert restored.sha256 == _sha256(target)

    conn = sqlite3.connect(target)
    try:
        rows = conn.execute("SELECT v FROM t ORDER BY v").fetchall()
    finally:
        conn.close()
    assert rows == [(1,), (2,), (3,)]


def test_offsite_restore_blocks_production_target(tmp_path: Path) -> None:
    source = tmp_path / "source.sqlite"
    _sqlite_source(source)
    staging_dir = tmp_path / "staging"
    offsite_dir = tmp_path / "offsite"
    key = os.urandom(32)

    backup = create_backup(source, staging_dir)
    manifest = create_offsite_backup(
        backup,
        staging_dir / backup.file,
        key,
        offsite_dir,
    )
    with pytest.raises(BackupError, match="production_restore_blocked"):
        restore_offsite_backup(
            offsite_dir / manifest.file,
            manifest,
            tmp_path / "production" / "restored.sqlite",
            key,
        )


def test_offsite_restore_detects_tampered_archive(tmp_path: Path) -> None:
    source = tmp_path / "source.sqlite"
    _sqlite_source(source)
    staging_dir = tmp_path / "staging"
    offsite_dir = tmp_path / "offsite"
    key = os.urandom(32)

    backup = create_backup(source, staging_dir)
    manifest = create_offsite_backup(
        backup,
        staging_dir / backup.file,
        key,
        offsite_dir,
    )
    archive = offsite_dir / manifest.file
    archive.write_bytes(archive.read_bytes()[:-1] + b"\x00")

    with pytest.raises(BackupError, match="checksum_mismatch"):
        restore_offsite_backup(
            archive,
            manifest,
            tmp_path / "restored.sqlite",
            key,
        )


def test_missing_encryption_key_is_explicit(tmp_path: Path) -> None:
    class Settings:
        backup_encryption_key_env = "AI_SMART_MISSING_BACKUP_KEY"

    with pytest.raises(BackupError, match="encryption_key_missing"):
        load_encryption_key(Settings())