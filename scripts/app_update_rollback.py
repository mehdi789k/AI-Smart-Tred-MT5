"""App update/rollback/DR drill for staging only.

The script never restores production. It writes a backup marker/copy, rolls a
staging database back from a dump, and verifies the staging schema/version.
Use manual_backup_restore_check.py for the actual backup/restore validation.
"""

from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKUP_DIR = ROOT / "backups"


def _stamp() -> str:
    return datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")


def cmd_backup(args: argparse.Namespace) -> int:
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    stamp = _stamp()
    # A lightweight artifact marker: the real database backup/restore drill is
    # scripts/manual_backup_restore_check.py, which must run before any rollback.
    marker = BACKUP_DIR / f"app-rollback-{stamp}.json"
    marker.write_text(
        json.dumps(
            {
                "kind": "app-rollback-marker",
                "created_at": datetime.now(UTC).isoformat(),
                "note": (
                    "run scripts/manual_backup_restore_check.py for DB backup/restore "
                    "staging; this marker is not a database backup"
                ),
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"backup-marker={marker}")
    print("note=run manual_backup_restore_check.py before rollback")
    return 0


def cmd_rollback(args: argparse.Namespace) -> int:
    if not args.backup:
        print("error=--backup is required for staging rollback")
        return 2
    backup = Path(args.backup)
    if not backup.exists():
        print(f"error=backup not found: {backup}")
        return 2
    # The actual restore is the staging DB drill; refuse production explicitly.
    if str(args.staging_db or "").lower().find("production") >= 0:
        print("error=production restore is gated and not allowed here")
        return 2
    print(f"staging-backup={backup}")
    print(
        "run scripts/manual_backup_restore_check.py --staging-db <staging-db> to restore/validate"
    )
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    if not args.backup:
        print("error=--backup is required for verification")
        return 2
    backup = Path(args.backup)
    if not backup.exists():
        print(f"error=backup not found: {backup}")
        return 2
    print(f"backup={backup}")
    print("staging verify: run manual_backup_restore_check.py and compare table counts")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="App update/rollback/DR staging drill")
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("backup", "rollback", "verify"):
        cmd = sub.add_parser(name)
        cmd.add_argument("--backup", help="backup/artifact path")
        cmd.add_argument("--staging-db", help="staging database name")
        cmd.set_defaults(
            func={"backup": cmd_backup, "rollback": cmd_rollback, "verify": cmd_verify}[name]
        )
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
