"""Scheduled, idempotent ML training worker (P5-T4).

Guarantees:
- a per-(symbol, timeframe) lock prevents concurrent training;
- identical training data is skipped (one training effect per data version);
- failures roll back, leave the active model untouched, and are logged;
- a new model is registered per trained data version, and promoted only when
  explicitly enabled or when it beats the current active accuracy.
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime, timedelta
from typing import Any

import numpy as np
from sqlalchemy import exc as sa_exc
from sqlalchemy.orm import Session

from app.models.ml import MlModel, MlTrainingRun, MlWorkerLock, MlWorkerRun
from app.services.ml.registry import validate_model_schema
from app.services.ml.train import (
    TrainedModel,
    train_model,
)

MIN_BARS = 60
DEFAULT_TTL_SECONDS = 300


class WorkerLockedError(RuntimeError):
    pass


def _json_default(value: object) -> Any:
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, (int, float)):
        return float(value)
    return str(value)


def compute_fingerprint(bars: list[dict[str, Any]]) -> str:
    payload = json.dumps(
        bars, sort_keys=True, separators=(",", ":"), default=_json_default
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _now() -> datetime:
    return datetime.now(UTC)


def _as_utc(value: datetime) -> datetime:
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


def acquire_lock(
    db: Session,
    symbol: str,
    timeframe: str,
    owner: str,
    *,
    ttl_seconds: int = DEFAULT_TTL_SECONDS,
) -> bool:
    now = _now()
    lock = db.get(MlWorkerLock, (symbol, timeframe))
    if lock is not None and _as_utc(lock.expires_at) > now:
        if lock.owner == owner:
            return True
        return False
    if lock is not None:
        db.delete(lock)
        db.flush()
    lock = MlWorkerLock(
        symbol=symbol,
        timeframe=timeframe,
        owner=owner,
        acquired_at=now,
        expires_at=now + timedelta(seconds=ttl_seconds),
    )
    db.add(lock)
    try:
        db.commit()
    except sa_exc.IntegrityError:
        db.rollback()
        return False
    return True


def release_lock(db: Session, symbol: str, timeframe: str, owner: str) -> None:
    lock = db.get(MlWorkerLock, (symbol, timeframe))
    if lock is not None and lock.owner == owner:
        db.delete(lock)
        db.commit()


def _log(
    db: Session,
    *,
    symbol: str,
    timeframe: str,
    status: str,
    message: str | None = None,
    fingerprint: str | None = None,
    run_id: int | None = None,
    model_id: int | None = None,
    model_version: int | None = None,
) -> None:
    db.add(
        MlWorkerRun(
            symbol=symbol,
            timeframe=timeframe,
            status=status,
            message=message,
            data_fingerprint=fingerprint,
            run_id=run_id,
            model_id=model_id,
            model_version=model_version,
        )
    )
    db.commit()


def _active_model(db: Session, symbol: str, timeframe: str) -> MlModel | None:
    from sqlalchemy import select

    statement = (
        select(MlModel)
        .where(
            MlModel.symbol == symbol,
            MlModel.timeframe == timeframe,
            MlModel.is_active.is_(True),
        )
        .order_by(MlModel.version.desc())
        .limit(1)
    )
    return db.execute(statement).scalars().first()


def _latest_completed_run(
    db: Session, symbol: str, timeframe: str
) -> MlTrainingRun | None:
    from sqlalchemy import select

    statement = (
        select(MlTrainingRun)
        .where(
            MlTrainingRun.symbol == symbol,
            MlTrainingRun.timeframe == timeframe,
            MlTrainingRun.status == "completed",
        )
        .order_by(MlTrainingRun.id.desc())
        .limit(1)
    )
    return db.execute(statement).scalars().first()


def _metrics_accuracy(metrics: dict[str, float]) -> float:
    return float(metrics.get("accuracy", 0.0))


def _build_model(
    trained: TrainedModel, symbol: str, timeframe: str, version: int
) -> MlModel:
    return MlModel(
        symbol=symbol,
        timeframe=timeframe,
        version=version,
        model_type=trained.metadata["model_type"],
        feature_columns=list(trained.feature_columns),
        schema_version=str(trained.metadata["schema_version"]),
        metrics=dict(trained.metrics),
        artifact_sha256=hashlib.sha256(trained.artifact).hexdigest(),
        artifact_bytes=len(trained.artifact),
        artifact=trained.artifact,
        status="candidate",
        is_active=False,
        promoted_at=None,
    )


def _next_version(db: Session, symbol: str, timeframe: str) -> int:
    from sqlalchemy import select

    statement = (
        select(MlModel.version)
        .where(MlModel.symbol == symbol, MlModel.timeframe == timeframe)
        .order_by(MlModel.version.desc())
        .limit(1)
    )
    latest = db.execute(statement).scalar_one_or_none()
    return 1 if latest is None else int(latest) + 1


def run_training_job(
    db: Session,
    *,
    symbol: str,
    timeframe: str,
    bars: list[dict[str, Any]],
    owner: str = "scheduler",
    ttl_seconds: int = DEFAULT_TTL_SECONDS,
    min_bars: int = MIN_BARS,
    auto_promote: bool = False,
    max_model_bytes: int | None = None,
    model_type: str = "logistic_regression",
) -> dict[str, Any]:
    """Train/register/promote for one key, safely and idempotently.

    Returns a result dict with ``status`` in {trained, skipped, locked, failed}.
    """
    fingerprint = compute_fingerprint(bars)
    if len(bars) < min_bars:
        _log(
            db,
            symbol=symbol,
            timeframe=timeframe,
            status="failed",
            message=f"insufficient bars: {len(bars)} < {min_bars}",
            fingerprint=fingerprint,
        )
        return {"status": "failed", "reason": "insufficient_bars", "fingerprint": fingerprint}

    if not acquire_lock(db, symbol, timeframe, owner, ttl_seconds=ttl_seconds):
        _log(
            db,
            symbol=symbol,
            timeframe=timeframe,
            status="locked",
            message="lock held by another worker",
            fingerprint=fingerprint,
        )
        return {"status": "locked", "reason": "lock_held", "fingerprint": fingerprint}

    try:
        latest = _latest_completed_run(db, symbol, timeframe)
        if latest is not None and latest.data_fingerprint == fingerprint:
            _log(
                db,
                symbol=symbol,
                timeframe=timeframe,
                status="skipped",
                message="training data unchanged",
                fingerprint=fingerprint,
                run_id=latest.id,
            )
            return {
                "status": "skipped",
                "reason": "unchanged_data",
                "run_id": latest.id,
                "fingerprint": fingerprint,
            }

        trained = train_model(
            bars,
            max_model_bytes=max_model_bytes,
            model_type=model_type,
            data_fingerprint=fingerprint,
            trained_by="scheduler",
        )
        validate_model_schema(
            trained.feature_columns,
            str(trained.metadata["schema_version"]),
        )

        run = MlTrainingRun(
            symbol=symbol,
            timeframe=timeframe,
            model_type=model_type,
            feature_columns=list(trained.feature_columns),
            metrics=dict(trained.metrics),
            artifact_sha256=hashlib.sha256(trained.artifact).hexdigest(),
            artifact_bytes=len(trained.artifact),
            artifact=trained.artifact,
            status="completed",
            error=None,
            data_fingerprint=fingerprint,
        )
        db.add(run)
        db.flush()

        model = _build_model(trained, symbol, timeframe, _next_version(db, symbol, timeframe))
        db.add(model)

        active = _active_model(db, symbol, timeframe)
        promoted = False
        if auto_promote and (
            active is None
            or _metrics_accuracy(trained.metrics) >= _metrics_accuracy(active.metrics)
        ):
            model.is_active = True
            model.status = "active"
            model.promoted_at = _now()
            if active is not None:
                active.is_active = False
                active.status = "archived"
            promoted = True

        db.commit()
        db.refresh(run)
        db.refresh(model)
        _log(
            db,
            symbol=symbol,
            timeframe=timeframe,
            status="success",
            message="trained" + (" and promoted" if promoted else ""),
            fingerprint=fingerprint,
            run_id=run.id,
            model_id=model.id,
            model_version=model.version,
        )
        return {
            "status": "trained",
            "reason": "promoted" if promoted else "registered",
            "run_id": run.id,
            "model_id": model.id,
            "version": model.version,
            "promoted": promoted,
            "fingerprint": fingerprint,
        }
    except Exception as exc:  # noqa: BLE001 - worker must never leave partial state
        db.rollback()
        _log(
            db,
            symbol=symbol,
            timeframe=timeframe,
            status="failed",
            message=f"{type(exc).__name__}: {exc}",
            fingerprint=fingerprint,
        )
        return {"status": "failed", "reason": type(exc).__name__, "fingerprint": fingerprint}
    finally:
        release_lock(db, symbol, timeframe, owner)


__all__ = [
    "DEFAULT_TTL_SECONDS",
    "MIN_BARS",
    "WorkerLockedError",
    "acquire_lock",
    "compute_fingerprint",
    "release_lock",
    "run_training_job",
]