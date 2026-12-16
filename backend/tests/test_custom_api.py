from __future__ import annotations

import pytest
from app.api.routes import strategies as strategies_router
from app.core.db import get_db
from app.main import app
from app.models import Base, Strategy, StrategyVersion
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


@pytest.fixture(autouse=True)
def _clean_db():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield


@pytest.fixture()
def client(_clean_db):
    previous = app.dependency_overrides.get(strategies_router.get_db)
    previous_db = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[strategies_router.get_db] = _override_get_db
    try:
        db = TestingSessionLocal()
        try:
            create_user(db, username="tester", password="correct horse")
        finally:
            db.close()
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
            app.dependency_overrides.pop(strategies_router.get_db, None)
        else:
            app.dependency_overrides[strategies_router.get_db] = previous
        if previous_db is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous_db


def _create_strategy() -> int:
    db = TestingSessionLocal()
    try:
        strategy = Strategy(
            name="SMA code",
            type="sma",
            symbol="EURUSD",
            timeframe="M1",
            parameters={"fast": 2, "slow": 3, "allow_short": True},
            enabled=True,
            version=1,
        )
        db.add(strategy)
        db.flush()
        db.add(
            StrategyVersion(
                strategy_id=strategy.id,
                version=1,
                name=strategy.name,
                type=strategy.type,
                symbol=strategy.symbol,
                timeframe=strategy.timeframe,
                parameters=strategy.parameters,
                enabled=strategy.enabled,
            )
        )
        db.commit()
        db.refresh(strategy)
        return strategy.id
    finally:
        db.close()


def test_upload_and_download_strategy_code(client: TestClient) -> None:
    strategy_id = _create_strategy()
    code = "def generate_signals(bars, params):\n    return []\n"

    upload = client.post(
        f"/api/strategies/{strategy_id}/versions/1/code",
        params={"code": code},
    )
    assert upload.status_code == 200, upload.text

    download = client.get(f"/api/strategies/{strategy_id}/versions/1/code")
    assert download.status_code == 200
    assert download.json()["code"] == code


def test_upload_new_version_creates_code_and_bumps_strategy_version(client: TestClient) -> None:
    strategy_id = _create_strategy()
    code = "def generate_signals(bars, params):\n    return ['buy']\n"

    upload = client.post(
        f"/api/strategies/{strategy_id}/versions/2/code",
        params={"code": code},
    )
    assert upload.status_code == 200, upload.text

    download = client.get(f"/api/strategies/{strategy_id}/versions/2/code")
    assert download.json()["code"] == code

    strategy = client.get(f"/api/strategies/{strategy_id}")
    assert strategy.status_code == 200
    assert strategy.json()["version"] == 2


def test_download_missing_code_returns_404(client: TestClient) -> None:
    strategy_id = _create_strategy()

    response = client.get(f"/api/strategies/{strategy_id}/versions/1/code")

    assert response.status_code == 404


def test_diff_versions_returns_added_and_removed_lines(client: TestClient) -> None:
    strategy_id = _create_strategy()
    client.post(
        f"/api/strategies/{strategy_id}/versions/1/code",
        params={"code": "line1\nline2\n"},
    )
    client.post(
        f"/api/strategies/{strategy_id}/versions/2/code",
        params={"code": "line1\nline3\n"},
    )

    diff = client.get(f"/api/strategies/{strategy_id}/versions/1/diff/2")

    assert diff.status_code == 200
    payload = diff.json()
    assert "line2\n" in payload["removed"]
    assert "line3\n" in payload["added"]


def test_upload_code_rejects_non_python_suffix(client: TestClient) -> None:
    strategy_id = _create_strategy()

    response = client.post(
        f"/api/strategies/{strategy_id}/versions/1/code",
        params={"code": "x", "filename": "script.txt"},
    )

    assert response.status_code == 422


def test_upload_code_rejects_empty_code(client: TestClient) -> None:
    strategy_id = _create_strategy()

    response = client.post(
        f"/api/strategies/{strategy_id}/versions/1/code",
        params={"code": ""},
    )

    assert response.status_code == 422


def test_upload_code_does_not_compile_or_execute(client: TestClient) -> None:
    strategy_id = _create_strategy()
    code = "def generate_signals(bars, params):\n    return ["

    response = client.post(
        f"/api/strategies/{strategy_id}/versions/1/code",
        params={"code": code},
    )

    assert response.status_code == 200
    download = client.get(f"/api/strategies/{strategy_id}/versions/1/code")
    assert download.json()["code"] == code