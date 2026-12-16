"""Auth routes: login/logout/me with bearer tokens (P9-T1)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.models import User
from app.schemas.auth import LoginRequest, TokenResponse, UserOut
from app.services import auth as auth_service

router = APIRouter(prefix="/api/auth", tags=["auth"])
DbSession = Annotated[Session, Depends(get_db)]
bearer = HTTPBearer(auto_error=False)


def _out(user: User) -> UserOut:
    return UserOut(id=user.id, username=user.username, role=user.role)


def current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    db: DbSession,
) -> User:
    if credentials is None:
        raise HTTPException(status_code=401, detail="missing_token")
    user = auth_service.get_user_for_token(db, credentials.credentials)
    if user is None:
        raise HTTPException(status_code=401, detail="invalid_token")
    return user


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: DbSession) -> TokenResponse:
    user = auth_service.authenticate(db, username=payload.username, password=payload.password)
    if user is None:
        raise HTTPException(status_code=401, detail="invalid_credentials")
    token, _ = auth_service.issue_token(db, user)
    return TokenResponse(token=token, user=_out(user))


@router.get("/me", response_model=UserOut)
def me(user: Annotated[User, Depends(current_user)]) -> UserOut:
    return _out(user)


@router.post("/logout")
def logout(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    db: DbSession,
) -> dict[str, bool]:
    if credentials is not None:
        auth_service.revoke_token(db, credentials.credentials)
    return {"accepted": True}