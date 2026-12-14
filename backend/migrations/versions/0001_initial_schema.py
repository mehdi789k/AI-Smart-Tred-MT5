"""initial schema: symbols, symbol_settings, bars, data_sync_state

Revision ID: 0001
Revises:
Create Date: 2026-12-14

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "symbols",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("mt5_symbol", sa.String(length=128), nullable=False),
        sa.Column("display_name", sa.String(length=128), nullable=True),
        sa.Column("is_tradeable", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("is_whitelist", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("mt5_symbol", name="uq_symbols_mt5_symbol"),
    )

    op.create_table(
        "symbol_settings",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("symbol_id", sa.Integer(), nullable=False),
        sa.Column("is_enabled", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("fixed_volume", sa.Float(), nullable=True),
        sa.Column("risk_percent", sa.Float(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(
            ["symbol_id"],
            ["symbols.id"],
            name="fk_symbol_settings_symbol_id_symbols",
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint("symbol_id", name="uq_symbol_settings_symbol_id"),
    )

    op.create_table(
        "bars",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("symbol_id", sa.Integer(), nullable=False),
        sa.Column("timeframe", sa.String(length=8), nullable=False),
        sa.Column("utc_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("open", sa.Float(), nullable=False),
        sa.Column("high", sa.Float(), nullable=False),
        sa.Column("low", sa.Float(), nullable=False),
        sa.Column("close", sa.Float(), nullable=False),
        sa.Column("volume", sa.Float(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(
            ["symbol_id"],
            ["symbols.id"],
            name="fk_bars_symbol_id_symbols",
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint(
            "symbol_id", "timeframe", "utc_time", name="uq_bar_symbol_tf_time"
        ),
    )

    op.create_table(
        "data_sync_state",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("symbol_id", sa.Integer(), nullable=False),
        sa.Column("timeframe", sa.String(length=8), nullable=False),
        sa.Column("last_utc", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_success_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("bars_fetched", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("status", sa.String(length=32), server_default=sa.text("'idle'"), nullable=False),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(
            ["symbol_id"],
            ["symbols.id"],
            name="fk_data_sync_state_symbol_id_symbols",
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint(
            "symbol_id", "timeframe", name="uq_data_sync_state_symbol_tf"
        ),
    )


def downgrade() -> None:
    op.drop_table("data_sync_state")
    op.drop_table("bars")
    op.drop_table("symbol_settings")
    op.drop_table("symbols")