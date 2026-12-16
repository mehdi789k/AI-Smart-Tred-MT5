from __future__ import annotations

from datetime import UTC, datetime

import pytest
from app.core.db import get_db
from app.main import app
from app.models import (
    Base,
    KillSwitchState,
    LiveApproval,
    LiveOrderAttempt,
)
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
        now = datetime(2026, 12, 16, 10, 0, tzinfo=UTC)
        db.add(
            LiveApproval(
                account="ACC-1",
                server="SRV-1",
                connection_id="conn-1",
                policy_hash="a" * 64,
                active=True,
                created_at=now,
            )
        )
        db.add(
            LiveApproval(
                account="ACC-2",
                server="SRV-2",
                connection_id="conn-2",
                policy_hash="b" * 64,
                active=False,
                created_at=now,
                revoked_at=now,
            )
        )
        db.add(
            LiveOrderAttempt(
                account="ACC-1",
                server="SRV-1",
                connection_id="conn-1",
                policy_hash="a" * 64,
                symbol="EURUSD",
                strategy_id=1,
                volume=0.1,
                decision="denied",
                code="kill_switch_active",
                message="kill switch is active",
                created_at=now,
            )
        )
        db.add(KillSwitchState(id=1, active=False, reason="", actor="", updated_at=now))
        db.commit()
    finally:
        db.close()

    previous = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = _override_get_db
    try:
        with TestClient(app) as test_client:
            db = TestingSessionLocal()
            try:
                create_user(db, username="desk", password="correct horse")
            finally:
                db.close()
            login = test_client.post(
                "/api/auth/login",
                json={"username": "desk", "password": "correct horse"},
            )
            assert login.status_code == 200
            test_client.headers["Authorization"] = f"Bearer {login.json()['token']}"
            yield test_client
    finally:
        if previous is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous


def test_live_admin_requires_auth(client: TestClient) -> None:
    client.headers.pop("Authorization")
    assert client.get("/api/live/approvals").status_code == 401
    assert client.get("/api/live/kill-switch").status_code == 401
    assert client.get("/api/live/attempts").status_code == 401
    assert client.post(
        "/api/live/kill-switch",
        json={"active": True, "reason": "x", "actor": "y"},
    ).status_code == 401


def test_list_revoke_approvals(client: TestClient) -> None:
    listed = client.get("/api/live/approvals")
    assert listed.status_code == 200
    rows = listed.json()
    assert len(rows) == 2
    active = next(row for row in rows if row["active"])

    revoked = client.post(
        f"/api/live/approvals/{active['id']}/revoke",
        json={"reason": "manual rotation", "actor": "desk"},
    )
    assert revoked.status_code == 200
    assert revoked.json()["active"] is False
    assert revoked.json()["revoked_at"] is not None

    after = client.get("/api/live/approvals").json()
    assert all(row["active"] is False for row in after)
    assert client.post(
        "/api/live/approvals/99999/revoke",
        json={"reason": "x", "actor": "desk"},
    ).status_code == 404


def test_kill_switch_toggle_and_validation(client: TestClient) -> None:
    initial = client.get("/api/live/kill-switch")
    assert initial.status_code == 200
    assert initial.json()["active"] is False

    enabled = client.post(
        "/api/live/kill-switch",
        json={"active": True, "reason": "manual halt", "actor": "desk"},
    )
    assert enabled.status_code == 200
    assert enabled.json()["active"] is True

    disabled = client.post(
        "/api/live/kill-switch",
        json={"active": False, "reason": "resume", "actor": "desk"},
    )
    assert disabled.status_code == 200
    assert disabled.json()["active"] is False

    assert client.post(
        "/api/live/kill-switch",
        json={"active": True, "actor": "desk"},
    ).status_code == 422


def test_list_attempts_newest_first(client: TestClient) -> None:
    response = client.get("/api/live/attempts")
    assert response.status_code == 200
    rows = response.json()
    assert len(rows) == 1
    assert rows[0]["decision"] == "denied"
    assert rows[0]["code"] == "kill_switch_active"
    assert rows[0]["symbol"] == "EURUSD"
