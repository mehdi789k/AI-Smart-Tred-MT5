from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.adapters.mt5_client import MT5Client
from app.api.deps import get_mt5_client
from app.api.routes.auth import current_user
from app.core.db import get_db
from app.models import User
from app.schemas.symbol import SymbolCreate, SymbolResponse
from app.schemas.symbol_settings import (
    SymbolSettingsIn,
    SymbolSettingsOut,
    SymbolSettingsPatch,
)
from app.services import symbol_settings, whitelist

router = APIRouter(prefix="/api/symbols", tags=["symbols"])

DbSession = Annotated[Session, Depends(get_db)]
Mt5Client = Annotated[MT5Client, Depends(get_mt5_client)]


@router.get("", response_model=list[SymbolResponse])
def list_symbols(
    user: Annotated[User, Depends(current_user)],
    db: DbSession,
    whitelist_only: bool = False,
) -> list[SymbolResponse]:
    return whitelist.list_symbols(db, whitelist_only=whitelist_only)


@router.post("", response_model=SymbolResponse, status_code=201)
def add_symbol(
    user: Annotated[User, Depends(current_user)],
    payload: SymbolCreate,
    db: DbSession,
    api: Mt5Client,
) -> SymbolResponse:
    try:
        return whitelist.add_symbol(db, api, payload.symbol)
    except whitelist.SymbolNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except whitelist.WhitelistValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.delete("/{symbol}", status_code=204)
def delete_symbol(
    user: Annotated[User, Depends(current_user)],
    symbol: str,
    db: DbSession,
) -> None:
    try:
        whitelist.remove_symbol(db, symbol)
    except whitelist.SymbolNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return None


@router.get("/{symbol}/settings", response_model=SymbolSettingsOut)
def get_symbol_settings(
    user: Annotated[User, Depends(current_user)],
    symbol: str,
    db: DbSession,
) -> SymbolSettingsOut:
    try:
        values = symbol_settings.get_settings(db, symbol)
    except symbol_settings.SymbolNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    if values is None:
        raise HTTPException(status_code=404, detail="symbol not found")
    return SymbolSettingsOut(**values)


@router.patch("/{symbol}/settings", response_model=SymbolSettingsOut)
def update_symbol_settings(
    user: Annotated[User, Depends(current_user)],
    symbol: str,
    payload: SymbolSettingsPatch,
    db: DbSession,
) -> SymbolSettingsOut:
    changes = payload.model_dump(exclude_unset=True)
    try:
        values = symbol_settings.patch_settings(db, symbol, changes)
    except symbol_settings.SymbolNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except symbol_settings.SymbolSettingsError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return SymbolSettingsOut(**values)


@router.put("/{symbol}/settings", response_model=SymbolSettingsOut)
def replace_symbol_settings(
    user: Annotated[User, Depends(current_user)],
    symbol: str,
    payload: SymbolSettingsIn,
    db: DbSession,
) -> SymbolSettingsOut:
    try:
        values = symbol_settings.replace_settings(db, symbol, payload.model_dump())
    except symbol_settings.SymbolNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except symbol_settings.SymbolSettingsError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return SymbolSettingsOut(**values)