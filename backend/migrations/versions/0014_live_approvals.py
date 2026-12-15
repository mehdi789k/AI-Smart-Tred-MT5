"""Revision 0014: live approval bindings and order-path audit (P7-T5)."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0014_live_approvals"
down_revision = "0013_paper_execution"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "live_approvals",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("account", sa.String(length=64), nullable=False),
        sa.Column("server", sa.String(length=64), nullable=False),
        sa.Column("connection_id", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("policy_hash", sa.String(length=64), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint(
            "account",
            "server",
            "connection_id",
            "policy_hash",
            name="uq_live_approval_binding",
        ),
    )
    op.create_table(
        "live_approval_events",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column(
            "approval_id",
            sa.Integer(),
            sa.ForeignKey("live_approvals.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("action", sa.String(length=32), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False, server_default=""),
        sa.Column("actor", sa.String(length=128), nullable=False, server_default=""),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_table(
        "live_order_attempts",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("account", sa.String(length=64), nullable=False),
        sa.Column("server", sa.String(length=64), nullable=False),
        sa.Column("connection_id", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("policy_hash", sa.String(length=64), nullable=False),
        sa.Column("symbol", sa.String(length=128), nullable=False),
        sa.Column("strategy_id", sa.Integer(), nullable=False),
        sa.Column("volume", sa.Float(), nullable=False),
        sa.Column("decision", sa.String(length=16), nullable=False),
        sa.Column("code", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("message", sa.Text(), nullable=False, server_default=""),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )


def downgrade() -> None:
    op.drop_table("live_order_attempts")
    op.drop_table("live_approval_events")
    op.drop_table("live_approvals")