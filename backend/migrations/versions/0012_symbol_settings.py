"""Revision 0012: per-symbol execution settings (P7-T3)."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0012_symbol_settings"
down_revision = "0011_risk_reset"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "symbol_settings",
        sa.Column("order_type", sa.String(length=16), nullable=False, server_default="market"),
    )
    op.add_column("symbol_settings", sa.Column("timeout_seconds", sa.Integer(), nullable=True))
    op.add_column("symbol_settings", sa.Column("break_even_trigger", sa.Float(), nullable=True))
    op.add_column("symbol_settings", sa.Column("break_even_amount", sa.Float(), nullable=True))
    op.add_column(
        "symbol_settings",
        sa.Column("session_start", sa.String(length=5), nullable=False, server_default="00:00"),
    )
    op.add_column(
        "symbol_settings",
        sa.Column("session_end", sa.String(length=5), nullable=False, server_default="00:00"),
    )
    op.add_column(
        "symbol_settings",
        sa.Column("session_overnight", sa.Boolean(), nullable=False, server_default="0"),
    )
    op.add_column(
        "symbol_settings",
        sa.Column(
            "weekdays",
            sa.JSON(),
            nullable=False,
            server_default="[0,1,2,3,4,5]",
        ),
    )
    op.add_column("symbol_settings", sa.Column("max_hold_seconds", sa.Integer(), nullable=True))
    op.add_column(
        "symbol_settings",
        sa.Column("allow_short", sa.Boolean(), nullable=False, server_default="1"),
    )
    op.add_column(
        "symbol_settings",
        sa.Column("contract_size", sa.Float(), nullable=False, server_default="1"),
    )
    op.add_column(
        "symbol_settings",
        sa.Column("volume_min", sa.Float(), nullable=False, server_default="0.01"),
    )
    op.add_column(
        "symbol_settings",
        sa.Column("volume_max", sa.Float(), nullable=False, server_default="100"),
    )
    op.add_column(
        "symbol_settings",
        sa.Column("volume_step", sa.Float(), nullable=False, server_default="0.01"),
    )


def downgrade() -> None:
    for column in (
        "volume_step",
        "volume_max",
        "volume_min",
        "contract_size",
        "allow_short",
        "max_hold_seconds",
        "weekdays",
        "session_overnight",
        "session_end",
        "session_start",
        "break_even_amount",
        "break_even_trigger",
        "timeout_seconds",
        "order_type",
    ):
        op.drop_column("symbol_settings", column)