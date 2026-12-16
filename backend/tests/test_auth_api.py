from __future__ import annotations

import pytest
from app.core.db import get_db
from app.main import app
from app.models import Base
from app.services.auth import create_user
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def _override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture()
def client():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    db = TestingSessionLocal()
    try:
        create_user(db, username="desk", password="correct horse")
    finally:
        db.close()

    previous = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = _override_get_db
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        if previous is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous


def test_login_me_and_logout(client: TestClient) -> None:
    login = client.post("/api/auth/login", json={"username": "desk", "password": "correct horse"})
    assert login.status_code == 200
    body = login.json()
    token = body["token"]
    assert body["user"]["username"] == "desk"

    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["username"] == "desk"

    logout = client.post("/api/auth/logout", headers={"Authorization": f"Bearer {token}"})
    assert logout.status_code == 200
    assert (
        client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code
        == 401
    )


def test_login_rejects_bad_credentials_and_tokens(client: TestClient) -> None:
    assert client.post(
        "/api/auth/login", json={"username": "desk", "password": "wrong password"}
    ).status_code == 401
    assert (
        client.post(
            "/api/auth/login",
            json={"username": "nobody", "password": "correct horse"},
        ).status_code
        == 401
    )
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer nope"}).status_code == 401
    # A short password is not a validation error at login; it is just wrong.
    assert (
        client.post(
            "/api/auth/login", json={"username": "desk", "password": "short"}
        ).status_code
        == 401
    )


def test_password_policy_and_duplicate_user() -> None:
    from app.services.auth import create_user as create

    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    db = TestingSessionLocal()
    try:
        with pytest.raises(ValueError):
            create(db, username="short", password="short")
        create(db, username="desk2", password="correct horse")
        with pytest.raises(ValueError):
            create(db, username="desk2", password="correct horse")
    finally:
        db.close()