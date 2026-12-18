"""Add read-only broker snapshots for the live dashboard (Phase 5)."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0022_live_broker_snapshot"
down_revision = "0021_live_trade_position"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "live_broker_snapshots",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("account", sa.String(64), nullable=False, server_default=""),
        sa.Column("server", sa.String(64), nullable=False, server_default=""),
        sa.Column("connection_id", sa.String(64), nullable=False, server_default=""),
        sa.Column("captured_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("source", sa.String(32), nullable=False, server_default="mt5"),
        sa.Column("status", sa.String(16), nullable=False, server_default="ok"),
        sa.Column("equity", sa.Float(), nullable=True),
        sa.Column("balance", sa.Float(), nullable=True),
        sa.Column("positions", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("orders", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("error", sa.Text(), nullable=True),
    )
    op.create_index(
        "ix_live_broker_snapshots_captured_at",
        "live_broker_snapshots",
        ["captured_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_live_broker_snapshots_captured_at", table_name="live_broker_snapshots")
    op.drop_table("live_broker_snapshots")