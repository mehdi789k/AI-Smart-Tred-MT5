from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from app.adapters.mt5_live import MT5Live
from app.core.db import get_db
from app.execution.reconcile import set_kill_switch
from app.main import app
from app.models import (
    Base,
    LiveApproval,
    LiveBrokerSnapshot,
    LiveOrder,
    LiveTrade,
    OrderReconciliation,
    Strategy,
)
from app.services.auth import create_user
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def _override_get_db():
    db = TestingSession()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture()
def live_client():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    db = TestingSession()
    try:
        create_user(db, username="desk", password="correct horse")
    finally:
        db.close()

    previous = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = _override_get_db
    try:
        with TestClient(app) as client:
            login = client.post(
                "/api/auth/login",
                json={"username": "desk", "password": "correct horse"},
            )
            assert login.status_code == 200
            client.headers["Authorization"] = f"Bearer {login.json()['token']}"
            with TestingSession() as db:
                _seed_live(db)
            yield client, TestingSession
    finally:
        if previous is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous


def _seed_live(db) -> None:
    now = datetime.now(UTC)
    strategy = Strategy(
        name="dashboard-test",
        type="test",
        symbol="XAUUSD_l",
        timeframe="H1",
        parameters={},
        enabled=True,
    )
    db.add(strategy)
    db.commit()
    db.refresh(strategy)

    unknown_order = LiveOrder(
        strategy_id=strategy.id,
        symbol="XAUUSD_l",
        side="buy",
        order_type="market",
        volume_requested=0.02,
        volume_filled=0.01,
        status="unknown",
        request_price=2000.0,
        magic=1,
        comment="live-test",
        connection_id="conn-1",
        policy_hash="policy",
        request_id="req-dashboard-unknown",
        created_at=now - timedelta(minutes=10),
        filled_at=None,
        reject_code="",
        reject_reason="",
        last_error="timeout",
    )
    filled_order = LiveOrder(
        strategy_id=strategy.id,
        symbol="XAUUSD_l",
        side="buy",
        order_type="market",
        volume_requested=0.01,
        volume_filled=0.01,
        status="filled",
        request_price=2000.0,
        magic=1,
        comment="live-test",
        broker_ticket="5001",
        deal_id="6001",
        connection_id="conn-1",
        policy_hash="policy",
        request_id="req-dashboard-filled",
        created_at=now - timedelta(minutes=20),
        filled_at=now - timedelta(minutes=19),
        reject_code="",
        reject_reason="",
        last_error="",
    )
    db.add_all([unknown_order, filled_order])
    db.commit()

    open_trade = LiveTrade(
        order_id=filled_order.id,
        strategy_id=strategy.id,
        symbol="XAUUSD_l",
        side="buy",
        volume=0.01,
        entry_time=now - timedelta(minutes=19),
        entry_price=2000.0,
        contract_size=100.0,
        magic=1,
        broker_ticket="5001",
        deal_id="6001",
        position_ticket="7001",
        status="open",
        created_at=now - timedelta(minutes=19),
    )
    closed_trade = LiveTrade(
        order_id=unknown_order.id,
        strategy_id=strategy.id,
        symbol="XAUUSD_l",
        side="buy",
        volume=0.01,
        entry_time=now - timedelta(hours=2),
        entry_price=1990.0,
        contract_size=100.0,
        magic=1,
        broker_ticket="5002",
        deal_id="6003",
        position_ticket="7002",
        exit_time=now - timedelta(minutes=5),
        exit_price=2010.0,
        gross_pnl=10.0,
        costs=0.7,
        net_pnl=9.3,
        status="closed",
        created_at=now - timedelta(hours=2),
    )
    db.add_all([open_trade, closed_trade])
    db.add(
        LiveApproval(
            account="ACC-1",
            server="SRV-1",
            connection_id="conn-1",
            policy_hash="policy",
            active=True,
            created_at=now - timedelta(minutes=30),
        )
    )
    db.add(
        OrderReconciliation(
            live_order_id=unknown_order.id,
            broker_ref="req-dashboard-unknown",
            symbol="XAUUSD_l",
            strategy_id=strategy.id,
            state="ambiguous",
            broker_ticket="",
            deal_id="",
            message="two positions",
            created_at=now - timedelta(minutes=9),
        )
    )
    db.commit()
    set_kill_switch(db, active=True, reason="test", actor="test")
    db.commit()


