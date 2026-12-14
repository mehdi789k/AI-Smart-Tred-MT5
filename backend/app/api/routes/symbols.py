from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.adapters.mt5_client import MT5Client
from app.api.deps import get_mt5_client
from app.core.db import get_db
from app.schemas.symbol import SymbolCreate, SymbolResponse
from app.services import whitelist

router = APIRouter(prefix="/api/symbols", tags=["symbols"])

DbSession = Annotated[Session, Depends(get_db)]
Mt5Client = Annotated[MT5Client, Depends(get_mt5_client)]


@router.get("", response_model=list[SymbolResponse])
def list_symbols(
    db: DbSession,
    whitelist_only: bool = False,
) -> list[SymbolResponse]:
    return whitelist.list_symbols(db, whitelist_only=whitelist_only)


@router.post("", response_model=SymbolResponse, status_code=201)
def add_symbol(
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
def delete_symbol(symbol: str, db: DbSession) -> None:
    try:
        whitelist.remove_symbol(db, symbol)
    except whitelist.SymbolNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return None