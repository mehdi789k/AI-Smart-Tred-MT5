from __future__ import annotations

import json

import pytest
from app.models import Base, LiveApproval, Symbol, SymbolSettings
from app.services.risk.approval_cli import (
    ApprovalPolicyInput,
    create_approval,
    revoke_approval_by_id,
)
from app.services.risk.approvals import get_active_approval
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from scripts.approve_live import main

POLICY = ApprovalPolicyInput(
    magic=20261218,
    side="buy",
    request_id="cli-test",
    contract_size=100_000.0,
    volume_min=0.01,
    volume_max=10.0,
    volume_step=0.01,
    max_hold_seconds=3600,
)


def _engine():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    return engine, sessionmaker(bind=engine, autoflush=False, autocommit=False)


def _setup():
    engine, SessionLocal = _engine()
    with SessionLocal() as db:
        symbol = Symbol(
            mt5_symbol="EURUSD",
            display_name="EURUSD",
            is_whitelist=True,
            is_tradeable=True,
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
        db.refresh(settings)
    return SessionLocal, settings


def _loaded(db, settings: SymbolSettings) -> SymbolSettings:
    loaded = db.scalar(select(SymbolSettings).where(SymbolSettings.id == settings.id))
    assert loaded is not None
    return loaded


def _create_kwargs() -> dict[str, str]:
    return {
        "account": "100",
        "server": "SRV-1",
        "connection_id": "conn-1",
        "actor": "tester",
        "reason": "unit test",
    }


def test_create_noop_and_rotate_on_policy_change() -> None:
    SessionLocal, settings = _setup()
    with SessionLocal() as db:
        settings = _loaded(db, settings)
        first = create_approval(db, settings, POLICY, **_create_kwargs())
        assert first.created is True
        second = create_approval(db, settings, POLICY, **_create_kwargs())
        assert second.created is False
        assert second.approval_id == first.approval_id
        assert second.policy_hash == first.policy_hash

        settings.risk_percent = 0.5
        db.commit()
        third = create_approval(db, settings, POLICY, **_create_kwargs())
        assert third.created is True
        assert third.approval_id != first.approval_id
        assert (
            get_active_approval(
                db,
                account="100",
                server="SRV-1",
                connection_id="conn-1",
                policy_hash=first.policy_hash,
            )
            is None
        )
        assert (
            get_active_approval(
                db,
                account="100",
                server="SRV-1",
                connection_id="conn-1",
                policy_hash=third.policy_hash,
            )
            is not None
        )


def test_revoke_disables_and_is_idempotent() -> None:
    SessionLocal, settings = _setup()
    with SessionLocal() as db:
        settings = _loaded(db, settings)
        result = create_approval(db, settings, POLICY, **_create_kwargs())
        assert revoke_approval_by_id(
            db,
            result.approval_id,
            actor="tester",
            reason="done",
        )
        assert (
            get_active_approval(
                db,
                account="100",
                server="SRV-1",
                connection_id="conn-1",
                policy_hash=result.policy_hash,
            )
            is None
        )
        assert (
            revoke_approval_by_id(
                db,
                result.approval_id,
                actor="tester",
                reason="again",
            )
            is False
        )


def test_cli_dry_run_writes_nothing(capsys) -> None:
    SessionLocal, _settings = _setup()
    rc = main(
        [
            "--symbol",
            "EURUSD",
            "--account",
            "100",
            "--server",
            "SRV-1",
            "--connection-id",
            "conn-1",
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
            "--actor",
            "tester",
            "--reason",
            "dry run",
            "--dry-run",
            "--json",
        ],
        session_factory=SessionLocal,
    )
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["status"] == "dry_run"
    assert payload["written"] is False
    assert len(payload["policy_hash"]) == 64
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(LiveApproval)) == 0


def test_cli_create_then_revoke(capsys) -> None:
    SessionLocal, _settings = _setup()
    base = [
        "--symbol",
        "EURUSD",
        "--account",
        "100",
        "--server",
        "SRV-1",
        "--connection-id",
        "conn-1",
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
        "--actor",
        "tester",
        "--reason",
        "cli test",
        "--json",
    ]
    assert main(base, session_factory=SessionLocal) == 0
    created = json.loads(capsys.readouterr().out)
    assert created["status"] == "ok"
    assert created["created"] is True

    assert (
        main(
            [
                "--revoke",
                str(created["approval_id"]),
                "--actor",
                "tester",
                "--reason",
                "done",
                "--json",
            ],
            session_factory=SessionLocal,
        )
        == 0
    )
    revoked = json.loads(capsys.readouterr().out)
    assert revoked["status"] == "revoked"
    assert revoked["approval_id"] == created["approval_id"]


def test_cli_rejects_pending_order_type(capsys) -> None:
    SessionLocal, settings = _setup()
    with SessionLocal() as db:
        settings = _loaded(db, settings)
        settings.order_type = "limit"
        db.commit()
    rc = main(
        [
            "--symbol",
            "EURUSD",
            "--account",
            "100",
            "--server",
            "SRV-1",
            "--connection-id",
            "conn-1",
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
            "--actor",
            "tester",
            "--reason",
            "should fail",
            "--json",
        ],
        session_factory=SessionLocal,
    )
    assert rc == 2
    payload = json.loads(capsys.readouterr().out)
    assert payload["code"] == "pending_not_supported"
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(LiveApproval)) == 0


def test_cli_requires_create_options() -> None:
    with pytest.raises(SystemExit) as excinfo:
        main(["--actor", "tester", "--reason", "missing options"])
    assert excinfo.value.code == 2
