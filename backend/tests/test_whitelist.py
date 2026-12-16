from __future__ import annotations

import pytest
from app.adapters.fake_mt5 import FakeMT5
from app.api.routes import symbols as symbols_router
from app.core.db import get_db
from app.main import app
from app.models import Base
from app.services.auth import create_user
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool


@pytest.fixture()
def client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    def override_client():
        return FakeMT5()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[symbols_router.get_db] = override_get_db
    app.dependency_overrides[symbols_router.get_mt5_client] = override_client
    db = TestingSession()
    try:
        create_user(db, username="desk", password="correct horse")
    finally:
        db.close()
    try:
        with TestClient(app) as test_client:
            login = test_client.post(
                "/api/auth/login",
                json={"username": "desk", "password": "correct horse"},
            )
            assert login.status_code == 200
            test_client.headers["Authorization"] = f"Bearer {login.json()['token']}"
            yield test_client
    finally:
        app.dependency_overrides.clear()


def test_whitelist_add_duplicate_case_insensitive_and_remove(client: TestClient) -> None:
    response = client.post("/api/symbols", json={"symbol": "EURUSD"})
    assert response.status_code == 201
    body = response.json()
    assert body["symbol"] == "EURUSD"
    assert body["is_tradeable"] is True
    assert body["is_whitelist"] is True

    duplicate = client.post("/api/symbols", json={"symbol": "eurusd"})
    assert duplicate.status_code == 201
    assert duplicate.json()["id"] == body["id"]

    listed = client.get("/api/symbols")
    assert listed.status_code == 200
    assert [item["symbol"] for item in listed.json()] == ["EURUSD"]

    removed = client.delete("/api/symbols/EURUSD")
    assert removed.status_code == 204
    assert client.get("/api/symbols").json() == []


def test_whitelist_add_persists_broker_contract_size(client: TestClient) -> None:
    response = client.post("/api/symbols", json={"symbol": "EURUSD"})
    assert response.status_code == 201

    settings = client.get("/api/symbols/EURUSD/settings")
    assert settings.status_code == 200
    body = settings.json()
    assert body["contract_size"] == 100000.0
    assert body["volume_min"] == 0.01
    assert body["volume_max"] == 100.0
    assert body["volume_step"] == 0.01


def test_whitelist_rejects_unknown_symbol(client: TestClient) -> None:
    response = client.post("/api/symbols", json={"symbol": "EURUSDX"})
    assert response.status_code == 422
    assert client.get("/api/symbols").json() == []


def test_whitelist_delete_missing_returns_404(client: TestClient) -> None:
    response = client.delete("/api/symbols/EURUSD")
    assert response.status_code == 404