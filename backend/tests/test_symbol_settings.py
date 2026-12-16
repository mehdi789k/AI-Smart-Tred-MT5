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


@pytest.fixture()
def client():
    previous_auth = app.dependency_overrides.get(get_db)
    previous_symbols = app.dependency_overrides.get(symbols_router.get_db)
    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[symbols_router.get_db] = _override_get_db
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    db = TestingSessionLocal()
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
        if previous_auth is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous_auth
        if previous_symbols is None:
            app.dependency_overrides.pop(symbols_router.get_db, None)
        else:
            app.dependency_overrides[symbols_router.get_db] = previous_symbols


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


def _seed(client: TestClient, symbol: str, **overrides: object) -> None:
    db = TestingSessionLocal()
    try:
        db.add(Symbol(mt5_symbol=symbol, display_name=symbol, is_whitelist=True))
        db.commit()
    finally:
        db.close()
    response = client.put(f"/api/symbols/{symbol}/settings", json=_full_settings(**overrides))
    assert response.status_code == 200, response.text


def test_patch_risk_percent_preserves_active_fields(client: TestClient) -> None:
    _seed(client, "EURUSD")

    patched = client.patch("/api/symbols/EURUSD/settings", json={"risk_percent": 0.5})
    assert patched.status_code == 200, patched.text
    body = patched.json()
    assert body["risk_percent"] == 0.5
    assert body["is_enabled"] is True
    assert body["fixed_volume"] == 0.5
    assert body["contract_size"] == 100.0
    assert body["weekdays"] == [1, 2, 3]
    assert body["session_start"] == "09:00"
    assert body["session_end"] == "17:00"
    assert body["volume_max"] == 50.0


def test_overnight_session_is_valid(client: TestClient) -> None:
    _seed(client, "EURUSD")
    patched = client.patch(
        "/api/symbols/EURUSD/settings",
        json={
            "session_start": "22:00",
            "session_end": "02:00",
            "session_overnight": True,
        },
    )
    assert patched.status_code == 200, patched.text
    body = patched.json()
    assert body["session_start"] == "22:00"
    assert body["session_end"] == "02:00"
    assert body["session_overnight"] is True


def test_end_before_start_without_overnight_is_rejected(client: TestClient) -> None:
    _seed(client, "EURUSD")
    rejected = client.patch(
        "/api/symbols/EURUSD/settings",
        json={"session_start": "23:00", "session_end": "01:00"},
    )
    assert rejected.status_code == 422


def test_both_order_type_requires_timeout(client: TestClient) -> None:
    _seed(client, "EURUSD2", order_type="market", timeout_seconds=None)
    rejected = client.patch(
        "/api/symbols/EURUSD2/settings",
        json={"order_type": "both"},
    )
    assert rejected.status_code == 422

    ok = client.patch(
        "/api/symbols/EURUSD2/settings",
        json={"order_type": "both", "timeout_seconds": 30},
    )
    assert ok.status_code == 200, ok.text
    assert ok.json()["order_type"] == "both"
    assert ok.json()["timeout_seconds"] == 30


def test_partial_invalid_merge_is_rejected(client: TestClient) -> None:
    _seed(client, "EURUSD")
    rejected = client.patch(
        "/api/symbols/EURUSD/settings",
        json={"session_start": "23:00"},
    )
    assert rejected.status_code == 422


def test_replace_rejects_bad_volume_limits(client: TestClient) -> None:
    _seed(client, "EURUSD3")
    bad = _full_settings(volume_min=1.0, volume_max=0.5)
    rejected = client.put("/api/symbols/EURUSD3/settings", json=bad)
    assert rejected.status_code == 422

def test_symbols_requires_auth(client: TestClient) -> None:
    client.headers.pop("Authorization")
    assert client.get("/api/symbols").status_code == 401
    assert client.get("/api/symbols/EURUSD/settings").status_code == 401
