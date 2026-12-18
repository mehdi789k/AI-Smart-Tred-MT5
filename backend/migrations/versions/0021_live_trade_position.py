"""Add live trade magic/position ticket for broker-side exits (Phase 3)."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0021_live_trade_position"
down_revision = "0020_live_execution"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "live_trades",
        sa.Column("magic", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "live_trades",
        sa.Column("position_ticket", sa.String(64), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("live_trades", "position_ticket")
    op.drop_column("live_trades", "magic")
