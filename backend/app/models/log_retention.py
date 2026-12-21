from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, Integer
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class LogRetentionState(Base):
    """Single-row bookkeeping for the manual/auto log purge policy."""

    __tablename__ = "log_retention_state"

    id: Mapped[int] = mapped_column(primary_key=True)
    last_purged_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_run_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_retention_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    last_max_rows: Mapped[int | None] = mapped_column(Integer, nullable=True)
    last_decisions_deleted: Mapped[int | None] = mapped_column(Integer, nullable=True)
    last_execution_deleted: Mapped[int | None] = mapped_column(Integer, nullable=True)