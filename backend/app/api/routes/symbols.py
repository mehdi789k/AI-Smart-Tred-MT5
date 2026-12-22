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
from app.services.settings_audit import record_settings_audit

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
        result = whitelist.add_symbol(db, api, payload.symbol)
    except whitelist.SymbolNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except whitelist.WhitelistValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    record_settings_audit(
        db,
        action="symbol_added",
        symbol=result.mt5_symbol,
        actor=user,
        changes={
            "symbol": result.mt5_symbol,
            "display_name": result.display_name,
            "is_whitelist": True,
        },
    )
    return result


@router.delete("/{symbol}", status_code=204, response_model=None)
def delete_symbol(
    user: Annotated[User, Depends(current_user)],
    symbol: str,
    db: DbSession,
) -> None:
    try:
        whitelist.remove_symbol(db, symbol)
    except whitelist.SymbolNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    record_settings_audit(
        db,
        action="symbol_removed",
        symbol=symbol,
        actor=user,
        changes={"symbol": symbol, "is_whitelist": False},
    )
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
    record_settings_audit(
        db,
        action="settings_updated",
        symbol=symbol,
        actor=user,
        changes={"fields": sorted(changes), "values": changes},
    )
    return SymbolSettingsOut(**values)


@router.put("/{symbol}/settings", response_model=SymbolSettingsOut)
def replace_symbol_settings(
    user: Annotated[User, Depends(current_user)],
    symbol: str,
    payload: SymbolSettingsIn,
    db: DbSession,
) -> SymbolSettingsOut:
    values = payload.model_dump()
    try:
        result = symbol_settings.replace_settings(db, symbol, values)
    except symbol_settings.SymbolNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except symbol_settings.SymbolSettingsError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    record_settings_audit(
        db,
        action="settings_updated",
        symbol=symbol,
        actor=user,
        changes={"fields": sorted(values), "values": values},
    )
    return SymbolSettingsOut(**result)