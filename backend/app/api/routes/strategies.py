from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.schemas.strategy import (
    StrategyCreate,
    StrategyMeta,
    StrategyResponse,
    StrategyUpdate,
    StrategyVersionResponse,
)
from app.services.strategies import service as strategy_service
from app.services.strategies.registry import registry

router = APIRouter(prefix="/api", tags=["strategies"])

DbSession = Annotated[Session, Depends(get_db)]


@router.get("/meta", response_model=list[StrategyMeta])
def strategy_meta() -> list[StrategyMeta]:
    return [StrategyMeta(**item) for item in registry.metadata()]


@router.get("/strategies", response_model=list[StrategyResponse])
def list_strategies(db: DbSession) -> list[StrategyResponse]:
    return strategy_service.list_strategies(db)


@router.post("/strategies", response_model=StrategyResponse, status_code=201)
def create_strategy(
    payload: StrategyCreate,
    db: DbSession,
) -> StrategyResponse:
    try:
        return strategy_service.create_strategy(db, payload)
    except strategy_service.StrategyValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/strategies/{strategy_id}", response_model=StrategyResponse)
def get_strategy(strategy_id: int, db: DbSession) -> StrategyResponse:
    try:
        return strategy_service.get_strategy(db, strategy_id)
    except strategy_service.StrategyNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.patch("/strategies/{strategy_id}", response_model=StrategyResponse)
def update_strategy(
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
def list_strategy_versions(strategy_id: int, db: DbSession) -> list[StrategyVersionResponse]:
    try:
        return strategy_service.list_versions(db, strategy_id)
    except strategy_service.StrategyNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.delete("/strategies/{strategy_id}", status_code=204)
def delete_strategy(strategy_id: int, db: DbSession) -> None:
    try:
        strategy_service.delete_strategy(db, strategy_id)
    except strategy_service.StrategyNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return None