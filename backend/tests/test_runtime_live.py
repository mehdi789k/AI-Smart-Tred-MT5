from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from app.core.config import Settings
from app.execution.reconcile import set_kill_switch
from app.models import (
    Bar,
    LiveBrokerSnapshot,
    LiveOrder,
    LiveOrderAttempt,
    LiveTrade,
    PaperOrder,
    PaperTrade,
    RiskState,
    Strategy,
    Symbol,
    SymbolSettings,
    WorkerRun,
)
from app.services.risk.approvals import (
    compute_policy_hash,
    live_policy_payload,
    save_approval,
)
from app.services.risk.live_config import live_execution_gate
from app.testing.fakes_live import FakeLiveBroker
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from workers import live_runtime


def _engine():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    from app.models import Base

    Base.metadata.create_all(engine)
    return engine, sessionmaker(bind=engine, autoflush=False, autocommit=False)


def _setup(*, rising: bool = True):
    engine, SessionLocal = _engine()
    now = datetime(2026, 12, 14, 10, 0, tzinfo=UTC)
    start = datetime(2026, 12, 14, 9, 0, tzinfo=UTC)
    with SessionLocal() as db:
        symbol = Symbol(
            mt5_symbol="EURUSD",
            display_name="EURUSD",
            is_whitelist=True,
            is_tradeable=True,
        )
        db.add(symbol)
        db.commit()
        strategy = Strategy(
            name="runtime-live-sma",
            type="sma",
            symbol="EURUSD",
            timeframe="M1",
            parameters={"fast": 5, "slow": 10, "allow_short": False},
            enabled=True,
        )
        db.add(strategy)
        db.commit()
        settings = SymbolSettings(
            symbol_id=symbol.id,
            is_enabled=True,
            fixed_volume=None,
            risk_percent=0.25,
            order_type="market",
            session_start="00:00",
            session_end="23:59",
            session_overnight=False,
            weekdays=list(range(7)),
            max_hold_seconds=3600,
            allow_short=False,
            contract_size=100_000.0,
            volume_min=0.01,
            volume_max=10.0,
            volume_step=0.01,
        )
        db.add(settings)
        db.commit()
        for index in range(60):
            close = 1.10 + index * 0.0001 if rising else 1.10
            db.add(
                Bar(
                    symbol_id=symbol.id,
                    timeframe="M1",
                    utc_time=start + timedelta(minutes=index),
                    open=close - 0.0001,
                    high=close + 0.0002,
                    low=close - 0.0002,
                    close=close,
                    volume=10,
                )
            )
        db.commit()
        db.refresh(symbol)
        db.refresh(strategy)
        db.refresh(settings)
        return engine, SessionLocal, now, symbol, strategy, settings


def _live_settings(
    *,
    daily: float = 1.0,
    total: float = 10.0,
    max_positions: int = 1,
    max_volume: float = 10.0,
) -> Settings:
    return Settings(
        _env_file=None,
        paper_only=False,
        live_demo=True,
        live_approval_enabled=True,
        live_max_open_positions=max_positions,
        live_max_volume=max_volume,
        live_max_daily_loss_pct=daily,
        live_max_total_drawdown_pct=total,
        live_magic=20261218,
    )


def _approval(
    db,
    broker: FakeLiveBroker,
    symbol_settings: SymbolSettings,
    *,
    side: str = "buy",
    contract_size: float | None = None,
    volume_min: float | None = None,
    volume_max: float | None = None,
    volume_step: float | None = None,
    max_hold_seconds: int | None = None,
) -> None:
    account = broker.account()
    assert account is not None
    payload = live_policy_payload(
        symbol_settings,
        magic=20261218,
        side=side,
        request_id="approval",
        contract_size=contract_size or symbol_settings.contract_size,
        volume_min=volume_min or symbol_settings.volume_min,
        volume_max=volume_max or symbol_settings.volume_max,
        volume_step=volume_step or symbol_settings.volume_step,
        max_hold_seconds=max_hold_seconds or symbol_settings.max_hold_seconds,
    )
    save_approval(
        db,
        account=str(account.login),
        server=str(account.server),
        connection_id=broker.connection_fingerprint(),
        policy_hash=compute_policy_hash(payload),
        actor="tester",
        reason="test approval",
    )


def _counts(db) -> dict[str, int]:
    return {
        "orders": int(db.scalar(select(func.count()).select_from(LiveOrder)) or 0),
        "trades": int(db.scalar(select(func.count()).select_from(LiveTrade)) or 0),
        "attempts": int(db.scalar(select(func.count()).select_from(LiveOrderAttempt)) or 0),
        "paper_orders": int(db.scalar(select(func.count()).select_from(PaperOrder)) or 0),
        "paper_trades": int(db.scalar(select(func.count()).select_from(PaperTrade)) or 0),
    }


def _append_bars(db, symbol_id: int, start: datetime, closes: list[float]) -> None:
    for index, close in enumerate(closes):
        db.add(
            Bar(
                symbol_id=symbol_id,
                timeframe="M1",
                utc_time=start + timedelta(minutes=index),
                open=close,
                high=close + 0.0002,
                low=close - 0.0002,
                close=close,
                volume=10,
            )
        )
    db.commit()


