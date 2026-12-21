from __future__ import annotations

import logging
import uuid
from collections.abc import Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse

from app.api.routes.auth import router as auth_router
from app.api.routes.backtests import router as backtests_router
from app.api.routes.backup import router as backup_router
from app.api.routes.dashboard import router as dashboard_router
from app.api.routes.live import router as live_router
from app.api.routes.logs import router as logs_router
from app.api.routes.ml import router as ml_router
from app.api.routes.ops import router as ops_router
from app.api.routes.optimizer import router as optimizer_router
from app.api.routes.risk import router as risk_router
from app.api.routes.scoring import router as scoring_router
from app.api.routes.settings import router as settings_router
from app.api.routes.strategies import router as strategies_router
from app.api.routes.symbols import router as symbols_router
from app.api.routes.sync import router as sync_router
from app.core.config import get_settings
from app.core.db import get_db, ping
from app.core.logging import configure_logging
from app.models import ApiError

logger = logging.getLogger("app.main")
settings = get_settings()


def _request_session():
    """Use the request DB override in tests, or the real session factory."""

    dependency = app.dependency_overrides.get(get_db, get_db)
    generator = dependency()
    try:
        db = next(generator)
    except StopIteration:
        generator.close()
        return None, None
    return db, generator


def _record_api_error(
    request: Request,
    status: int,
    correlation_id: str,
    db=None,
    generator=None,
) -> None:
    owned = db is None
    if db is None:
        db, generator = _request_session()
        if db is None:
            logger.exception("could not open API error session")
            return
    try:
        db.add(
            ApiError(
                method=request.method,
                path=request.url.path,
                status=status,
                correlation_id=correlation_id,
            )
        )
        db.commit()
    except Exception:
        logger.exception("could not record API error")
        if owned:
            db.rollback()
    finally:
        if owned:
            db.close()
            if generator is not None:
                generator.close()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    configure_logging(
        settings.log_level,
        settings.log_dir,
        json_logs=settings.log_json,
        max_bytes=settings.log_max_bytes,
        backup_count=settings.log_backup_count,
        log_name="api",
    )
    yield


app = FastAPI(title=settings.app_name, version="0.1.0", lifespan=lifespan)
app.include_router(ml_router)
app.include_router(optimizer_router)
app.include_router(backtests_router)
app.include_router(backup_router)
app.include_router(auth_router)
app.include_router(live_router)
app.include_router(logs_router)
app.include_router(dashboard_router)
app.include_router(scoring_router)
app.include_router(risk_router)
app.include_router(settings_router)
app.include_router(strategies_router)
app.include_router(symbols_router)
app.include_router(sync_router)
app.include_router(ops_router)


@app.middleware("http")
async def record_api_errors(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    correlation_id = request.headers.get("x-correlation-id") or uuid.uuid4().hex
    request.state.correlation_id = correlation_id
    try:
        response = await call_next(request)
    except Exception:
        _record_api_error(request, 500, correlation_id)
        raise
    if response.status_code >= 500:
        _record_api_error(request, response.status_code, correlation_id)
    response.headers["x-correlation-id"] = correlation_id
    return response


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/ready")
def ready():
    try:
        ping()
    except Exception:
        return JSONResponse(
            status_code=503,
            content={"status": "not_ready", "detail": "database unavailable"},
        )
    return {"status": "ready"}