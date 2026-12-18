from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest
from app.core.config import Settings
from app.models import Base, LiveApproval, LiveOrder, LiveTrade
from app.services.risk.approvals import compute_policy_hash, live_policy_payload, save_approval
from app.testing.fakes_live import FakeLiveBroker
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "send_live_demo.py"
_spec = importlib.util.spec_from_file_location("send_live_demo_under_test", SCRIPT)
assert _spec is not None and _spec.loader is not None
send_live_demo = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(send_live_demo)


def _setup():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    broker = FakeLiveBroker(echo_request=True)
    with SessionLocal() as db:
        from app.models import Symbol, SymbolSettings

        symbol = Symbol(
            mt5_symbol="EURUSD", display_name="EURUSD", is_whitelist=True, is_tradeable=True
        )
        db.add(symbol)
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
        payload = live_policy_payload(
            settings,
            magic=20261218,
            side="buy",
            request_id="approval",
            contract_size=settings.contract_size,
            volume_min=settings.volume_min,
            volume_max=settings.volume_max,
            volume_step=settings.volume_step,
            max_hold_seconds=settings.max_hold_seconds,
        )
        approval, _ = save_approval(
            db,
            account="91570948",
            server="SRV-1",
            connection_id=broker.connection_fingerprint(),
            policy_hash=compute_policy_hash(payload),
            actor="tester",
            reason="test approval",
        )
        approval_id = approval.id
        counts = {
            "orders": int(db.scalar(select(func.count()).select_from(LiveOrder)) or 0),
            "trades": int(db.scalar(select(func.count()).select_from(LiveTrade)) or 0),
            "approvals": int(db.scalar(select(func.count()).select_from(LiveApproval)) or 0),
        }
        return SessionLocal, broker, approval_id, counts


def _live_settings() -> Settings:
    return Settings(
        _env_file=None,
        paper_only=False,
        live_demo=True,
        live_approval_enabled=True,
        live_shadow=False,
    )


def _args(approval_id: int, *, send: bool = False, confirm: str | None = None) -> list[str]:
    argv = [
        "--symbol",
        "EURUSD",
        "--side",
        "buy",
        "--volume",
        "0.01",
        "--sl",
        "1.09",
        "--tp",
        "1.11",
        "--price",
        "1.10",
        "--strategy-id",
        "0",
        "--account",
        "91570948",
        "--server",
        "SRV-1",
        "--connection-id",
        "fake-fingerprint",
        "--approval-id",
        str(approval_id),
        "--request-id",
        "approval",
        "--magic",
        "20261218",
        "--contract-size",
        "100000",
        "--volume-min",
        "0.01",
        "--volume-max",
        "10",
        "--volume-step",
        "0.01",
        "--max-hold-seconds",
        "3600",
    ]
    if send:
        argv.append("--send-one")
        if confirm is None:
            confirm = "DEMO-LIVE"
        argv.extend(["--confirm", confirm])
    return argv


def _counts(SessionLocal) -> dict[str, int]:
    with SessionLocal() as db:
        return {
            "orders": int(db.scalar(select(func.count()).select_from(LiveOrder)) or 0),
            "trades": int(db.scalar(select(func.count()).select_from(LiveTrade)) or 0),
            "approvals": int(db.scalar(select(func.count()).select_from(LiveApproval)) or 0),
        }


def test_missing_sl_tp_is_rejected_before_broker(monkeypatch, capsys) -> None:
    def _must_not_construct() -> None:
        raise AssertionError("missing SL/TP constructed a broker")

    monkeypatch.setattr(send_live_demo, "MT5Live", _must_not_construct)
    argv = _args(0)
    for flag in ("--sl", "--tp"):
        index = argv.index(flag)
        del argv[index : index + 2]
    with pytest.raises(SystemExit) as excinfo:
        send_live_demo._parse_args(argv)
    assert excinfo.value.code == 2


def test_dry_run_writes_nothing_and_does_not_construct_broker(monkeypatch, capsys) -> None:
    SessionLocal, broker, approval_id, counts = _setup()

    def _must_not_construct() -> None:
        raise AssertionError("dry run constructed a broker")

    monkeypatch.setattr(send_live_demo, "MT5Live", _must_not_construct)
    rc = send_live_demo.main(_args(approval_id), session_factory=SessionLocal)
    out = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert out["status"] == "dry_run"
    assert out["written"] is False
    assert out["approval_id"] == approval_id
    assert broker.sends == []
    assert _counts(SessionLocal) == counts