def test_live_cycle_fills_and_binds_real_ticket() -> None:
    _, SessionLocal, now, symbol, _strategy, symbol_settings = _setup()
    broker = FakeLiveBroker(echo_request=True)
    with SessionLocal() as db:
        _approval(db, broker, symbol_settings)
        report = live_runtime.run_cycle(db, broker=broker, now=now, settings=_live_settings())
        assert report.filled == 1, report.details
        order = db.scalar(select(LiveOrder).where(LiveOrder.symbol == "EURUSD"))
        assert order is not None and order.status == "filled"
        assert order.broker_ticket == "5001"
        trade = db.scalar(select(LiveTrade).where(LiveTrade.status == "open"))
        assert trade is not None
        assert trade.broker_ticket == "5001"
        assert trade.deal_id == "6001"
        assert trade.magic == 20261218
        assert trade.position_ticket is None
        assert trade.volume == pytest.approx(broker.sends[0].volume)
        assert len(broker.positions()) == 1
        assert _counts(db)["paper_orders"] == 0
        assert _counts(db)["paper_trades"] == 0
        assert symbol.id is not None


def test_live_cycle_without_approval_sends_nothing() -> None:
    _, SessionLocal, now, _symbol, _strategy, symbol_settings = _setup()
    broker = FakeLiveBroker(echo_request=True)
    with SessionLocal() as db:
        report = live_runtime.run_cycle(db, broker=broker, now=now, settings=_live_settings())
        assert report.filled == 0
        assert report.skipped >= 1
        assert broker.checks == []
        assert broker.sends == []
        assert _counts(db)["orders"] == 0
        assert _counts(db)["trades"] == 0
        assert _counts(db)["attempts"] >= 1
        assert _counts(db)["paper_orders"] == 0
        assert _counts(db)["paper_trades"] == 0


def test_live_cycle_writes_broker_snapshot() -> None:
    _, SessionLocal, now, _symbol, _strategy, symbol_settings = _setup()
    broker = FakeLiveBroker(echo_request=True)
    with SessionLocal() as db:
        _approval(db, broker, symbol_settings)
        report = live_runtime.run_cycle(db, broker=broker, now=now, settings=_live_settings())
        assert report.filled == 1, report.details
        assert report.broker_snapshot is True
        snapshot = db.scalar(select(LiveBrokerSnapshot).order_by(LiveBrokerSnapshot.id.desc()))
        assert snapshot is not None
        assert snapshot.account == str(broker.account().login)
        assert snapshot.server == broker.account().server
        assert snapshot.status == "ok"
        assert snapshot.equity == pytest.approx(10_000.0)
        assert len(snapshot.positions) == 1
        assert snapshot.positions[0]["ticket"] == 7001
        assert snapshot.orders == []


def test_policy_change_invalidates_approval() -> None:
    _, SessionLocal, now, _symbol, _strategy, symbol_settings = _setup()
    broker = FakeLiveBroker(echo_request=True)
    with SessionLocal() as db:
        _approval(db, broker, symbol_settings)
        settings = db.scalar(select(SymbolSettings).where(SymbolSettings.id == symbol_settings.id))
        assert settings is not None
        settings.risk_percent = 0.5
        db.commit()
        report = live_runtime.run_cycle(db, broker=broker, now=now, settings=_live_settings())
        assert report.filled == 0
        assert broker.sends == []
        assert _counts(db)["orders"] == 0
        assert _counts(db)["attempts"] >= 1


def test_live_cycle_is_idempotent_and_respects_one_position() -> None:
    _, SessionLocal, now, _symbol, _strategy, symbol_settings = _setup()
    broker = FakeLiveBroker(echo_request=True)
    with SessionLocal() as db:
        _approval(db, broker, symbol_settings)
        first = live_runtime.run_cycle(db, broker=broker, now=now, settings=_live_settings())
        assert first.filled == 1
        before = _counts(db)
        second = live_runtime.run_cycle(db, broker=broker, now=now, settings=_live_settings())
        assert second.filled == 0
        assert any(d.get("reason") == "position_open" for d in second.details)
        assert len(broker.sends) == 1
        assert _counts(db) == before


def test_kill_switch_blocks_all_entries() -> None:
    _, SessionLocal, now, _symbol, _strategy, symbol_settings = _setup()
    broker = FakeLiveBroker(echo_request=True)
    with SessionLocal() as db:
        _approval(db, broker, symbol_settings)
        set_kill_switch(db, active=True, reason="test", actor="tester")
        report = live_runtime.run_cycle(db, broker=broker, now=now, settings=_live_settings())
        assert report.status == "paused"
        assert broker.sends == []
        assert _counts(db)["orders"] == 0
        assert _counts(db)["trades"] == 0


