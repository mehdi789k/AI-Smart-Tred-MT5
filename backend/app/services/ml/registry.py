"""Model registry and promotion (P5-T3).

Invariants:
- one active model per (symbol, timeframe) enforced by a partial unique index;
- version numbers are unique per (symbol, timeframe) and increment on register;
- immutable fields (feature_columns, metrics, artifact) never change after insert;
- promotion deactivates the previous active model and archives it.
"""

from __future__ import annotations

from datetime import UTC, datetime

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.ml import MlModel, MlTrainingRun
from ml.features import add_features

SCHEMA_VERSION = "1"
_ACTIVE_STATUS = "active"
_CANDIDATE_STATUS = "candidate"
_ARCHIVED_STATUS = "archived"
_REJECTED_STATUS = "rejected"


class FeatureSchemaMismatchError(ValueError):
    pass


class ModelNotFoundError(LookupError):
    pass


class PromotionError(ValueError):
    pass


def _dummy_frame() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "open": [1.0, 1.1],
            "high": [1.2, 1.3],
            "low": [0.9, 1.0],
            "close": [1.1, 1.2],
            "volume": [100.0, 110.0],
            "spread": [0.0001, 0.0002],
        }
    )


def canonical_feature_columns() -> list[str]:
    """Feature columns produced by ``add_features`` with the default windows."""
    frame = _dummy_frame()
    features = add_features(frame)
    return [column for column in features.columns if column not in frame.columns]


def validate_model_schema(feature_columns: list[str], schema_version: str) -> None:
    """Public wrapper around the feature/schema validation used at registration."""
    _validate_schema(feature_columns, schema_version)


def _validate_schema(feature_columns: list[str], schema_version: str) -> None:
    if schema_version != SCHEMA_VERSION:
        raise FeatureSchemaMismatchError(
            f"unsupported schema_version {schema_version!r} (expected {SCHEMA_VERSION!r})"
        )
    canonical = set(canonical_feature_columns())
    unknown = [column for column in feature_columns if column not in canonical]
    if unknown:
        raise FeatureSchemaMismatchError(f"unknown feature columns: {unknown}")
    if not feature_columns:
        raise FeatureSchemaMismatchError("feature_columns must not be empty")


def _next_version(db: Session, symbol: str, timeframe: str) -> int:
    statement = (
        select(MlModel.version)
        .where(MlModel.symbol == symbol, MlModel.timeframe == timeframe)
        .order_by(MlModel.version.desc())
        .limit(1)
    )
    latest = db.execute(statement).scalar_one_or_none()
    return 1 if latest is None else int(latest) + 1


def register_model(
    db: Session,
    *,
    symbol: str,
    timeframe: str,
    model_type: str,
    feature_columns: list[str],
    metrics: dict[str, float],
    artifact: bytes,
    artifact_sha256: str,
    artifact_bytes: int,
    schema_version: str = SCHEMA_VERSION,
) -> MlModel:
    _validate_schema(feature_columns, schema_version)
    version = _next_version(db, symbol, timeframe)
    model = MlModel(
        symbol=symbol,
        timeframe=timeframe,
        version=version,
        model_type=model_type,
        feature_columns=list(feature_columns),
        schema_version=schema_version,
        metrics=dict(metrics),
        artifact_sha256=artifact_sha256,
        artifact_bytes=artifact_bytes,
        artifact=artifact,
        status=_CANDIDATE_STATUS,
        is_active=False,
        promoted_at=None,
    )
    db.add(model)
    db.commit()
    db.refresh(model)
    return model


def register_model_from_run(db: Session, run: MlTrainingRun) -> MlModel:
    return register_model(
        db,
        symbol=run.symbol,
        timeframe=run.timeframe,
        model_type=run.model_type,
        feature_columns=list(run.feature_columns),
        metrics=dict(run.metrics),
        artifact=run.artifact,
        artifact_sha256=run.artifact_sha256,
        artifact_bytes=run.artifact_bytes,
        schema_version="1",
    )


def _active_model(
    db: Session,
    symbol: str,
    timeframe: str,
    exclude_id: int | None = None,
) -> MlModel | None:
    statement = select(MlModel).where(
        MlModel.symbol == symbol,
        MlModel.timeframe == timeframe,
        MlModel.is_active.is_(True),
    )
    if exclude_id is not None:
        statement = statement.where(MlModel.id != exclude_id)
    return db.execute(statement).scalars().first()


def promote_model(db: Session, model_id: int) -> MlModel:
    model = db.get(MlModel, model_id)
    if model is None:
        raise ModelNotFoundError(model_id)
    if model.is_active:
        raise PromotionError("model is already active")
    if model.status == _REJECTED_STATUS:
        raise PromotionError("rejected models cannot be promoted")

    _validate_schema(model.feature_columns, model.schema_version)

    previous = _active_model(db, model.symbol, model.timeframe, exclude_id=model.id)
    if previous is not None:
        previous.is_active = False
        previous.status = _ARCHIVED_STATUS

    model.is_active = True
    model.status = _ACTIVE_STATUS
    model.promoted_at = datetime.now(UTC)
    db.commit()
    db.refresh(model)
    return model


def reject_model(db: Session, model_id: int) -> MlModel:
    model = db.get(MlModel, model_id)
    if model is None:
        raise ModelNotFoundError(model_id)
    if model.is_active:
        raise PromotionError("active models cannot be rejected; promote or archive first")
    model.status = _REJECTED_STATUS
    db.commit()
    db.refresh(model)
    return model


def list_models(
    db: Session,
    *,
    symbol: str | None = None,
    timeframe: str | None = None,
    active_only: bool = False,
) -> list[MlModel]:
    statement = select(MlModel).order_by(MlModel.symbol, MlModel.timeframe, MlModel.version)
    if symbol is not None:
        statement = statement.where(MlModel.symbol == symbol)
    if timeframe is not None:
        statement = statement.where(MlModel.timeframe == timeframe)
    if active_only:
        statement = statement.where(MlModel.is_active.is_(True))
    return list(db.execute(statement).scalars().all())