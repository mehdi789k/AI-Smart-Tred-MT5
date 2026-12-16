from __future__ import annotations

import pytest
from app.api.routes import strategies as strategies_router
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
Base.metadata.create_all(engine)


def _override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[strategies_router.get_db] = _override_get_db


def _client() -> TestClient:
    app.dependency_overrides[get_db] = _override_get_db
    db = TestingSessionLocal()
    try:
        create_user(db, username="desk", password="correct horse")
    finally:
        db.close()
    test_client = TestClient(app)
    login = test_client.post(
        "/api/auth/login",
        json={"username": "desk", "password": "correct horse"},
    )
    assert login.status_code == 200
    test_client.headers["Authorization"] = f"Bearer {login.json()['token']}"
    return test_client


@pytest.fixture(autouse=True)
def _clean_db():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield


def _payload(**overrides: object) -> dict[str, object]:
    data = {
        "name": "SMA test",
        "type": "sma",
        "symbol": "EURUSD",
        "timeframe": "M1",
        "parameters": {"fast": 5, "slow": 10, "allow_short": True},
        "enabled": True,
    }
    data.update(overrides)
    return data


def test_create_list_get_and_full_patch_with_version_history() -> None:
    client = _client()

    created = client.post("/api/strategies", json=_payload())
    assert created.status_code == 201
    body = created.json()
    assert body["version"] == 1
    assert body["parameters"]["fast"] == 5

    listing = client.get("/api/strategies").json()
    assert len(listing) == 1
    assert listing[0]["id"] == body["id"]

    fetched = client.get(f"/api/strategies/{body['id']}").json()
    assert fetched["name"] == "SMA test"

    updated = client.patch(
        f"/api/strategies/{body['id']}",
        json=_payload(
            name="SMA test v2",
            parameters={"fast": 10, "slow": 20, "allow_short": True},
        ),
    )
    assert updated.status_code == 200
    updated_body = updated.json()
    assert updated_body["name"] == "SMA test v2"
    assert updated_body["parameters"]["fast"] == 10
    assert updated_body["symbol"] == "EURUSD"
    assert updated_body["enabled"] is True
    assert updated_body["version"] == 2

    versions = client.get(f"/api/strategies/{body['id']}/versions").json()
    assert [version["version"] for version in versions] == [1, 2]
    assert versions[0]["parameters"]["fast"] == 5
    assert versions[1]["parameters"]["fast"] == 10


def test_patch_requires_full_payload() -> None:
    client = _client()
    created = client.post("/api/strategies", json=_payload())
    strategy_id = created.json()["id"]

    response = client.patch(
        f"/api/strategies/{strategy_id}",
        json={"parameters": {"fast": 20, "slow": 30, "allow_short": True}},
    )

    assert response.status_code == 422


def test_unknown_strategy_type_is_rejected() -> None:
    client = _client()

    created = client.post("/api/strategies", json=_payload(type="not-a-strategy"))
    assert created.status_code == 422

    strategy_id = client.post("/api/strategies", json=_payload()).json()["id"]
    patched = client.patch(
        f"/api/strategies/{strategy_id}",
        json=_payload(type="not-a-strategy"),
    )
    assert patched.status_code == 422


def test_invalid_parameters_are_rejected() -> None:
    client = _client()

    response = client.post(
        "/api/strategies",
        json=_payload(parameters={"fast": 10, "slow": 10, "allow_short": True}),
    )

    assert response.status_code == 422


def test_delete_strategy() -> None:
    client = _client()
    created = client.post("/api/strategies", json=_payload())
    strategy_id = created.json()["id"]

    deleted = client.delete(f"/api/strategies/{strategy_id}")
    assert deleted.status_code == 204
    assert client.get(f"/api/strategies/{strategy_id}").status_code == 404


def test_meta_lists_registry() -> None:
    client = _client()

    meta = client.get("/api/meta").json()
    kinds = {item["type"] for item in meta}
    assert {"sma", "rsi", "macd", "donchian"} <= kinds
    assert all(item["label"] and isinstance(item["parameters"], dict) for item in meta)

def test_strategies_requires_auth() -> None:
    client = TestClient(app)
    assert client.get("/api/strategies").status_code == 401
    assert client.post("/api/strategies", json=_payload()).status_code == 401