def test_live_dashboard_counts_alerts_and_kill_switch(live_client) -> None:
    client, _session = live_client
    response = client.get("/api/live/dashboard")
    assert response.status_code == 200
    payload = response.json()

    assert payload["scope"] == "live/demo"
    assert payload["counts"]["orders"] == 2
    assert payload["counts"]["filled_orders"] == 1
    assert payload["counts"]["unknown_orders"] == 1
    assert payload["counts"]["ambiguous_reconciliations"] == 1
    assert payload["counts"]["open_trades"] == 1
    assert payload["counts"]["closed_trades"] == 1
    assert payload["counts"]["active_approvals"] == 1
    assert payload["counts"]["kill_switch_active"] is True
    assert len(payload["orders"]) == 2
    assert len(payload["trades"]) == 2
    assert payload["kill_switch"]["active"] is True

    codes = {alert["code"] for alert in payload["alerts"]}
    assert "live_unknown_orders" in codes
    assert "live_ambiguous_reconciliations" in codes
    assert "kill_switch_active" in codes
    assert "no_active_approvals" not in codes


def test_live_dashboard_reports_missing_broker_snapshot(live_client) -> None:
    client, _session = live_client
    response = client.get("/api/live/dashboard")
    assert response.status_code == 200
    payload = response.json()
    assert payload["broker_snapshot"] is None
    codes = {alert["code"] for alert in payload["alerts"]}
    assert "live_broker_snapshot_unavailable" in codes


def test_live_dashboard_reads_latest_broker_snapshot(live_client) -> None:
    client, session = live_client
    captured_at = datetime.now(UTC) - timedelta(seconds=90)
    with session() as db:
        db.add(
            LiveBrokerSnapshot(
                account="ACC-1",
                server="SRV-1",
                connection_id="conn-1",
                captured_at=captured_at,
                status="ok",
                equity=10_001.5,
                balance=10_000.0,
                positions=[
                    {
                        "ticket": 7001,
                        "symbol": "XAUUSD_l",
                        "type": 0,
                        "volume": 0.01,
                        "open_price": 2000.0,
                        "current_price": 2001.0,
                        "profit": 10.0,
                        "swap": 0.0,
                        "commission": 0.0,
                        "magic": 1,
                        "comment": "test",
                    }
                ],
                orders=[],
                error=None,
            )
        )
        db.commit()

    response = client.get("/api/live/dashboard")
    assert response.status_code == 200
    payload = response.json()
    snapshot = payload["broker_snapshot"]
    assert snapshot is not None
    assert snapshot["status"] == "ok"
    assert snapshot["account"] == "ACC-1"
    assert snapshot["server"] == "SRV-1"
    assert snapshot["equity"] == pytest.approx(10_001.5)
    assert len(snapshot["positions"]) == 1
    assert snapshot["positions"][0]["ticket"] == 7001
    assert snapshot["age_seconds"] < 120
    assert snapshot["is_stale"] is False
    codes = {alert["code"] for alert in payload["alerts"]}
    assert "live_broker_snapshot_unavailable" not in codes
    assert "live_broker_snapshot_stale" not in codes


def test_live_dashboard_flags_stale_broker_snapshot(live_client) -> None:
    client, session = live_client
    captured_at = datetime.now(UTC) - timedelta(minutes=10)
    with session() as db:
        db.add(
            LiveBrokerSnapshot(
                account="ACC-1",
                server="SRV-1",
                connection_id="conn-1",
                captured_at=captured_at,
                status="ok",
                equity=10_000.0,
                balance=10_000.0,
                positions=[],
                orders=[],
                error=None,
            )
        )
        db.commit()

    payload = client.get("/api/live/dashboard").json()
    snapshot = payload["broker_snapshot"]
    assert snapshot is not None
    assert snapshot["age_seconds"] >= 600
    assert snapshot["is_stale"] is True
    codes = {alert["code"] for alert in payload["alerts"]}
    assert "live_broker_snapshot_stale" in codes


def test_live_dashboard_filters_orders_and_trades(live_client) -> None:
    client, session = live_client
    with session() as db:
        filled_order = db.scalar(select(LiveOrder).where(LiveOrder.status == "filled"))
        closed_trade = db.scalar(select(LiveTrade).where(LiveTrade.status == "closed"))
        assert filled_order is not None and closed_trade is not None
        filled_id = filled_order.id
        closed_id = closed_trade.id

    response = client.get(
        "/api/live/dashboard",
        params={
            "order_status": "filled",
            "trade_status": "closed",
            "symbol": "XAUUSD_l",
            "limit": 10,
        },
    )
    assert response.status_code == 200
    payload = response.json()
    assert [order["id"] for order in payload["orders"]] == [filled_id]
    assert [trade["id"] for trade in payload["trades"]] == [closed_id]
    assert payload["counts"]["orders"] == 2
    assert payload["counts"]["closed_trades"] == 1


def test_live_dashboard_does_not_touch_mt5(live_client, monkeypatch) -> None:
    client, _session = live_client

    def fail_initialize(self):
        raise AssertionError("dashboard endpoint must not initialize MT5")

    monkeypatch.setattr(MT5Live, "initialize", fail_initialize)
    response = client.get("/api/live/dashboard")
    assert response.status_code == 200
    assert response.json()["scope"] == "live/demo"
