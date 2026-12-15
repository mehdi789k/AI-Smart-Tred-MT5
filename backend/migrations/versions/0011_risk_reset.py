"""Revision 0011: risk state (daily/total peaks) and audit events (P7-T2)."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0011_risk_reset"
down_revision = "0010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "risk_state",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column(
            "strategy_id",
            sa.Integer(),
            sa.ForeignKey("strategies.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("day_key", sa.String(length=32), nullable=False),
        sa.Column("day_start_equity", sa.Float(), nullable=False),
        sa.Column("daily_peak_equity", sa.Float(), nullable=False),
        sa.Column("total_peak_equity", sa.Float(), nullable=False),
        sa.Column("reset_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint(
            "strategy_id", "day_key", name="uq_risk_state_strategy_day"
        ),
    )
    op.create_table(
        "risk_events",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column(
            "strategy_id",
            sa.Integer(),
            sa.ForeignKey("strategies.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("event_type", sa.String(length=32), nullable=False),
        sa.Column("reason", sa.String(length=512), nullable=False, server_default=""),
        sa.Column("actor", sa.String(length=128), nullable=False, server_default=""),
        sa.Column("day_key", sa.String(length=32), nullable=False, server_default=""),
        sa.Column("before_json", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("after_json", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index(
        "ix_risk_events_strategy_created",
        "risk_events",
        ["strategy_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_risk_events_strategy_created", table_name="risk_events")
    op.drop_table("risk_events")
    op.drop_table("risk_state")