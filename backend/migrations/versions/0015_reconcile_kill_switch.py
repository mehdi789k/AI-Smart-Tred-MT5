"""Revision 0015: kill switch state and order reconciliation (P7-T6)."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0015_reconcile_kill_switch"
down_revision = "0014_live_approvals"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "kill_switch_state",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("reason", sa.Text(), nullable=False, server_default=""),
        sa.Column("actor", sa.String(length=128), nullable=False, server_default=""),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_table(
        "order_reconciliations",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column(
            "paper_order_id",
            sa.Integer(),
            sa.ForeignKey("paper_orders.id", ondelete="SET NULL"),
            nullable=True,
            index=True,
        ),
        sa.Column("broker_ref", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("symbol", sa.String(length=128), nullable=False),
        sa.Column("strategy_id", sa.Integer(), nullable=False),
        sa.Column(
            "state", sa.String(length=16), nullable=False, server_default="unknown"
        ),
        sa.Column("broker_ticket", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("deal_id", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("message", sa.Text(), nullable=False, server_default=""),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.add_column("paper_orders", sa.Column("broker_ticket", sa.String(length=64), nullable=True))
    op.add_column("paper_orders", sa.Column("deal_id", sa.String(length=64), nullable=True))
    op.add_column("paper_trades", sa.Column("broker_ticket", sa.String(length=64), nullable=True))
    op.add_column("paper_trades", sa.Column("deal_id", sa.String(length=64), nullable=True))


def downgrade() -> None:
    op.drop_column("paper_trades", "deal_id")
    op.drop_column("paper_trades", "broker_ticket")
    op.drop_column("paper_orders", "deal_id")
    op.drop_column("paper_orders", "broker_ticket")
    op.drop_table("order_reconciliations")
    op.drop_table("kill_switch_state")