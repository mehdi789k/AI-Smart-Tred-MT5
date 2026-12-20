from __future__ import annotations

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.routes.auth import current_user
from app.core.db import get_db
from app.models import User
from app.models.ml import MlModel, MlTrainingRun
from app.services.ml.registry import (
    FeatureSchemaMismatchError,
    ModelNotFoundError,
    PromotionError,
    promote_model,
    register_model_from_run,
)
from app.services.ml.registry import list_models as list_models_service
from app.services.ml.train import (
    MAX_MODEL_BYTES,
    InsufficientTrainingDataError,
    ModelTooLargeError,
    load_bars,
    load_closed_trades,
    train_and_persist,
    train_and_persist_from_trades,
)

router = APIRouter(prefix="/api", tags=["ml"])

DbSession = Annotated[Session, Depends(get_db)]


class BarIn(BaseModel):
    open: float
    high: float
    low: float
    close: float
    volume: float = 0.0
    spread: float | None = None


class TrainingRunRequest(BaseModel):
    symbol: str = Field(min_length=1, max_length=128)
    timeframe: str = Field(min_length=1, max_length=16)
    bars: list[BarIn] = Field(min_length=1)
    model_type: str = "logistic_regression"
    horizon: int = Field(default=1, ge=1)
    threshold: float = Field(default=0.0, ge=0)
    cost_bps: float = 0.0
    max_model_bytes: int | None = Field(default=None, gt=0)


class TrainingRunResponse(BaseModel):
    id: int
    symbol: str
    timeframe: str
    model_type: str
    status: str
    metrics: dict[str, float]
    artifact_bytes: int
    artifact_sha256: str
    feature_columns: list[str]


class TradeTrainingRequest(BaseModel):
    symbol: str = Field(min_length=1, max_length=128)
    timeframe: str = Field(min_length=1, max_length=16)
    model_type: str = "logistic_regression"
    max_model_bytes: int | None = Field(default=None, gt=0)


class ModelRegisterRequest(BaseModel):
    run_id: int


class ModelResponse(BaseModel):
    id: int
    symbol: str
    timeframe: str
    version: int
    model_type: str
    status: str
    is_active: bool
    schema_version: str
    metrics: dict[str, float]
    artifact_bytes: int
    artifact_sha256: str
    feature_columns: list[str]
    promoted_at: datetime | None


@router.post("/ml/models", response_model=ModelResponse, status_code=201)
def register_model(
    user: Annotated[User, Depends(current_user)],
    payload: ModelRegisterRequest,
    db: DbSession,
) -> ModelResponse:
    run = db.get(MlTrainingRun, payload.run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="training run not found")
    try:
        model = register_model_from_run(db, run)
    except FeatureSchemaMismatchError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return _model_response(model)


@router.post("/ml/models/{model_id}/promote", response_model=ModelResponse)
def promote(
    user: Annotated[User, Depends(current_user)],
    model_id: int,
    db: DbSession,
) -> ModelResponse:
    try:
        model = promote_model(db, model_id)
    except ModelNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except PromotionError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return _model_response(model)


@router.get("/ml/models", response_model=list[ModelResponse])
def list_models_endpoint(
    user: Annotated[User, Depends(current_user)],
    db: DbSession,
    symbol: str | None = None,
    timeframe: str | None = None,
    active_only: bool = False,
) -> list[ModelResponse]:
    models = list_models_service(
        db,
        symbol=symbol,
        timeframe=timeframe,
        active_only=active_only,
    )
    return [_model_response(model) for model in models]


def _model_response(model: MlModel) -> ModelResponse:
    return ModelResponse(
        id=model.id,
        symbol=model.symbol,
        timeframe=model.timeframe,
        version=model.version,
        model_type=model.model_type,
        status=model.status,
        is_active=model.is_active,
        schema_version=model.schema_version,
        metrics=model.metrics,
        artifact_bytes=model.artifact_bytes,
        artifact_sha256=model.artifact_sha256,
        feature_columns=model.feature_columns,
        promoted_at=model.promoted_at,
    )


