from __future__ import annotations

import pytest
from app.api.routes import symbols as symbols_router
from app.core.db import get_db
from app.main import app
from app.models import Base, Symbol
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


def _full_settings(**overrides: object) -> dict:
    values: dict[str, object] = {
        "is_enabled": True,
        "fixed_volume": 0.5,
        "risk_percent": None,
        "order_type": "market",
        "timeout_seconds": None,
        "break_even_trigger": None,
        "break_even_amount": None,
        "session_start": "09:00",
        "session_end": "17:00",
        "session_overnight": False,
        "weekdays": [1, 2, 3],
        "max_hold_seconds": None,
        "allow_short": True,
        "contract_size": 100.0,
        "volume_min": 0.01,
        "volume_max": 50.0,
        "volume_step": 0.01,
    }
    values.update(overrides)
    return values


def _seed() -> None:
    db = TestingSessionLocal()
    try:
        Base.metadata.drop_all(engine)
        Base.metadata.create_all(engine)
        db.add(Symbol(mt5_symbol="EURUSD", display_name="EURUSD", is_whitelist=True))
        db.commit()
        create_user(db, username="desk", password="correct horse")
    finally:
        db.close()


@pytest.fixture()
def client():
    previous_auth = app.dependency_overrides.get(get_db)
    previous_symbols = app.dependency_overrides.get(symbols_router.get_db)
    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[symbols_router.get_db] = _override_get_db
    _seed()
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
        if previous_auth is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous_auth
        if previous_symbols is None:
            app.dependency_overrides.pop(symbols_router.get_db, None)
        else:
            app.dependency_overrides[symbols_router.get_db] = previous_symbols


def test_settings_inventory_and_audit(client: TestClient) -> None:
    response = client.put(
        "/api/symbols/EURUSD/settings",
        json=_full_settings(risk_percent=0.5),
    )
    assert response.status_code == 200, response.text
    patched = client.patch("/api/symbols/EURUSD/settings", json={"risk_percent": 0.75})
    assert patched.status_code == 200, patched.text

    inventory = client.get("/api/settings/inventory")
    assert inventory.status_code == 200
    groups = {row["id"]: row for row in inventory.json()}
    assert {"symbols", "risk", "live", "backups", "logs"} <= set(groups)
    assert groups["symbols"]["audit"] is True
    assert groups["logs"]["editable"] is False

    audit = client.get("/api/settings/audit", params={"limit": 10})
    assert audit.status_code == 200
    body = audit.json()
    assert body["total"] == 2
    assert all(row["action"] == "settings_updated" for row in body["items"])
    assert {row["symbol"] for row in body["items"]} == {"EURUSD"}
    assert all(row["actor_username"] == "desk" for row in body["items"])
    assert body["items"][0]["changes"]["values"]["risk_percent"] == 0.75


def test_settings_audit_filter_and_pagination(client: TestClient) -> None:
    assert client.put(
        "/api/symbols/EURUSD/settings",
        json=_full_settings(fixed_volume=0.1),
    ).status_code == 200
    for index in range(1, 4):
        response = client.patch(
            "/api/symbols/EURUSD/settings",
            json={"fixed_volume": 0.1 * index},
        )
        assert response.status_code == 200, response.text

    first = client.get("/api/settings/audit", params={"limit": 2, "offset": 0})
    second = client.get("/api/settings/audit", params={"limit": 2, "offset": 2})
    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json()["total"] == 4
    assert len(first.json()["items"]) == 2
    assert len(second.json()["items"]) == 2
    assert first.json()["items"][0]["id"] != second.json()["items"][0]["id"]

    filtered = client.get(
        "/api/settings/audit",
        params={"action": "settings_updated", "symbol": "EURUSD"},
    )
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 4


def test_symbol_removal_is_audited(client: TestClient) -> None:
    response = client.delete("/api/symbols/EURUSD")
    assert response.status_code == 204
    audit = client.get("/api/settings/audit", params={"action": "symbol_removed"})
    assert audit.status_code == 200
    body = audit.json()
    assert body["total"] == 1
    assert body["items"][0]["symbol"] == "EURUSD"
    assert body["items"][0]["actor_username"] == "desk"


def test_settings_audit_requires_auth(client: TestClient) -> None:
    client.headers.pop("Authorization")
    assert client.get("/api/settings/audit").status_code == 401
    assert client.get("/api/settings/inventory").status_code == 401