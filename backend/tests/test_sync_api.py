from __future__ import annotations

from datetime import UTC, datetime

import pytest
from app.api.routes.sync import get_db as sync_get_db
from app.api.routes.sync import get_mt5_client as sync_get_mt5_client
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


def _override_mt5_client():
    from app.adapters.fake_mt5 import FakeMT5

    return FakeMT5()


app.dependency_overrides[sync_get_db] = _override_get_db
app.dependency_overrides[sync_get_mt5_client] = _override_mt5_client


def _login(client: TestClient) -> TestClient:
    with TestingSessionLocal() as db:
        create_user(db, username="tester", password="correct horse")
    login = client.post(
        "/api/auth/login",
        json={"username": "tester", "password": "correct horse"},
    )
    assert login.status_code == 200
    client.headers["Authorization"] = f"Bearer {login.json()['token']}"
    return client


@pytest.fixture(autouse=True)
def _clean_db():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield


def _utc(hour: int, minute: int) -> datetime:
    return datetime(2026, 1, 1, hour, minute, tzinfo=UTC)


def test_sync_bars_and_data_status() -> None:
    with TestingSessionLocal() as db:
        db.add(Symbol(mt5_symbol="EURUSD", is_tradeable=True, is_whitelist=True))
        db.commit()

    client = _login(TestClient(app))
    response = client.post(
        "/api/sync/bars",
        json={
            "symbol": "EURUSD",
            "timeframe": "M1",
            "start": "2026-01-01T00:00:00Z",
            "end": "2026-01-01T00:03:00Z",
            "offset_seconds": 0,
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["bars"] == 3
    assert body["correlation_id"]

    status = client.get(
        "/api/data/status",
        params={"symbol": "EURUSD", "timeframe": "M1"},
    ).json()
    assert len(status) == 1
    assert status[0]["symbol"] == "EURUSD"
    assert status[0]["status"] == "ok"
    assert status[0]["bars_fetched"] == 3
    last = datetime.fromisoformat(status[0]["last_utc"].replace("Z", "+00:00"))
    assert last.replace(tzinfo=None) == _utc(0, 2).replace(tzinfo=None)


def test_sync_invalid_range_records_error_status() -> None:
    with TestingSessionLocal() as db:
        db.add(Symbol(mt5_symbol="EURUSD", is_tradeable=True, is_whitelist=True))
        db.commit()

    client = _login(TestClient(app))
    response = client.post(
        "/api/sync/bars",
        json={
            "symbol": "EURUSD",
            "timeframe": "H1",
            "start": "2026-01-01T00:05:00Z",
            "end": "2026-01-01T00:03:00Z",
            "offset_seconds": 0,
        },
    )
    assert response.status_code == 422

    status = client.get(
        "/api/data/status",
        params={"symbol": "EURUSD", "timeframe": "H1"},
    ).json()
    assert len(status) == 1
    assert status[0]["status"] == "error"
    assert "start_utc" in (status[0]["error"] or "")


def test_sync_unknown_symbol_is_rejected() -> None:
    client = _login(TestClient(app))
    response = client.post(
        "/api/sync/bars",
        json={
            "symbol": "EURUSDX",
            "timeframe": "M1",
            "start": "2026-01-01T00:00:00Z",
            "end": "2026-01-01T00:03:00Z",
            "offset_seconds": 0,
        },
    )
    assert response.status_code == 422
    assert client.get(
        "/api/data/status",
        params={"symbol": "EURUSDX"},
    ).json() == []


def test_sync_routes_require_auth() -> None:
    client = TestClient(app)
    assert client.get("/api/data/status").status_code == 401
    assert client.post(
        "/api/sync/bars",
        json={
            "symbol": "EURUSD",
            "timeframe": "M1",
            "start": "2026-01-01T00:00:00Z",
            "end": "2026-01-01T00:03:00Z",
            "offset_seconds": 0,
        },
    ).status_code == 401