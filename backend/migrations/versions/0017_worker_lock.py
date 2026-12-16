"""Revision 0017: single-runner paper worker lock."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0017_worker_lock"
down_revision = "0016_auth"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "worker_locks",
        sa.Column("lock_key", sa.String(length=64), primary_key=True, nullable=False),
        sa.Column("owner", sa.String(length=128), nullable=False),
        sa.Column(
            "acquired_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("worker_locks")