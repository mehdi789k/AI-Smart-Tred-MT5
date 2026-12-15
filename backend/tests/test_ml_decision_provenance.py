from __future__ import annotations

from datetime import UTC, datetime

import numpy as np
import pytest
from app.models import Base, Decision, MlModel, Strategy
from app.services.ml.decision import count_disagreements, record_decision
from app.services.ml.scheduler import run_training_job
from sqlalchemy import create_engine, select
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
def session_factory(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'decisions.db'}")
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    yield factory
    engine.dispose()


def _strategy(session, symbol: str = "EURUSD", timeframe: str = "M1") -> Strategy:
    strategy = Strategy(
        name=f"native-{symbol}",
        type="native",
        symbol=symbol,
        timeframe=timeframe,
        parameters={},
    )
    session.add(strategy)
    session.commit()
    session.refresh(strategy)
    return strategy


def _active_model(session, symbol: str = "EURUSD", timeframe: str = "M1") -> MlModel | None:
    return session.execute(
        select(MlModel).where(
            MlModel.symbol == symbol,
            MlModel.timeframe == timeframe,
            MlModel.is_active.is_(True),
        )
    ).scalars().first()


def test_decision_persists_full_ml_provenance(session_factory) -> None:
    session = session_factory()
    try:
        strategy = _strategy(session)
        trained = run_training_job(
            session,
            symbol="EURUSD",
            timeframe="M1",
            bars=_bars(300, seed=11),
            owner="w1",
            auto_promote=True,
        )
        assert trained["status"] == "trained"
        active = _active_model(session)
        assert active is not None

        decision = record_decision(
            session,
            strategy=strategy,
            symbol="EURUSD",
            timeframe="M1",
            bar_time=datetime(2026, 1, 2, 3, 4, tzinfo=UTC),
            strategy_side="buy",
            bars=_bars(120, seed=12)[-120:],
        )

        assert decision.ml_evaluated is True
        assert decision.ml_side in {"buy", "sell"}
        assert decision.ml_score is not None and 0.0 <= decision.ml_score <= 1.0
        assert decision.ml_confidence is not None and 0.0 <= decision.ml_confidence <= 1.0
        assert decision.model_id == active.id
        assert decision.model_version == active.version
        assert decision.ml_filtered is (decision.ml_side != "buy")
        assert decision.ml_reason.startswith(("ml_ok", "ml_vetoed"))
        assert count_disagreements(session, symbol="EURUSD", timeframe="M1") == (
            1 if decision.ml_filtered else 0
        )
    finally:
        session.close()


def test_decision_without_model_is_filtered_not_disagreement(session_factory) -> None:
    session = session_factory()
    try:
        strategy = _strategy(session, symbol="GBPUSD")
        decision = record_decision(
            session,
            strategy=strategy,
            symbol="GBPUSD",
            timeframe="M1",
            bar_time=datetime(2026, 1, 3, 0, 0, tzinfo=UTC),
            strategy_side="sell",
            bars=_bars(120, seed=13)[-120:],
        )

        assert decision.ml_evaluated is False
        assert decision.ml_side is None
        assert decision.ml_score is None
        assert decision.ml_confidence is None
        assert decision.model_id is None
        assert decision.model_version is None
        assert decision.ml_filtered is True
        assert decision.ml_reason == "no_active_model"
        # An unevaluated row must never be counted as a disagreement.
        assert count_disagreements(session, symbol="GBPUSD", timeframe="M1") == 0
    finally:
        session.close()


def test_legacy_unevaluated_row_is_not_counted_as_disagreement(session_factory) -> None:
    session = session_factory()
    try:
        strategy = _strategy(session, symbol="USDJPY")
        session.add(
            Decision(
                strategy_id=strategy.id,
                symbol="USDJPY",
                timeframe="M1",
                bar_time=datetime(2026, 1, 4, 0, 0, tzinfo=UTC),
                strategy_side="sell",
                ml_side="buy",  # legacy row carries a side but no evaluation
                ml_reason="legacy",
                ml_evaluated=False,
                ml_filtered=False,
            )
        )
        session.commit()
        assert count_disagreements(session, symbol="USDJPY", timeframe="M1") == 0
    finally:
        session.close()