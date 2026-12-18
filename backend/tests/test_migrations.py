from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from app.models import Bar, Symbol
from sqlalchemy import create_engine, inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

ROOT = Path(__file__).resolve().parents[2]


def alembic_cfg(url: str) -> Config:
    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "backend" / "migrations"))
    cfg.set_main_option("sqlalchemy.url", url)
    return cfg


def test_migrations_create_schema_unique_and_roundtrip(tmp_path: Path) -> None:
    url = f"sqlite:///{tmp_path / 'test.db'}"
    cfg = alembic_cfg(url)

    command.upgrade(cfg, "head")

    engine = create_engine(url)
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    assert {
        "symbols",
        "symbol_settings",
        "bars",
        "data_sync_state",
        "strategies",
        "strategy_versions",
        "backtest_runs",
        "backtest_trades",
        "backtest_equity_points",
        "live_orders",
        "live_trades",
    } <= tables

    live_order_columns = {column["name"] for column in inspector.get_columns("live_orders")}
    assert {"request_id", "broker_ticket", "deal_id", "status"} <= live_order_columns
    assert "uq_live_orders_request_id" in {
        constraint["name"] for constraint in inspector.get_unique_constraints("live_orders")
    }
    assert "uq_live_trades_order_id" in {
        constraint["name"] for constraint in inspector.get_unique_constraints("live_trades")
    }
    reconciliation_columns = {
        column["name"] for column in inspector.get_columns("order_reconciliations")
    }
    assert "live_order_id" in reconciliation_columns

    bar_constraints = {
        constraint["name"] for constraint in inspector.get_unique_constraints("bars")
    }
    assert "uq_bar_symbol_tf_time" in bar_constraints

    version_constraints = {
        constraint["name"] for constraint in inspector.get_unique_constraints("strategy_versions")
    }
    assert "uq_strategy_versions_strategy_version" in version_constraints

    with Session(engine) as session:
        session.add(Symbol(mt5_symbol="EURUSD"))
        session.commit()

        session.add(
            Bar(
                symbol_id=1,
                timeframe="M1",
                utc_time=datetime(2026, 1, 1, tzinfo=UTC),
                open=1.0,
                high=2.0,
                low=0.5,
                close=1.5,
                volume=10,
            )
        )
        session.commit()

        with pytest.raises(IntegrityError):
            session.add(
                Bar(
                    symbol_id=1,
                    timeframe="M1",
                    utc_time=datetime(2026, 1, 1, tzinfo=UTC),
                    open=1.0,
                    high=2.0,
                    low=0.5,
                    close=1.5,
                    volume=10,
                )
            )
            session.commit()
        session.rollback()

    command.downgrade(cfg, "base")
    assert "bars" not in inspect(engine).get_table_names()

    command.upgrade(cfg, "head")
    assert "bars" in inspect(engine).get_table_names()
