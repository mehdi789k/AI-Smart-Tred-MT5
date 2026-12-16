from __future__ import annotations

import pytest
from app.api.routes import strategies as strategies_router
from app.core.config import get_settings
from app.core.db import get_db
from app.main import app
from app.models import Base, Strategy, StrategyExecutionLog, StrategyVersion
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


app.dependency_overrides[strategies_router.get_db] = _override_get_db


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


def _create_strategy(*, allow_python_execution: bool = False) -> int:
    db = TestingSessionLocal()
    try:
        strategy = Strategy(
            name="SMA custom",
            type="sma",
            symbol="EURUSD",
            timeframe="M1",
            parameters={"fast": 2, "slow": 3, "allow_short": True},
            enabled=True,
            allow_python_execution=allow_python_execution,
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
                code=DEFAULT_CODE,
            )
        )
        db.commit()
        db.refresh(strategy)
        return strategy.id
    finally:
        db.close()


def _code() -> str:
    return DEFAULT_CODE


DEFAULT_CODE = "def generate_signals(bars, params):\n    return []\n"


def _patch_settings(**overrides) -> None:
    settings = get_settings()
    for key, value in overrides.items():
        setattr(settings, key, value)


def test_execution_is_disabled_by_default_and_audited(client: TestClient) -> None:
    strategy_id = _create_strategy()
    _patch_settings(custom_strategy_execution_enabled=False)

    response = client.post(
        f"/api/strategies/{strategy_id}/versions/1/execution-check",
        params={"code": _code()},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["allowed"] is False
    assert body["executed"] is False
    assert "disabled globally" in body["reason"]

    db = TestingSessionLocal()
    try:
        logs = db.query(StrategyExecutionLog).all()
        assert len(logs) == 1
        assert logs[0].allowed is False
        assert logs[0].strategy_version == 1
        assert len(logs[0].code_sha256) == 64
    finally:
        db.close()


def test_strategy_must_opt_in_even_when_global_enabled(client: TestClient) -> None:
    strategy_id = _create_strategy(allow_python_execution=False)
    _patch_settings(custom_strategy_execution_enabled=True)

    response = client.post(
        f"/api/strategies/{strategy_id}/versions/1/execution-check",
        params={"code": _code()},
    )

    body = response.json()
    assert body["allowed"] is False
    assert "does not opt in" in body["reason"]
    assert body["executed"] is False


def test_opted_in_strategy_is_allowed_but_still_not_executed(client: TestClient) -> None:
    strategy_id = _create_strategy(allow_python_execution=True)
    _patch_settings(custom_strategy_execution_enabled=True)

    response = client.post(
        f"/api/strategies/{strategy_id}/versions/1/execution-check",
        params={"code": _code()},
    )

    body = response.json()
    assert body["allowed"] is True
    assert body["executed"] is False


def test_mismatched_code_is_rejected(client: TestClient) -> None:
    strategy_id = _create_strategy(allow_python_execution=True)
    _patch_settings(custom_strategy_execution_enabled=True)

    response = client.post(
        f"/api/strategies/{strategy_id}/versions/1/execution-check",
        params={"code": "print('different')"},
    )

    body = response.json()
    assert body["allowed"] is False
    assert "does not match" in body["reason"]


def test_unknown_version_returns_404(client: TestClient) -> None:
    strategy_id = _create_strategy()

    response = client.post(
        f"/api/strategies/{strategy_id}/versions/9/execution-check",
        params={"code": _code()},
    )

    assert response.status_code == 404