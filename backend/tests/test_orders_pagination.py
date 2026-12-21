from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from app.core.db import get_db
from app.main import app
from app.models import Base, PaperOrder, Strategy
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


def _seed() -> None:
    db = TestingSessionLocal()
    try:
        Base.metadata.drop_all(engine)
        Base.metadata.create_all(engine)
        strategy = Strategy(
            name="orders",
            type="builtin",
            symbol="EURUSD",
            timeframe="M1",
            parameters={},
        )
        db.add(strategy)
        db.commit()
        db.refresh(strategy)
        now = datetime(2026, 12, 20, 10, 0, tzinfo=UTC)
        db.add_all(
            [
                PaperOrder(
                    strategy_id=strategy.id,
                    symbol="EURUSD",
                    side="buy",
                    order_type="market",
                    volume=0.1,
                    request_price=1.0,
                    status="filled",
                    reject_reason="",
                    broker_ref="b1",
                    created_at=now,
                ),
                PaperOrder(
                    strategy_id=strategy.id,
                    symbol="GBPUSD",
                    side="sell",
                    order_type="limit",
                    volume=0.2,
                    request_price=2.0,
                    status="rejected",
                    reject_code="INVALID_VOLUME",
                    reject_reason="bad volume",
                    broker_ref="b2",
                    created_at=now - timedelta(minutes=1),
                ),
                PaperOrder(
                    strategy_id=strategy.id,
                    symbol="EURUSD",
                    side="buy",
                    order_type="market",
                    volume=0.3,
                    request_price=1.0,
                    status="rejected",
                    reject_code="NO_MONEY",
                    reject_reason="no money",
                    broker_ref="b3",
                    created_at=now - timedelta(minutes=2),
                ),
            ]
        )
        db.commit()
        create_user(db, username="tester", password="correct horse")
    finally:
        db.close()


@pytest.fixture()
def client():
    previous = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = _override_get_db
    _seed()
    try:
        with TestClient(app) as test_client:
            login = test_client.post(
                "/api/auth/login",
                json={"username": "tester", "password": "correct horse"},
            )
            assert login.status_code == 200
            test_client.headers["Authorization"] = f"Bearer {login.json()['token']}"
            yield test_client
    finally:
        if previous is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous


def test_orders_pagination_and_count(client: TestClient) -> None:
    first = client.get("/api/orders", params={"limit": 2, "offset": 0})
    second = client.get("/api/orders", params={"limit": 2, "offset": 2})
    assert first.status_code == 200
    assert second.status_code == 200
    assert len(first.json()) == 2
    assert len(second.json()) == 1
    assert first.json()[0]["order_id"] != second.json()[0]["order_id"]
    assert client.get("/api/orders/count").json() == 3


def test_orders_filters_and_offset(client: TestClient) -> None:
    filtered = client.get(
        "/api/orders",
        params={"symbol": "EURUSD", "status": "rejected", "limit": 10},
    )
    assert filtered.status_code == 200
    assert len(filtered.json()) == 1
    assert filtered.json()[0]["order_id"] == 3
    assert client.get("/api/orders/count", params={"symbol": "EURUSD"}).json() == 2


def test_orders_require_auth(client: TestClient) -> None:
    client.headers.pop("Authorization")
    assert client.get("/api/orders").status_code == 401
    assert client.get("/api/orders/count").status_code == 401