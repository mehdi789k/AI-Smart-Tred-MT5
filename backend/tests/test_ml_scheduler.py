from __future__ import annotations

import numpy as np
import pytest
from app.models import Base, MlModel, MlTrainingRun, MlWorkerLock, MlWorkerRun
from app.services.ml.scheduler import acquire_lock, run_training_job
from app.services.ml.train import deserialize_model
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker


def _bars(n_rows: int, seed: int) -> list[dict[str, float]]:
    rng = np.random.default_rng(seed)
    close = 100 + np.cumsum(rng.normal(0, 1, n_rows))
    return [
        {
            "open": float(close[i] - rng.uniform(0, 0.5)),
            "high": float(close[i] + rng.uniform(0.1, 1.0)),
            "low": float(close[i] - rng.uniform(0.1, 1.0)),
            "close": float(close[i]),
            "volume": float(rng.integers(100, 1000)),
            "spread": float(rng.uniform(0.0001, 0.001)),
        }
        for i in range(n_rows)
    ]


@pytest.fixture()
def engine(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'ml.db'}")
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture()
def session_factory(engine):
    return sessionmaker(bind=engine, autoflush=False, autocommit=False)


def _counts(session) -> dict[str, int]:
    return {
        "runs": session.execute(select(func.count()).select_from(MlTrainingRun)).scalar_one(),
        "models": session.execute(select(func.count()).select_from(MlModel)).scalar_one(),
        "worker_runs": session.execute(select(func.count()).select_from(MlWorkerRun)).scalar_one(),
        "locks": session.execute(select(func.count()).select_from(MlWorkerLock)).scalar_one(),
    }


def _active(session, symbol: str = "EURUSD", timeframe: str = "M1") -> MlModel | None:
    return (
        session.execute(
            select(MlModel).where(
                MlModel.symbol == symbol,
                MlModel.timeframe == timeframe,
                MlModel.is_active.is_(True),
            )
        )
        .scalars()
        .first()
    )


def test_repeated_job_with_same_data_is_idempotent(session_factory) -> None:
    session = session_factory()
    try:
        bars = _bars(300, seed=1)
        first = run_training_job(
            session, symbol="EURUSD", timeframe="M1", bars=bars, owner="w1", auto_promote=True
        )
        assert first["status"] == "trained"
        assert first["promoted"] is True

        second = run_training_job(
            session, symbol="EURUSD", timeframe="M1", bars=bars, owner="w2", auto_promote=True
        )
        assert second["status"] == "skipped"
        assert second["reason"] == "unchanged_data"

        counts = _counts(session)
        assert counts["runs"] == 1
        assert counts["models"] == 1
        assert _active(session) is not None
    finally:
        session.close()


def test_scheduler_records_requested_model_type(session_factory) -> None:
    session = session_factory()
    try:
        result = run_training_job(
            session,
            symbol="EURUSD",
            timeframe="M1",
            bars=_bars(300, seed=8),
            owner="w1",
            auto_promote=True,
            model_type="gradient_boosting",
        )
        assert result["status"] == "trained"
        assert result["promoted"] is True

        run = session.execute(
            select(MlTrainingRun).order_by(MlTrainingRun.id.desc()).limit(1)
        ).scalars().first()
        assert run is not None
        assert run.model_type == "gradient_boosting"

        active = _active(session)
        assert active is not None
        assert active.model_type == "gradient_boosting"
    finally:
        session.close()


def test_lock_prevents_concurrent_execution(session_factory) -> None:
    holder = session_factory()
    other = session_factory()
    try:
        assert acquire_lock(holder, "EURUSD", "M1", "worker-a") is True

        result = run_training_job(
            other,
            symbol="EURUSD",
            timeframe="M1",
            bars=_bars(300, seed=2),
            owner="worker-b",
        )
        assert result["status"] == "locked"
        assert _counts(other)["runs"] == 0
        assert _counts(other)["models"] == 0

        # The holder can still run (reentrant for the same owner) after releasing.
        from app.services.ml.scheduler import release_lock

        release_lock(holder, "EURUSD", "M1", "worker-a")
        assert acquire_lock(other, "EURUSD", "M1", "worker-b") is True
    finally:
        holder.close()
        other.close()


