"""Revision 0019: API 5xx errors for operational status."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0019_api_errors"
down_revision = "0018_worker_runs"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "api_errors",
        sa.Column("id", sa.Integer, primary_key=True, nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("method", sa.String(length=16), nullable=False),
        sa.Column("path", sa.Text, nullable=False),
        sa.Column("status", sa.Integer, nullable=False),
        sa.Column("correlation_id", sa.String(length=64), nullable=True),
    )
    op.create_index("ix_api_errors_created_at", "api_errors", ["created_at"])


def downgrade() -> None:
    op.drop_index("ix_api_errors_created_at", table_name="api_errors")
    op.drop_table("api_errors")