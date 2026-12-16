"""Create/update a local app user and set a password without echoing it."""

from __future__ import annotations

import getpass
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from sqlalchemy import select  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
from app.models import AuthToken, User  # noqa: E402
from app.services import auth as auth_service  # noqa: E402


def main() -> int:
    if "--help" in sys.argv or "-h" in sys.argv:
        print("Usage: set_user_password.py")
        print("Prompts for username, password (hidden) and optional role.")
        print("Creates the user if missing; otherwise updates the password/role.")
        print("Revokes existing tokens for that user. Password is never printed.")
        return 0

    username = input("Username (admin or mehdi): ").strip()
    if not username:
        print("Username is required.", file=sys.stderr)
        return 2

    password = getpass.getpass("New password: ")
    if len(password) < 8 or len(password) > 1024:
        print("Password must be 8-1024 characters.", file=sys.stderr)
        return 2
    if password != getpass.getpass("Confirm password: "):
        print("Passwords do not match.", file=sys.stderr)
        return 2

    role = input("Role [user/admin] (default user): ").strip().lower() or "user"
    if role not in {"user", "admin"}:
        print("Role must be user or admin.", file=sys.stderr)
        return 2

    db = SessionLocal()
    try:
        user = db.scalar(select(User).where(User.username == username))
        if user is None:
            user = auth_service.create_user(db, username=username, password=password, role=role)
            action = "created"
        else:
            user.password_hash = auth_service.hash_password(password)
            user.role = role
            user.is_active = True
            db.commit()
            db.refresh(user)
            action = "updated"

        db.query(AuthToken).filter(AuthToken.user_id == user.id).delete()
        db.commit()
        print(f"User {username!r} {action}; existing sessions revoked.")
        return 0
    except Exception as exc:
        db.rollback()
        print(f"Failed: {exc}", file=sys.stderr)
        return 1
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())