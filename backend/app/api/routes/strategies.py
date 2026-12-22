from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.routes.auth import current_user
from app.core.db import get_db
from app.models import User
from app.models.strategy import Strategy
from app.schemas.strategy import (
    StrategyCreate,
    StrategyMeta,
    StrategyResponse,
    StrategyUpdate,
    StrategyVersionResponse,
)
from app.services.strategies import service as strategy_service
from app.services.strategies.code_service import (
    StrategyCodeError,
    diff_codes,
    download_code,
    upload_code,
)
from app.services.strategies.registry import registry

router = APIRouter(prefix="/api", tags=["strategies"])

DbSession = Annotated[Session, Depends(get_db)]


@router.get("/meta", response_model=list[StrategyMeta])
def strategy_meta(
    user: Annotated[User, Depends(current_user)],
) -> list[StrategyMeta]:
    return [StrategyMeta(**item) for item in registry.metadata()]


@router.get("/strategies", response_model=list[StrategyResponse])
def list_strategies(
    user: Annotated[User, Depends(current_user)],
    db: DbSession,
) -> list[StrategyResponse]:
    return strategy_service.list_strategies(db)


@router.post("/strategies", response_model=StrategyResponse, status_code=201)
def create_strategy(
    user: Annotated[User, Depends(current_user)],
    payload: StrategyCreate,
    db: DbSession,
) -> StrategyResponse:
    try:
        return strategy_service.create_strategy(db, payload)
    except strategy_service.StrategyValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/strategies/{strategy_id}", response_model=StrategyResponse)
def get_strategy(
    user: Annotated[User, Depends(current_user)],
    strategy_id: int,
    db: DbSession,
) -> StrategyResponse:
    try:
        return strategy_service.get_strategy(db, strategy_id)
    except strategy_service.StrategyNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.patch("/strategies/{strategy_id}", response_model=StrategyResponse)
def update_strategy(
    user: Annotated[User, Depends(current_user)],
    strategy_id: int,
    payload: StrategyUpdate,
    db: DbSession,
) -> StrategyResponse:
    try:
        return strategy_service.update_strategy(db, strategy_id, payload)
    except strategy_service.StrategyNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except strategy_service.StrategyValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/strategies/{strategy_id}/versions", response_model=list[StrategyVersionResponse])
def list_strategy_versions(
    user: Annotated[User, Depends(current_user)],
    strategy_id: int,
    db: DbSession,
) -> list[StrategyVersionResponse]:
    try:
        return strategy_service.list_versions(db, strategy_id)
    except strategy_service.StrategyNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.delete("/strategies/{strategy_id}", status_code=204, response_model=None)
def delete_strategy(
    user: Annotated[User, Depends(current_user)],
    strategy_id: int,
    db: DbSession,
) -> None:
    try:
        strategy_service.delete_strategy(db, strategy_id)
    except strategy_service.StrategyNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return None


@router.post("/strategies/{strategy_id}/versions/{version}/code")
def upload_strategy_code(
    user: Annotated[User, Depends(current_user)],
    strategy_id: int,
    version: int,
    db: DbSession,
    code: str,
    filename: str | None = None,
) -> dict[str, object]:
    try:
        return upload_code(db, strategy_id, version, code, filename)
    except StrategyCodeError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/strategies/{strategy_id}/versions/{version}/code")
def get_strategy_code(
    user: Annotated[User, Depends(current_user)],
    strategy_id: int,
    version: int,
    db: DbSession,
) -> dict[str, str]:
    try:
        return {"code": download_code(db, strategy_id, version)}
    except StrategyCodeError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/strategies/{strategy_id}/versions/{version_from}/diff/{version_to}")
def diff_strategy_versions(
    user: Annotated[User, Depends(current_user)],
    strategy_id: int,
    version_from: int,
    version_to: int,
    db: DbSession,
) -> dict[str, object]:
    try:
        return diff_codes(db, strategy_id, version_from, version_to)
    except StrategyCodeError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/strategies/{strategy_id}/versions/{version}/execution-check")
def check_execution(
    user: Annotated[User, Depends(current_user)],
    strategy_id: int,
    version: int,
    code: str,
    db: DbSession,
) -> dict[str, object]:
    from app.core.config import get_settings
    from app.services.strategies.execution_policy import evaluate_execution

    strategy = db.get(Strategy, strategy_id)
    if strategy is None:
        raise HTTPException(status_code=404, detail="strategy not found")
    target = next((item for item in strategy.versions if item.version == version), None)
    if target is None:
        raise HTTPException(status_code=404, detail="strategy version not found")
    return evaluate_execution(db, strategy, target, code, get_settings())