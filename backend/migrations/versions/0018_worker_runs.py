"""Revision 0018: worker cycle runs for operational status."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0018_worker_runs"
down_revision = "0017_worker_lock"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "worker_runs",
        sa.Column("id", sa.Integer, primary_key=True, nullable=False),
        sa.Column("lock_key", sa.String(length=64), nullable=False),
        sa.Column("owner", sa.String(length=128), nullable=False),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("exit_code", sa.Integer, nullable=True),
        sa.Column("equity", sa.Float, nullable=True),
        sa.Column("strategies", sa.Integer, nullable=False, server_default="0"),
        sa.Column("signals", sa.Integer, nullable=False, server_default="0"),
        sa.Column("filled", sa.Integer, nullable=False, server_default="0"),
        sa.Column("rejected", sa.Integer, nullable=False, server_default="0"),
        sa.Column("skipped", sa.Integer, nullable=False, server_default="0"),
        sa.Column("errors", sa.Integer, nullable=False, server_default="0"),
        sa.Column("interval_seconds", sa.Integer, nullable=False, server_default="60"),
        sa.Column("mt5_ready", sa.Boolean, nullable=True),
        sa.Column("sync_error", sa.Text, nullable=True),
        sa.Column("details", sa.JSON, nullable=True),
    )
    op.create_index("ix_worker_runs_lock_key", "worker_runs", ["lock_key"])
    op.create_index("ix_worker_runs_started_at", "worker_runs", ["started_at"])


def downgrade() -> None:
    op.drop_index("ix_worker_runs_started_at", table_name="worker_runs")
    op.drop_index("ix_worker_runs_lock_key", table_name="worker_runs")
    op.drop_table("worker_runs")