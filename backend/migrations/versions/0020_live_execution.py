"""Revision 0020: live execution orders/trades and reconciliation link."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0020_live_execution"
down_revision = "0019_api_errors"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "live_orders",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("strategy_id", sa.Integer(), sa.ForeignKey("strategies.id"), nullable=False),
        sa.Column("symbol", sa.String(length=128), nullable=False),
        sa.Column("side", sa.String(length=8), nullable=False),
        sa.Column("order_type", sa.String(length=16), nullable=False),
        sa.Column("volume_requested", sa.Float(), nullable=False),
        sa.Column("volume_filled", sa.Float(), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("request_price", sa.Float(), nullable=False),
        sa.Column("limit_price", sa.Float(), nullable=True),
        sa.Column("stop_loss", sa.Float(), nullable=True),
        sa.Column("take_profit", sa.Float(), nullable=True),
        sa.Column("magic", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("comment", sa.Text(), nullable=False, server_default=""),
        sa.Column("broker_ticket", sa.String(length=64), nullable=True),
        sa.Column("deal_id", sa.String(length=64), nullable=True),
        sa.Column(
            "approval_id",
            sa.Integer(),
            sa.ForeignKey("live_approvals.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("connection_id", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("policy_hash", sa.String(length=64), nullable=False),
        sa.Column("request_id", sa.String(length=64), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("filled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reject_code", sa.String(length=32), nullable=False, server_default=""),
        sa.Column("reject_reason", sa.Text(), nullable=False, server_default=""),
        sa.Column("last_error", sa.Text(), nullable=False, server_default=""),
        sa.UniqueConstraint("request_id", name="uq_live_orders_request_id"),
        sa.UniqueConstraint("broker_ticket", name="uq_live_orders_broker_ticket"),
        sa.UniqueConstraint("deal_id", name="uq_live_orders_deal_id"),
    )
    op.create_table(
        "live_trades",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column(
            "order_id",
            sa.Integer(),
            sa.ForeignKey("live_orders.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("strategy_id", sa.Integer(), sa.ForeignKey("strategies.id"), nullable=False),
        sa.Column("symbol", sa.String(length=128), nullable=False),
        sa.Column("side", sa.String(length=8), nullable=False),
        sa.Column("volume", sa.Float(), nullable=False),
        sa.Column("entry_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("entry_price", sa.Float(), nullable=False),
        sa.Column("stop_loss", sa.Float(), nullable=True),
        sa.Column("take_profit", sa.Float(), nullable=True),
        sa.Column("max_hold_seconds", sa.Integer(), nullable=True),
        sa.Column("contract_size", sa.Float(), nullable=False, server_default="1"),
        sa.Column("broker_ticket", sa.String(length=64), nullable=True),
        sa.Column("deal_id", sa.String(length=64), nullable=True),
        sa.Column("exit_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("exit_price", sa.Float(), nullable=True),
        sa.Column("bars_held", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("gross_pnl", sa.Float(), nullable=False, server_default="0"),
        sa.Column("costs", sa.Float(), nullable=False, server_default="0"),
        sa.Column("net_pnl", sa.Float(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="open"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint("order_id", name="uq_live_trades_order_id"),
    )
    with op.batch_alter_table("order_reconciliations") as batch_op:
        batch_op.add_column(sa.Column("live_order_id", sa.Integer(), nullable=True))
        batch_op.create_foreign_key(
            "fk_order_reconciliations_live_order",
            referent_table="live_orders",
            local_cols=["live_order_id"],
            remote_cols=["id"],
            ondelete="SET NULL",
        )
        batch_op.create_index("ix_order_reconciliations_live_order_id", ["live_order_id"])


def downgrade() -> None:
    with op.batch_alter_table("order_reconciliations") as batch_op:
        batch_op.drop_constraint("fk_order_reconciliations_live_order", type_="foreignkey")
        batch_op.drop_index("ix_order_reconciliations_live_order_id")
        batch_op.drop_column("live_order_id")
    op.drop_table("live_trades")
    op.drop_table("live_orders")
