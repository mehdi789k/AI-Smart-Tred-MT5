from __future__ import annotations

from pydantic import BaseModel, Field


class UserOut(BaseModel):
    id: int
    username: str
    role: str


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=128)
    # Do not re-apply the password policy here: legacy accounts may have a
    # shorter password, and the hash check is the real gate. A wrong short
    # password must return 401, not a 422 validation error.
    password: str = Field(min_length=1, max_length=1024)


class TokenResponse(BaseModel):
    token: str
    user: UserOut