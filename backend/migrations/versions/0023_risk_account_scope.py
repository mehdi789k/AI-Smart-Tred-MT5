"""Revision 0023: scope risk state/events to account login/server."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0023_risk_account_scope"
down_revision = "0022_live_broker_snapshot"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # batch mode keeps SQLite (tests) and PostgreSQL compatible: the unique
    # constraint cannot be dropped with a plain ALTER on SQLite.
    with op.batch_alter_table("risk_state") as batch_op:
        batch_op.add_column(
            sa.Column(
                "account_login", sa.String(length=32), nullable=False, server_default="legacy"
            )
        )
        batch_op.add_column(
            sa.Column(
                "account_server", sa.String(length=64), nullable=False, server_default="legacy"
            )
        )
        batch_op.drop_constraint("uq_risk_state_strategy_day", type_="unique")
        batch_op.create_unique_constraint(
            "uq_risk_state_strategy_account_day",
            ["strategy_id", "account_login", "account_server", "day_key"],
        )
    with op.batch_alter_table("risk_events") as batch_op:
        batch_op.add_column(
            sa.Column(
                "account_login", sa.String(length=32), nullable=False, server_default="legacy"
            )
        )
        batch_op.add_column(
            sa.Column(
                "account_server", sa.String(length=64), nullable=False, server_default="legacy"
            )
        )


def downgrade() -> None:
    with op.batch_alter_table("risk_events") as batch_op:
        batch_op.drop_column("account_server")
        batch_op.drop_column("account_login")
    with op.batch_alter_table("risk_state") as batch_op:
        batch_op.drop_constraint("uq_risk_state_strategy_account_day", type_="unique")
        batch_op.create_unique_constraint("uq_risk_state_strategy_day", ["strategy_id", "day_key"])
        batch_op.drop_column("account_server")
        batch_op.drop_column("account_login")
