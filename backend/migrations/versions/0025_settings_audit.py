"""Revision 0025: append-only audit trail for symbol settings/whitelist."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0025_settings_audit"
down_revision = "0024_log_retention_state"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "settings_audit",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("symbol", sa.String(length=128), nullable=False),
        sa.Column("actor_id", sa.Integer(), nullable=True),
        sa.Column("actor_username", sa.String(length=128), nullable=True),
        sa.Column("changes", sa.JSON(), nullable=True),
        sa.Column("detail", sa.Text(), nullable=True),
    )
    op.create_index(
        "ix_settings_audit_created_at",
        "settings_audit",
        ["created_at"],
    )
    op.create_index("ix_settings_audit_action", "settings_audit", ["action"])
    op.create_index("ix_settings_audit_symbol", "settings_audit", ["symbol"])


def downgrade() -> None:
    op.drop_index("ix_settings_audit_symbol", table_name="settings_audit")
    op.drop_index("ix_settings_audit_action", table_name="settings_audit")
    op.drop_index("ix_settings_audit_created_at", table_name="settings_audit")
    op.drop_table("settings_audit")