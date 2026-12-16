"""Create or reset a local application user.

Usage:
    python scripts/create_user.py --username admin --generate
    python scripts/create_user.py --username admin --reset
    python scripts/create_user.py --username alice

The generated password is written to a local, git-ignored file and its path is
printed; the value itself is never printed by this tool.
"""

from __future__ import annotations

import argparse
import getpass
import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.core.db import SessionLocal  # noqa: E402
from app.models import User  # noqa: E402
from app.services.auth import create_user, hash_password  # noqa: E402
from sqlalchemy import select  # noqa: E402


def _password_from_args(args: argparse.Namespace) -> str:
    if args.generate:
        password = secrets.token_urlsafe(24)
        path = Path(args.password_file)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"{password}\n", encoding="utf-8")
        print(f"initial password written to {path}")
        return password
    password = getpass.getpass("Password: ")
    if password != getpass.getpass("Confirm password: "):
        raise SystemExit("passwords do not match")
    return password


def main() -> int:
    parser = argparse.ArgumentParser(description="Create or reset a local app user")
    parser.add_argument("--username", required=True)
    parser.add_argument("--role", default="user", choices=("user", "admin"))
    parser.add_argument("--generate", action="store_true")
    parser.add_argument(
        "--password-file",
        default="backups/initial_admin_password.txt",
        help="Where to write a generated password",
    )
    parser.add_argument("--reset", action="store_true")
    args = parser.parse_args()

    password = _password_from_args(args)
    with SessionLocal() as db:
        existing = db.scalar(select(User).where(User.username == args.username))
        if existing is not None:
            if not args.reset:
                print(f"user '{args.username}' already exists; use --reset", file=sys.stderr)
                return 2
            existing.password_hash = hash_password(password)
            existing.is_active = True
            db.commit()
            print(f"password reset for '{args.username}'")
        else:
            create_user(
                db,
                username=args.username,
                password=password,
                role=args.role,
            )
            print(f"created user '{args.username}' ({args.role})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())