def test_daily_loss_cap_blocks_new_entries() -> None:
    _, SessionLocal, now, symbol, strategy, symbol_settings = _setup()
    broker = FakeLiveBroker(echo_request=True, equity=9990.0)
    with SessionLocal() as db:
        _approval(db, broker, symbol_settings)
        db.add(
            RiskState(
                strategy_id=int(strategy.id),
                account_login="91570948",
                account_server="SRV-1",
                day_key=now.date().isoformat(),
                day_start_equity=10_000.0,
                daily_peak_equity=10_000.0,
                total_peak_equity=10_000.0,
                reset_count=0,
            )
        )
        db.commit()
        report = live_runtime.run_cycle(
            db, broker=broker, now=now, settings=_live_settings(daily=0.0)
        )
        assert report.filled == 0
        assert any(d.get("reason") == "risk_gate" for d in report.details)
        assert broker.sends == []
        assert _counts(db)["orders"] == 0


def test_live_exit_closes_trade_and_order() -> None:
    _, SessionLocal, now, symbol, _strategy, symbol_settings = _setup()
    broker = FakeLiveBroker(echo_request=True)
    with SessionLocal() as db:
        _approval(db, broker, symbol_settings)
        first = live_runtime.run_cycle(db, broker=broker, now=now, settings=_live_settings())
        assert first.filled == 1
        start = now + timedelta(minutes=1)
        closes = [1.10 - 0.005 * index for index in range(1, 21)]
        _append_bars(db, symbol.id, start, closes)
        broker.mark(1.00)
        second = live_runtime.run_cycle(
            db,
            broker=broker,
            now=start + timedelta(minutes=20),
            settings=_live_settings(),
        )
        assert second.filled == 0, second.details
        assert db.scalar(select(LiveTrade).where(LiveTrade.status == "open")) is None
        order = db.scalar(select(LiveOrder).order_by(LiveOrder.id))
        assert order is not None and order.status == "closed"
        assert broker.positions() == []
        assert _counts(db)["paper_orders"] == 0


def test_low_equity_sizing_rejects_below_min_lot() -> None:
    _, SessionLocal, now, _symbol, _strategy, symbol_settings = _setup()
    broker = FakeLiveBroker(echo_request=True, equity=100.0)
    with SessionLocal() as db:
        _approval(db, broker, symbol_settings)
        report = live_runtime.run_cycle(db, broker=broker, now=now, settings=_live_settings())
        assert report.filled == 0
        assert any(
            d.get("code") == "below_min_lot" or d.get("reason") == "below_min_lot"
            for d in report.details
        ), report.details
        assert broker.sends == []
        assert _counts(db)["orders"] == 0


def test_disabled_strategy_still_exits() -> None:
    _, SessionLocal, now, symbol, strategy, symbol_settings = _setup()
    broker = FakeLiveBroker(echo_request=True)
    with SessionLocal() as db:
        _approval(db, broker, symbol_settings)
        first = live_runtime.run_cycle(db, broker=broker, now=now, settings=_live_settings())
        assert first.filled == 1
        strategy.enabled = False
        db.commit()
        start = now + timedelta(minutes=1)
        closes = [1.10 - 0.005 * index for index in range(1, 21)]
        _append_bars(db, symbol.id, start, closes)
        broker.mark(1.00)
        second = live_runtime.run_cycle(
            db,
            broker=broker,
            now=start + timedelta(minutes=20),
            settings=_live_settings(),
        )
        assert second.filled == 0
        assert db.scalar(select(LiveTrade).where(LiveTrade.status == "open")) is None
        order = db.scalar(select(LiveOrder).order_by(LiveOrder.id))
        assert order is not None and order.status == "closed"
        assert broker.positions() == []


def test_run_once_records_worker_run() -> None:
    _, SessionLocal, now, _symbol, _strategy, symbol_settings = _setup()
    broker = FakeLiveBroker(echo_request=True)
    with SessionLocal() as db:
        _approval(db, broker, symbol_settings)
        report = live_runtime.run_once(
            broker=broker,
            settings=_live_settings(),
            now=now,
            session_factory=SessionLocal,
        )
        assert report.filled == 1
        run = db.scalar(select(WorkerRun).order_by(WorkerRun.started_at.desc()).limit(1))
        assert run is not None
        assert run.status == "ok"
        assert run.filled == 1
        assert run.mt5_ready is True


def test_live_cycle_shadow_logs_intent_without_send_or_ledger() -> None:
    _, SessionLocal, now, _symbol, _strategy, symbol_settings = _setup()
    broker = FakeLiveBroker(echo_request=True)
    with SessionLocal() as db:
        _approval(db, broker, symbol_settings)
        before = _counts(db)
        report = live_runtime.run_cycle(
            db,
            broker=broker,
            now=now,
            settings=_live_settings(),
            shadow=True,
        )
        assert report.status == "shadow"
        assert report.shadow_intents == 1
        assert report.filled == 0
        assert broker.sends == []
        assert broker.checks == []
        assert _counts(db) == before
        assert any(detail.get("reason") == "shadow_order_planned" for detail in report.details)


def test_shadow_gate_allows_observation_without_live_flags() -> None:
    settings = Settings(
        _env_file=None,
        paper_only=True,
        live_demo=False,
        live_approval_enabled=False,
    )
    assert live_execution_gate(settings).allowed is False
    shadow = live_execution_gate(settings, shadow=True)
    assert shadow.allowed is True
    assert shadow.code == "shadow_mode"