def test_failure_does_not_change_active_model_and_releases_lock(session_factory) -> None:
    session = session_factory()
    try:
        seeded = run_training_job(
            session,
            symbol="EURUSD",
            timeframe="M1",
            bars=_bars(300, seed=3),
            owner="w1",
            auto_promote=True,
        )
        assert seeded["status"] == "trained"
        active_before = _active(session)
        assert active_before is not None
        models_before = _counts(session)["models"]

        # Oversized artifact fails after lock acquisition; must roll back and release.
        failed = run_training_job(
            session,
            symbol="EURUSD",
            timeframe="M1",
            bars=_bars(300, seed=4),
            owner="w2",
            auto_promote=True,
            max_model_bytes=64,
        )
        assert failed["status"] == "failed"

        session.expire_all()
        active_after = _active(session)
        assert active_after is not None
        assert active_after.id == active_before.id
        assert _counts(session)["models"] == models_before
        assert _counts(session)["locks"] == 0

        statuses = [
            row.status
            for row in session.execute(select(MlWorkerRun).order_by(MlWorkerRun.id)).scalars()
        ]
        assert "success" in statuses
        assert statuses.count("failed") >= 1
    finally:
        session.close()


def test_insufficient_bars_fails_without_training(session_factory) -> None:
    session = session_factory()
    try:
        result = run_training_job(
            session,
            symbol="EURUSD",
            timeframe="M1",
            bars=_bars(10, seed=5),
            owner="w1",
        )
        assert result["status"] == "failed"
        assert result["reason"] == "insufficient_bars"
        assert _counts(session)["runs"] == 0
        assert _counts(session)["models"] == 0
        assert _counts(session)["locks"] == 0
    finally:
        session.close()


def test_new_data_creates_new_version_and_can_leave_it_candidate(session_factory) -> None:
    session = session_factory()
    try:
        first = run_training_job(
            session,
            symbol="EURUSD",
            timeframe="M1",
            bars=_bars(300, seed=6),
            owner="w1",
            auto_promote=False,
        )
        assert first["status"] == "trained"
        assert first["promoted"] is False
        assert _active(session) is None

        second = run_training_job(
            session,
            symbol="EURUSD",
            timeframe="M1",
            bars=_bars(300, seed=7),
            owner="w2",
            auto_promote=False,
        )
        assert second["status"] == "trained"
        assert second["version"] == 2
        assert _counts(session)["runs"] == 2
        assert _counts(session)["models"] == 2
        # Still exactly one active or none; never two.
        assert (
            session.execute(
                select(func.count()).select_from(MlModel).where(MlModel.is_active.is_(True))
            ).scalar_one()
            <= 1
        )
    finally:
        session.close()


def test_scheduler_run_metadata_has_oos_and_provenance(session_factory) -> None:
    session = session_factory()
    try:
        result = run_training_job(
            session,
            symbol="EURUSD",
            timeframe="M1",
            bars=_bars(300, seed=10),
            owner="w1",
            auto_promote=False,
        )
        assert result["status"] == "trained"
        run = (
            session.execute(select(MlTrainingRun).order_by(MlTrainingRun.id.desc()).limit(1))
            .scalars()
            .first()
        )
        assert run is not None
        assert "test_accuracy" in run.metrics
        assert run.data_fingerprint == result["fingerprint"]

        metadata = deserialize_model(run.artifact)["metadata"]
        assert metadata["data"]["source"] == "bars"
        assert metadata["data"]["fingerprint"] == result["fingerprint"]
        assert metadata["leakage"]["pass"] is True
        assert (
            metadata["split"]["test"][0]
            >= metadata["split"]["val"][1] + metadata["split"]["gap"]
        )
    finally:
        session.close()