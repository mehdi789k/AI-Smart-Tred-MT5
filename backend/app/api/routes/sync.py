from __future__ import annotations

import logging
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.adapters.mt5_client import MT5Client
from app.api.deps import get_mt5_client
from app.api.routes.auth import current_user
from app.core.db import get_db
from app.models import User
from app.models.bar import DataSyncState
from app.models.symbol import Symbol
from app.schemas.sync import DataStatusResponse, SyncBarsRequest, SyncBarsResponse
from app.services.ingest import ingest_bars

logger = logging.getLogger("app.sync")

router = APIRouter(prefix="/api", tags=["sync"])

DbSession = Annotated[Session, Depends(get_db)]
Mt5Client = Annotated[MT5Client, Depends(get_mt5_client)]


@router.post("/sync/bars", response_model=SyncBarsResponse)
def sync_bars(
    user: Annotated[User, Depends(current_user)],
    payload: SyncBarsRequest,
    db: DbSession,
    api: Mt5Client,
) -> SyncBarsResponse:
    correlation_id = uuid.uuid4().hex
    logger.info(
        "sync_start",
        extra={
            "correlation_id": correlation_id,
            "symbol": payload.symbol,
            "timeframe": payload.timeframe,
            "start": payload.start.isoformat(),
            "end": payload.end.isoformat(),
            "offset_seconds": payload.offset_seconds,
        },
    )

    result = ingest_bars(
        db,
        api,
        payload.symbol,
        payload.timeframe,
        payload.start,
        payload.end,
        payload.offset_seconds,
    )
    logger.info(
        "sync_finish",
        extra={
            "correlation_id": correlation_id,
            "symbol": payload.symbol,
            "timeframe": payload.timeframe,
            "status": result.status,
            "bars": result.bars,
            "error": result.error,
        },
    )

    if result.status != "ok":
        raise HTTPException(status_code=422, detail=result.error or "sync failed")

    return SyncBarsResponse(
        status=result.status,
        bars=result.bars,
        last_utc=result.last_utc,
        error=result.error,
        correlation_id=correlation_id,
    )


@router.get("/data/status", response_model=list[DataStatusResponse])
def data_status(
    user: Annotated[User, Depends(current_user)],
    db: DbSession,
    symbol: str | None = None,
    timeframe: str | None = None,
) -> list[DataStatusResponse]:
    stmt = select(DataSyncState, Symbol).join(Symbol, Symbol.id == DataSyncState.symbol_id)
    if symbol is not None:
        stmt = stmt.where(func.lower(Symbol.mt5_symbol) == symbol.lower())
    if timeframe is not None:
        stmt = stmt.where(DataSyncState.timeframe == timeframe)

    rows = db.execute(stmt).all()
    return [
        DataStatusResponse(
            symbol=symbol_row.mt5_symbol,
            timeframe=state.timeframe,
            last_utc=state.last_utc,
            last_success_at=state.last_success_at,
            bars_fetched=state.bars_fetched,
            status=state.status,
            error=state.error,
        )
        for state, symbol_row in rows
    ]