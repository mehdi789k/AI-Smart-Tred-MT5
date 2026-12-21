"""Revision 0024: persist the last log-purge result for the meta endpoint."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0024_log_retention_state"
down_revision = "0023_risk_account_scope"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "log_retention_state",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("last_purged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_run_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_retention_days", sa.Integer(), nullable=True),
        sa.Column("last_max_rows", sa.Integer(), nullable=True),
        sa.Column("last_decisions_deleted", sa.Integer(), nullable=True),
        sa.Column("last_execution_deleted", sa.Integer(), nullable=True),
    )


def downgrade() -> None:
    op.drop_table("log_retention_state")