@router.post(
    "/ml/training/runs",
    response_model=TrainingRunResponse,
    status_code=201,
)
def create_training_run(
    user: Annotated[User, Depends(current_user)],
    payload: TrainingRunRequest,
    db: DbSession,
) -> TrainingRunResponse:
    bars = [bar.model_dump() for bar in payload.bars]
    try:
        run, _artifact = train_and_persist(
            db,
            symbol=payload.symbol,
            timeframe=payload.timeframe,
            bars=bars,
            model_type=payload.model_type,
            horizon=payload.horizon,
            threshold=payload.threshold,
            cost_bps=payload.cost_bps,
            max_model_bytes=payload.max_model_bytes,
        )
    except ModelTooLargeError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except InsufficientTrainingDataError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return TrainingRunResponse(
        id=run.id,
        symbol=run.symbol,
        timeframe=run.timeframe,
        model_type=run.model_type,
        status=run.status,
        metrics=run.metrics,
        artifact_bytes=run.artifact_bytes,
        artifact_sha256=run.artifact_sha256,
        feature_columns=run.feature_columns,
    )


@router.post(
    "/ml/training/runs/from-trades",
    response_model=TrainingRunResponse,
    status_code=201,
)
def create_training_run_from_trades(
    user: Annotated[User, Depends(current_user)],
    payload: TradeTrainingRequest,
    db: DbSession,
) -> TrainingRunResponse:
    """Train a model from closed paper/backtest trades for a symbol/timeframe."""
    bars = load_bars(db, symbol=payload.symbol, timeframe=payload.timeframe)
    trades = load_closed_trades(db, symbol=payload.symbol, timeframe=payload.timeframe)
    try:
        run, _artifact = train_and_persist_from_trades(
            db,
            symbol=payload.symbol,
            timeframe=payload.timeframe,
            bars=bars,
            trades=trades,
            model_type=payload.model_type,
            max_model_bytes=payload.max_model_bytes,
        )
    except ModelTooLargeError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except InsufficientTrainingDataError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return TrainingRunResponse(
        id=run.id,
        symbol=run.symbol,
        timeframe=run.timeframe,
        model_type=run.model_type,
        status=run.status,
        metrics=run.metrics,
        artifact_bytes=run.artifact_bytes,
        artifact_sha256=run.artifact_sha256,
        feature_columns=run.feature_columns,
    )


@router.get("/ml/training/runs/{run_id}", response_model=TrainingRunResponse)
def get_training_run(
    user: Annotated[User, Depends(current_user)],
    run_id: int,
    db: DbSession,
) -> TrainingRunResponse:
    run = db.get(MlTrainingRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="training run not found")
    return TrainingRunResponse(
        id=run.id,
        symbol=run.symbol,
        timeframe=run.timeframe,
        model_type=run.model_type,
        status=run.status,
        metrics=run.metrics,
        artifact_bytes=run.artifact_bytes,
        artifact_sha256=run.artifact_sha256,
        feature_columns=run.feature_columns,
    )


@router.get("/ml/training/runs", response_model=list[TrainingRunResponse])
def list_training_runs(
    user: Annotated[User, Depends(current_user)],
    db: DbSession,
) -> list[TrainingRunResponse]:
    runs = db.query(MlTrainingRun).order_by(MlTrainingRun.id).all()
    return [
        TrainingRunResponse(
            id=run.id,
            symbol=run.symbol,
            timeframe=run.timeframe,
            model_type=run.model_type,
            status=run.status,
            metrics=run.metrics,
            artifact_bytes=run.artifact_bytes,
            artifact_sha256=run.artifact_sha256,
            feature_columns=run.feature_columns,
        )
        for run in runs
    ]


def default_max_model_bytes() -> int:
    return MAX_MODEL_BYTES