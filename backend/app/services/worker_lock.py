"""Single-runner worker lock with a crash-safe TTL."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.models import WorkerLock


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _aware(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def acquire_lock(
    db: Session,
    *,
    lock_key: str,
    owner: str,
    ttl_seconds: int = 600,
) -> bool:
    now = _utcnow()
    lock = db.get(WorkerLock, lock_key)
    if lock is None:
        db.add(
            WorkerLock(
                lock_key=lock_key,
                owner=owner,
                acquired_at=now,
                expires_at=now + timedelta(seconds=ttl_seconds),
            )
        )
        db.commit()
        return True
    if _aware(lock.expires_at) > now:
        return False
    lock.owner = owner
    lock.acquired_at = now
    lock.expires_at = now + timedelta(seconds=ttl_seconds)
    db.commit()
    return True


def release_lock(db: Session, *, lock_key: str, owner: str) -> None:
    lock = db.get(WorkerLock, lock_key)
    if lock is not None and lock.owner == owner:
        db.delete(lock)
        db.commit()