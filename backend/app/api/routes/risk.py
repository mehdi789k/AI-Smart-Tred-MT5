from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.routes.auth import current_user
from app.core.db import get_db
from app.models import User
from app.schemas.risk import (
    ResetRequest,
    ResetResultOut,
    RiskEventOut,
    RiskStateOut,
)
from app.services.risk import reset as reset_service
from app.services.risk.reset import ResetLockedError, ResetValidationError

router = APIRouter(prefix="/api/risk", tags=["risk"])


def get_risk_db():
    yield from get_db()


DbSession = Annotated[Session, Depends(get_risk_db)]


def _to_state_out(state) -> RiskStateOut:
    return RiskStateOut(
        id=state.id,
        strategy_id=state.strategy_id,
        account_login=state.account_login,
        account_server=state.account_server,
        day_key=state.day_key,
        day_start_equity=state.day_start_equity,
        daily_peak_equity=state.daily_peak_equity,
        total_peak_equity=state.total_peak_equity,
        reset_count=state.reset_count,
        created_at=state.created_at,
        updated_at=state.updated_at,
    )


def _to_event_out(event) -> RiskEventOut | None:
    if event is None:
        return None
    return RiskEventOut(
        id=event.id,
        strategy_id=event.strategy_id,
        account_login=event.account_login,
        account_server=event.account_server,
        event_type=event.event_type,
        reason=event.reason,
        actor=event.actor,
        day_key=event.day_key,
        before=event.before_json,
        after=event.after_json,
        created_at=event.created_at,
    )


@router.get("/state", response_model=RiskStateOut)
def get_state(
    user: Annotated[User, Depends(current_user)],
    strategy_id: int,
    account_login: str,
    account_server: str,
    db: DbSession,
) -> RiskStateOut:
    state = reset_service.get_state(
        db,
        strategy_id=strategy_id,
        account_login=account_login,
        account_server=account_server,
    )
    if state is None:
        raise HTTPException(status_code=404, detail="no risk state for strategy/account")
    return _to_state_out(state)


@router.post("/reset", response_model=ResetResultOut)
def reset(
    user: Annotated[User, Depends(current_user)],
    req: ResetRequest,
    db: DbSession,
) -> ResetResultOut:
    try:
        if req.mode == "daily":
            outcome = reset_service.reset_daily(
                db,
                strategy_id=req.strategy_id,
                account_login=req.account_login,
                account_server=req.account_server,
                day_key=req.day_key,
                equity=req.equity,
                reason=req.reason,
                actor=req.actor,
                now=datetime.now(UTC),
            )
        else:
            outcome = reset_service.reset_total(
                db,
                strategy_id=req.strategy_id,
                account_login=req.account_login,
                account_server=req.account_server,
                day_key=req.day_key,
                equity=req.equity,
                reason=req.reason,
                actor=req.actor,
                now=datetime.now(UTC),
            )
    except ResetValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ResetLockedError as exc:
        raise HTTPException(status_code=423, detail=str(exc)) from exc
    return ResetResultOut(
        accepted=True,
        warning=outcome.warning,
        locked=False,
        state=_to_state_out(outcome.state),
        event=_to_event_out(outcome.event),
    )
