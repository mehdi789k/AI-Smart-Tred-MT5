"""Daily/total reset separation with account scoping and audit events.

The daily baseline and the all-time peak are independent: a new day (or a
manual daily reset) moves the daily start/peak but leaves the total peak and
therefore the total drawdown untouched. Manual resets require reason and
actor, and rapid resets raise a lock after a small window.

Risk state is scoped by strategy, MT5 account login/server and trading day so
paper and live accounts never share a baseline/peak.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import RiskEvent, RiskState

RAPID_WINDOW_SECONDS = 60
MAX_RESETS_PER_WINDOW = 3

MANUAL_EVENT_TYPES = ("reset_daily", "reset_total")


class ResetValidationError(ValueError):
    pass


class ResetLockedError(RuntimeError):
    pass


@dataclass(frozen=True)
class ResetOutcome:
    state: RiskState
    event: RiskEvent | None
    warning: bool
    locked: bool


def _naive_utc(now: datetime) -> datetime:
    if now.tzinfo is not None:
        return now.astimezone(UTC).replace(tzinfo=None)
    return now


def _snapshot(state: RiskState) -> dict:
    return {
        "account_login": state.account_login,
        "account_server": state.account_server,
        "day_start_equity": state.day_start_equity,
        "daily_peak_equity": state.daily_peak_equity,
        "total_peak_equity": state.total_peak_equity,
        "reset_count": state.reset_count,
    }


def _last_state(
    session: Session,
    strategy_id: int,
    account_login: str,
    account_server: str,
) -> RiskState | None:
    return session.scalar(
        select(RiskState)
        .where(RiskState.strategy_id == strategy_id)
        .where(RiskState.account_login == account_login)
        .where(RiskState.account_server == account_server)
        .order_by(RiskState.day_key.desc())
        .limit(1)
    )


def _state_for_day(
    session: Session,
    *,
    strategy_id: int,
    account_login: str,
    account_server: str,
    day_key: str,
    equity: float,
) -> RiskState:
    state = session.scalar(
        select(RiskState).where(
            RiskState.strategy_id == strategy_id,
            RiskState.account_login == account_login,
            RiskState.account_server == account_server,
            RiskState.day_key == day_key,
        )
    )
    if state is not None:
        return state
    state = RiskState(
        strategy_id=strategy_id,
        account_login=account_login,
        account_server=account_server,
        day_key=day_key,
        day_start_equity=equity,
        daily_peak_equity=equity,
        total_peak_equity=equity,
        reset_count=0,
    )
    session.add(state)
    session.flush()
    return state


def _record_event(
    session: Session,
    *,
    strategy_id: int,
    account_login: str,
    account_server: str,
    event_type: str,
    reason: str,
    actor: str,
    day_key: str,
    before: dict,
    after: dict,
    now: datetime,
) -> RiskEvent:
    event = RiskEvent(
        strategy_id=strategy_id,
        account_login=account_login,
        account_server=account_server,
        event_type=event_type,
        reason=reason,
        actor=actor,
        day_key=day_key,
        before_json=before,
        after_json=after,
        created_at=now,
    )
    session.add(event)
    session.flush()
    return event


def _recent_manual_resets(
    session: Session,
    *,
    strategy_id: int,
    account_login: str,
    account_server: str,
    now: datetime,
) -> list[RiskEvent]:
    cutoff = now - timedelta(seconds=RAPID_WINDOW_SECONDS)
    return list(
        session.scalars(
            select(RiskEvent)
            .where(RiskEvent.strategy_id == strategy_id)
            .where(RiskEvent.account_login == account_login)
            .where(RiskEvent.account_server == account_server)
            .where(RiskEvent.event_type.in_(MANUAL_EVENT_TYPES))
            .where(RiskEvent.created_at >= cutoff)
            .order_by(RiskEvent.created_at.desc())
        )
    )


def _manual_reset(
    session: Session,
    *,
    strategy_id: int,
    account_login: str,
    account_server: str,
    day_key: str,
    equity: float,
    reason: str,
    actor: str,
    now: datetime,
    mode: str,
) -> ResetOutcome:
    if not reason.strip():
        raise ResetValidationError("reason is required")
    if not actor.strip():
        raise ResetValidationError("actor is required")
    if equity <= 0:
        raise ResetValidationError("equity must be positive")

    now_naive = _naive_utc(now)
    state = _state_for_day(
        session,
        strategy_id=strategy_id,
        account_login=account_login,
        account_server=account_server,
        day_key=day_key,
        equity=equity,
    )
    recent = _recent_manual_resets(
        session,
        strategy_id=strategy_id,
        account_login=account_login,
        account_server=account_server,
        now=now_naive,
    )
    if len(recent) >= MAX_RESETS_PER_WINDOW:
        raise ResetLockedError("risk reset locked for the rapid-reset window")

    before = _snapshot(state)
    if mode == "daily":
        state.day_start_equity = equity
        state.daily_peak_equity = equity
        event_type = "reset_daily"
    else:
        state.total_peak_equity = equity
        event_type = "reset_total"
    state.reset_count += 1
    after = _snapshot(state)
    event = _record_event(
        session,
        strategy_id=strategy_id,
        account_login=account_login,
        account_server=account_server,
        event_type=event_type,
        reason=reason,
        actor=actor,
        day_key=day_key,
        before=before,
        after=after,
        now=now_naive,
    )
    session.commit()
    return ResetOutcome(
        state=state,
        event=event,
        warning=len(recent) >= 1,
        locked=False,
    )


def reset_daily(
    session: Session,
    *,
    strategy_id: int,
    account_login: str,
    account_server: str,
    day_key: str,
    equity: float,
    reason: str,
    actor: str,
    now: datetime,
) -> ResetOutcome:
    return _manual_reset(
        session,
        strategy_id=strategy_id,
        account_login=account_login,
        account_server=account_server,
        day_key=day_key,
        equity=equity,
        reason=reason,
        actor=actor,
        now=now,
        mode="daily",
    )


def reset_total(
    session: Session,
    *,
    strategy_id: int,
    account_login: str,
    account_server: str,
    day_key: str,
    equity: float,
    reason: str,
    actor: str,
    now: datetime,
) -> ResetOutcome:
    return _manual_reset(
        session,
        strategy_id=strategy_id,
        account_login=account_login,
        account_server=account_server,
        day_key=day_key,
        equity=equity,
        reason=reason,
        actor=actor,
        now=now,
        mode="total",
    )


def auto_reset_daily(
    session: Session,
    *,
    strategy_id: int,
    account_login: str,
    account_server: str,
    day_key: str,
    equity: float,
    now: datetime,
) -> tuple[RiskState, bool]:
    """Move to a new trading day; leaves the total peak and drawdown intact."""
    if equity <= 0:
        raise ResetValidationError("equity must be positive")
    now_naive = _naive_utc(now)
    last = _last_state(
        session,
        strategy_id=strategy_id,
        account_login=account_login,
        account_server=account_server,
    )
    if last is None:
        state = RiskState(
            strategy_id=strategy_id,
            account_login=account_login,
            account_server=account_server,
            day_key=day_key,
            day_start_equity=equity,
            daily_peak_equity=equity,
            total_peak_equity=equity,
            reset_count=0,
        )
        session.add(state)
        session.commit()
        return state, False
    if last.day_key == day_key:
        return last, False

    before = _snapshot(last)
    state = RiskState(
        strategy_id=strategy_id,
        account_login=account_login,
        account_server=account_server,
        day_key=day_key,
        day_start_equity=equity,
        daily_peak_equity=equity,
        total_peak_equity=max(last.total_peak_equity, equity),
        reset_count=0,
    )
    session.add(state)
    session.flush()
    after = _snapshot(state)
    _record_event(
        session,
        strategy_id=strategy_id,
        account_login=account_login,
        account_server=account_server,
        event_type="auto_reset_daily",
        reason="new trading day",
        actor="system",
        day_key=day_key,
        before=before,
        after=after,
        now=now_naive,
    )
    session.commit()
    return state, True


def get_state(
    session: Session,
    *,
    strategy_id: int,
    account_login: str,
    account_server: str,
) -> RiskState | None:
    return _last_state(
        session,
        strategy_id=strategy_id,
        account_login=account_login,
        account_server=account_server,
    )
