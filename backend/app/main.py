from __future__ import annotations

from fastapi import FastAPI
from fastapi.responses import JSONResponse

from app.api.routes.auth import router as auth_router
from app.api.routes.backtests import router as backtests_router
from app.api.routes.backup import router as backup_router
from app.api.routes.dashboard import router as dashboard_router
from app.api.routes.live import router as live_router
from app.api.routes.ml import router as ml_router
from app.api.routes.optimizer import router as optimizer_router
from app.api.routes.risk import router as risk_router
from app.api.routes.scoring import router as scoring_router
from app.api.routes.strategies import router as strategies_router
from app.api.routes.symbols import router as symbols_router
from app.api.routes.sync import router as sync_router
from app.core.config import get_settings
from app.core.db import ping

settings = get_settings()

app = FastAPI(title=settings.app_name, version="0.1.0")
app.include_router(ml_router)
app.include_router(optimizer_router)
app.include_router(backtests_router)
app.include_router(backup_router)
app.include_router(auth_router)
app.include_router(live_router)
app.include_router(dashboard_router)
app.include_router(scoring_router)
app.include_router(risk_router)
app.include_router(strategies_router)
app.include_router(symbols_router)
app.include_router(sync_router)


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