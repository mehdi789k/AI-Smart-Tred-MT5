"""Decision provenance with ML prediction (P5-T5).

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-14

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0009"
down_revision: str | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "decisions",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("strategy_id", sa.Integer(), nullable=False),
        sa.Column("symbol", sa.String(length=128), nullable=False),
        sa.Column("timeframe", sa.String(length=16), nullable=False),
        sa.Column("bar_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("strategy_side", sa.String(8), nullable=False),
        sa.Column("ml_side", sa.String(8), nullable=True),
        sa.Column("ml_score", sa.Float(), nullable=True),
        sa.Column("ml_confidence", sa.Float(), nullable=True),
        sa.Column("ml_reason", sa.Text(), nullable=False, server_default=""),
        sa.Column("ml_evaluated", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("ml_filtered", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("model_id", sa.Integer(), nullable=True),
        sa.Column("model_version", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["strategy_id"], ["strategies.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["model_id"], ["ml_models.id"], ondelete="SET NULL"),
        sa.UniqueConstraint(
            "strategy_id",
            "symbol",
            "timeframe",
            "bar_time",
            name="uq_decisions_strategy_bar",
        ),
    )
    op.create_index("ix_decisions_symbol_time", "decisions", ["symbol", "timeframe"])


def downgrade() -> None:
    op.drop_index("ix_decisions_symbol_time", table_name="decisions")
    op.drop_table("decisions")