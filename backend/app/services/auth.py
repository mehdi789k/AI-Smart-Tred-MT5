"""Authentication service: PBKDF2 passwords and opaque bearer tokens (P9-T1)."""

from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AuthToken, User

PASSWORD_ITERATIONS = 260_000
TOKEN_TTL = timedelta(hours=24)


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt.encode("utf-8"), PASSWORD_ITERATIONS
    )
    return f"pbkdf2_sha256${PASSWORD_ITERATIONS}${salt}${digest.hex()}"


def verify_password(password: str, hashed: str) -> bool:
    try:
        algorithm, iterations, salt, expected = hashed.split("$", 3)
    except ValueError:
        return False
    if algorithm != "pbkdf2_sha256":
        return False
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        int(iterations),
    )
    return hmac.compare_digest(digest.hex(), expected)


def _token_hash(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def create_user(
    db: Session,
    *,
    username: str,
    password: str,
    role: str = "user",
) -> User:
    username = username.strip()
    if not username or len(username) > 128:
        raise ValueError("invalid_username")
    if len(password) < 8 or len(password) > 1024:
        raise ValueError("weak_password")
    if db.scalar(select(User).where(User.username == username)) is not None:
        raise ValueError("username_taken")
    user = User(
        username=username,
        password_hash=hash_password(password),
        role=role,
        is_active=True,
        created_at=datetime.now(UTC),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def authenticate(db: Session, *, username: str, password: str) -> User | None:
    user = db.scalar(
        select(User).where(
            User.username == username.strip(),
            User.is_active.is_(True),
        )
    )
    if user is None:
        return None
    if not verify_password(password, user.password_hash):
        return None
    return user


def issue_token(db: Session, user: User) -> tuple[str, AuthToken]:
    raw = secrets.token_urlsafe(32)
    token = AuthToken(
        user_id=user.id,
        token_hash=_token_hash(raw),
        expires_at=datetime.now(UTC) + TOKEN_TTL,
        created_at=datetime.now(UTC),
    )
    db.add(token)
    db.commit()
    db.refresh(token)
    return raw, token


def get_user_for_token(db: Session, raw: str) -> User | None:
    token = db.scalar(
        select(AuthToken).where(
            AuthToken.token_hash == _token_hash(raw),
            AuthToken.revoked_at.is_(None),
        )
    )
    if token is None or _as_utc(token.expires_at) <= datetime.now(UTC):
        return None
    return db.get(User, token.user_id)


def revoke_token(db: Session, raw: str) -> bool:
    token = db.scalar(select(AuthToken).where(AuthToken.token_hash == _token_hash(raw)))
    if token is None or token.revoked_at is not None:
        return False
    token.revoked_at = datetime.now(UTC)
    db.commit()
    return True