from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from app.core.config import Settings
from app.core.db import get_db
from app.main import app
from app.models import Base, Decision, LogRetentionState, Strategy, StrategyExecutionLog
from app.services import logs_retention
from app.services.auth import create_user
from app.services.logs_retention import maybe_prune_logs, prune_logs
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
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


def _seed() -> None:
    db = TestingSessionLocal()
    try:
        Base.metadata.drop_all(engine)
        Base.metadata.create_all(engine)
        strategy = Strategy(
            name="logs",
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
                Decision(
                    strategy_id=strategy.id,
                    symbol="EURUSD",
                    timeframe="M1",
                    bar_time=now,
                    strategy_side="buy",
                    ml_side="buy",
                    ml_score=0.72,
                    ml_confidence=0.61,
                    ml_reason="test_buy",
                    ml_evaluated=True,
                    ml_filtered=False,
                ),
                Decision(
                    strategy_id=strategy.id,
                    symbol="GBPUSD",
                    timeframe="M1",
                    bar_time=now,
                    strategy_side="sell",
                    ml_side=None,
                    ml_score=None,
                    ml_confidence=None,
                    ml_reason="paper_runtime",
                    ml_evaluated=False,
                    ml_filtered=False,
                ),
                Decision(
                    strategy_id=strategy.id,
                    symbol="GBPUSD",
                    timeframe="M2",
                    bar_time=now,
                    strategy_side="sell",
                    ml_side="sell",
                    ml_score=0.4,
                    ml_confidence=0.55,
                    ml_reason="test_m2",
                    ml_evaluated=True,
                    ml_filtered=False,
                ),
                Decision(
                    strategy_id=strategy.id,
                    symbol="EURUSD",
                    timeframe="M3",
                    bar_time=now,
                    strategy_side="buy",
                    ml_side=None,
                    ml_score=None,
                    ml_confidence=None,
                    ml_reason="password=hunter2 api_key=abc",
                    ml_evaluated=False,
                    ml_filtered=False,
                ),
                StrategyExecutionLog(
                    strategy_id=strategy.id,
                    strategy_version=1,
                    code_sha256="a" * 64,
                    allowed=True,
                    reason="ok",
                ),
                StrategyExecutionLog(
                    strategy_id=strategy.id,
                    strategy_version=1,
                    code_sha256="b" * 64,
                    allowed=False,
                    reason="denied password=hunter2",
                    created_at=now - timedelta(hours=1),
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


@pytest.fixture()
def anon_client():
    previous = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = _override_get_db
    _seed()
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        if previous is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous


def test_logs_require_auth(anon_client: TestClient) -> None:
    assert anon_client.get("/api/logs/decisions").status_code == 401
    assert anon_client.get("/api/logs/execution").status_code == 401


def test_decisions_endpoint_returns_provenance(client: TestClient) -> None:
    response = client.get("/api/logs/decisions")
    assert response.status_code == 200
    rows = response.json()
    assert len(rows) == 4
    required = {
        "id",
        "strategy_id",
        "symbol",
        "timeframe",
        "bar_time",
        "strategy_side",
        "ml_side",
        "ml_score",
        "ml_confidence",
        "ml_reason",
        "ml_evaluated",
        "ml_filtered",
        "model_id",
        "model_version",
        "created_at",
    }
    assert required <= set(rows[0])
    gbp = [
        row
        for row in rows
        if row["symbol"] == "GBPUSD" and row["timeframe"] == "M1"
    ]
    assert len(gbp) == 1
    assert gbp[0]["ml_side"] is None
    assert gbp[0]["ml_evaluated"] is False


def test_decisions_filter_by_symbol_and_limit(client: TestClient) -> None:
    filtered = client.get(
        "/api/logs/decisions",
        params={"symbol": "EURUSD", "timeframe": "M1"},
    )
    assert filtered.status_code == 200
    assert len(filtered.json()) == 1
    assert filtered.json()[0]["symbol"] == "EURUSD"

    limited = client.get("/api/logs/decisions", params={"limit": 1})
    assert limited.status_code == 200
    assert len(limited.json()) == 1


def test_execution_log_endpoint(client: TestClient) -> None:
    response = client.get("/api/logs/execution")
    assert response.status_code == 200
    rows = response.json()
    assert len(rows) == 2
    assert {
        "id",
        "strategy_id",
        "strategy_version",
        "code_sha256",
        "allowed",
        "reason",
        "created_at",
    } <= set(rows[0])
    assert rows[0]["allowed"] is False or any(
        row["allowed"] for row in rows
    )
    assert any(row["allowed"] is True for row in rows)
    assert any(row["allowed"] is False for row in rows)


def test_execution_log_filter_by_strategy(client: TestClient) -> None:
    rows = client.get("/api/logs/execution", params={"strategy_id": 999999}).json()
    assert rows == []


def test_decisions_pagination_total_header(client: TestClient) -> None:
    first = client.get("/api/logs/decisions", params={"limit": 1, "offset": 0})
    second = client.get("/api/logs/decisions", params={"limit": 1, "offset": 1})
    assert first.status_code == 200
    assert first.headers["X-Total-Count"] == "4"
    assert len(first.json()) == 1
    assert len(second.json()) == 1
    assert first.json()[0]["id"] != second.json()[0]["id"]


def test_decisions_filter_timeframe_and_ml_evaluated(client: TestClient) -> None:
    m2 = client.get("/api/logs/decisions", params={"timeframe": "M2"})
    assert m2.status_code == 200
    assert len(m2.json()) == 1
    assert m2.json()[0]["timeframe"] == "M2"

    false_rows = client.get("/api/logs/decisions", params={"ml_evaluated": "false"})
    assert len(false_rows.json()) == 2
    true_rows = client.get("/api/logs/decisions", params={"ml_evaluated": "true"})
    assert len(true_rows.json()) == 2
    assert {row["timeframe"] for row in true_rows.json()} == {"M1", "M2"}


def test_logs_meta_reports_retention_redaction_and_counts(client: TestClient) -> None:
    meta = client.get("/api/logs/meta")
    assert meta.status_code == 200
    body = meta.json()
    assert body["retention"]["days"] == 30
    assert body["retention"]["max_rows"] == 200_000
    assert body["retention"]["max_rows_per_table"] == 200_000
    assert body["retention"]["purge_enabled"] is True
    assert body["retention"]["purge_mode"] == "manual"
    assert body["retention"]["last_purged_at"] is None
    assert "ml_reason" in body["redaction"]["fields"]
    assert body["counts"] == {"decisions": 4, "execution": 2}
    assert body["pagination"]["max_limit"] == 200


def test_logs_redact_credentials(client: TestClient) -> None:
    row = client.get(
        "/api/logs/decisions",
        params={"symbol": "EURUSD", "timeframe": "M3"},
    ).json()[0]
    assert "password=***" in row["ml_reason"]
    assert "api_key=***" in row["ml_reason"]
    assert "hunter2" not in row["ml_reason"]
    assert "abc" not in row["ml_reason"]

    denied = client.get("/api/logs/execution", params={"allowed": "false"}).json()[0]
    assert "password=***" in denied["reason"]
    assert "hunter2" not in denied["reason"]


def test_maybe_prune_logs_manual_skip_and_auto_prune(monkeypatch) -> None:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(engine)
    db = TestingSessionLocal()
    try:
        strategy = Strategy(
            name="auto-prune",
            type="builtin",
            symbol="EURUSD",
            timeframe="M1",
            parameters={},
        )
        db.add(strategy)
        db.commit()
        db.refresh(strategy)
        old = datetime(2026, 1, 1, tzinfo=UTC)
        db.add(
            Decision(
                strategy_id=strategy.id,
                symbol="EURUSD",
                timeframe="M1",
                bar_time=old,
                strategy_side="buy",
                ml_reason="old",
                created_at=old,
            )
        )
        db.commit()

        manual = Settings(
            log_purge_enabled=True,
            log_purge_mode="manual",
            log_retention_days=30,
            log_max_rows=2,
        )
        monkeypatch.setattr(logs_retention, "get_settings", lambda: manual)
        assert maybe_prune_logs(db, now=datetime(2026, 12, 20, 12, tzinfo=UTC)) is None
        assert db.scalar(select(func.count()).select_from(Decision)) == 1
        assert (
            db.scalar(select(LogRetentionState).where(LogRetentionState.id == 1))
            is None
        )

        auto = Settings(
            log_purge_enabled=True,
            log_purge_mode="auto",
            log_purge_interval_minutes=0,
            log_retention_days=30,
            log_max_rows=2,
        )
        monkeypatch.setattr(logs_retention, "get_settings", lambda: auto)
        pruned = maybe_prune_logs(db, now=datetime(2026, 12, 20, 12, tzinfo=UTC))
        assert pruned is not None
        assert pruned.decisions_deleted == 1
        assert db.scalar(select(func.count()).select_from(Decision)) == 0
        state = db.scalar(select(LogRetentionState).where(LogRetentionState.id == 1))
        assert state is not None and state.last_purged_at is not None

        auto.log_purge_interval_minutes = 60
        assert maybe_prune_logs(
            db,
            now=datetime(2026, 12, 20, 12, 5, tzinfo=UTC),
        ) is None
    finally:
        db.close()
        Base.metadata.drop_all(engine)
        engine.dispose()


def test_logs_purge_dry_run_and_commit() -> None:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(
        bind=engine, autoflush=False, autocommit=False
    )
    Base.metadata.create_all(engine)
    db = TestingSessionLocal()
    try:
        strategy = Strategy(
            name="prune",
            type="builtin",
            symbol="EURUSD",
            timeframe="M1",
            parameters={},
        )
        db.add(strategy)
        db.commit()
        db.refresh(strategy)

        old = datetime(2026, 1, 1, tzinfo=UTC)
        recent = datetime(2026, 12, 20, 10, 0, tzinfo=UTC)
        db.add_all(
            [
                Decision(
                    strategy_id=strategy.id,
                    symbol="EURUSD",
                    timeframe="M1",
                    bar_time=old,
                    strategy_side="buy",
                    ml_reason="old",
                    created_at=old,
                ),
                Decision(
                    strategy_id=strategy.id,
                    symbol="EURUSD",
                    timeframe="M2",
                    bar_time=recent,
                    strategy_side="buy",
                    ml_reason="recent",
                    created_at=recent,
                ),
                Decision(
                    strategy_id=strategy.id,
                    symbol="EURUSD",
                    timeframe="M3",
                    bar_time=recent,
                    strategy_side="sell",
                    ml_reason="recent",
                    created_at=recent,
                ),
                Decision(
                    strategy_id=strategy.id,
                    symbol="EURUSD",
                    timeframe="M4",
                    bar_time=recent,
                    strategy_side="buy",
                    ml_reason="recent",
                    created_at=recent,
                ),
                Decision(
                    strategy_id=strategy.id,
                    symbol="EURUSD",
                    timeframe="M5",
                    bar_time=old,
                    strategy_side="sell",
                    ml_reason="old",
                    created_at=old,
                ),
                StrategyExecutionLog(
                    strategy_id=strategy.id,
                    strategy_version=1,
                    code_sha256="a" * 64,
                    allowed=True,
                    reason="old",
                    created_at=old,
                ),
                StrategyExecutionLog(
                    strategy_id=strategy.id,
                    strategy_version=1,
                    code_sha256="b" * 64,
                    allowed=True,
                    reason="recent",
                    created_at=recent,
                ),
                StrategyExecutionLog(
                    strategy_id=strategy.id,
                    strategy_version=1,
                    code_sha256="c" * 64,
                    allowed=True,
                    reason="recent",
                    created_at=recent,
                ),
                StrategyExecutionLog(
                    strategy_id=strategy.id,
                    strategy_version=1,
                    code_sha256="d" * 64,
                    allowed=True,
                    reason="recent",
                    created_at=recent,
                ),
            ]
        )
        db.commit()

        dry = prune_logs(
            db,
            retention_days=30,
            max_rows=2,
            dry_run=True,
            commit=False,
        )
        assert dry.decisions_deleted == 3
        assert dry.execution_deleted == 2
        assert db.scalar(select(func.count()).select_from(Decision)) == 5
        assert db.scalar(select(func.count()).select_from(StrategyExecutionLog)) == 4
        assert db.scalar(select(LogRetentionState).where(LogRetentionState.id == 1)) is None

        committed = prune_logs(
            db,
            retention_days=30,
            max_rows=2,
            commit=True,
        )
        assert committed.decisions_deleted == 3
        assert committed.execution_deleted == 2
        assert db.scalar(select(func.count()).select_from(Decision)) == 2
        assert db.scalar(select(func.count()).select_from(StrategyExecutionLog)) == 2
        retention_state = db.scalar(
            select(LogRetentionState).where(LogRetentionState.id == 1)
        )
        assert retention_state is not None
        assert retention_state.last_purged_at is not None
        assert retention_state.last_decisions_deleted == 3
        assert retention_state.last_execution_deleted == 2
    finally:
        db.close()
        Base.metadata.drop_all(engine)
        engine.dispose()