def test_send_requires_exact_confirmation(capsys) -> None:
    SessionLocal, broker, approval_id, counts = _setup()
    with pytest.raises(SystemExit) as excinfo:
        send_live_demo.main(
            _args(approval_id, send=True, confirm="maybe"), session_factory=SessionLocal
        )
    assert excinfo.value.code == 2
    assert broker.sends == []
    assert _counts(SessionLocal) == counts


def test_kill_switch_blocks_send_without_broker_call(monkeypatch, capsys) -> None:
    SessionLocal, broker, approval_id, counts = _setup()
    monkeypatch.setattr(send_live_demo, "get_settings", _live_settings)

    class _Client:
        def __init__(self, inner):
            self.inner = inner

        def initialize(self) -> bool:
            return True

        def __getattr__(self, name):
            return getattr(self.inner, name)

    monkeypatch.setattr(send_live_demo, "MT5Live", lambda: _Client(broker))
    from app.execution.reconcile import set_kill_switch

    with SessionLocal() as db:
        set_kill_switch(db, active=True, reason="test halt", actor="tester")

    rc = send_live_demo.main(_args(approval_id, send=True), session_factory=SessionLocal)
    out = json.loads(capsys.readouterr().out)
    assert rc == 2
    assert out["status"] == "denied"
    assert out["code"] == "kill_switch_active"
    assert broker.sends == []
    assert _counts(SessionLocal)["orders"] == 0
    assert _counts(SessionLocal)["trades"] == 0


def test_connection_mismatch_blocks_send_before_broker(monkeypatch, capsys) -> None:
    SessionLocal, broker, approval_id, counts = _setup()
    monkeypatch.setattr(send_live_demo, "get_settings", _live_settings)

    def _must_not_construct() -> None:
        raise AssertionError("connection mismatch constructed a broker")

    monkeypatch.setattr(send_live_demo, "MT5Live", _must_not_construct)
    argv = _args(approval_id, send=True)
    argv[argv.index("--connection-id") + 1] = "wrong-fingerprint"
    rc = send_live_demo.main(argv, session_factory=SessionLocal)
    out = json.loads(capsys.readouterr().out)
    assert rc == 2
    assert out["status"] == "denied"
    assert out["code"] == "connection_mismatch"
    assert broker.sends == []
    assert _counts(SessionLocal) == counts


def test_paper_only_blocks_send_before_broker(monkeypatch, capsys) -> None:
    SessionLocal, broker, approval_id, counts = _setup()

    def _must_not_construct() -> None:
        raise AssertionError("paper-only send constructed a broker")

    monkeypatch.setattr(
        send_live_demo, "get_settings", lambda: Settings(_env_file=None, paper_only=True)
    )
    monkeypatch.setattr(send_live_demo, "MT5Live", _must_not_construct)
    rc = send_live_demo.main(_args(approval_id, send=True), session_factory=SessionLocal)
    out = json.loads(capsys.readouterr().out)
    assert rc == 2
    assert out["status"] == "denied"
    assert out["code"] == "paper_only"
    assert broker.sends == []
    assert _counts(SessionLocal) == counts


def test_send_once_replays_without_new_send_and_denies_after_revoke(monkeypatch, capsys) -> None:
    SessionLocal, broker, approval_id, counts = _setup()
    monkeypatch.setattr(send_live_demo, "get_settings", _live_settings)

    class _Client:
        def __init__(self, inner):
            self.inner = inner

        def initialize(self) -> bool:
            return True

        def __getattr__(self, name):
            return getattr(self.inner, name)

    monkeypatch.setattr(send_live_demo, "MT5Live", lambda: _Client(broker))

    rc = send_live_demo.main(_args(approval_id, send=True), session_factory=SessionLocal)
    out = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert out["status"] == "sent"
    assert out["written"] is True
    assert out["broker_ticket"] == "5001"
    assert broker.sends and len(broker.sends) == 1
    assert _counts(SessionLocal)["orders"] == 1
    assert _counts(SessionLocal)["trades"] == 1

    rc = send_live_demo.main(_args(approval_id, send=True), session_factory=SessionLocal)
    out = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert "idempotent replay" in out["message"]
    assert len(broker.sends) == 1
    assert _counts(SessionLocal)["orders"] == 1

    from app.services.risk.approval_cli import revoke_approval_by_id

    with SessionLocal() as db:
        assert revoke_approval_by_id(db, approval_id, actor="tester", reason="test revoke")

    rc = send_live_demo.main(_args(approval_id, send=True), session_factory=SessionLocal)
    out = json.loads(capsys.readouterr().out)
    assert rc == 2
    assert out["status"] == "denied"
    assert out["code"] == "no_active_approval"
    assert len(broker.sends) == 1
    assert _counts(SessionLocal)["orders"] == 1
