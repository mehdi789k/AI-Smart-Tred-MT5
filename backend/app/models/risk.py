from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import JSON, ForeignKey, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class RiskState(Base):
    __tablename__ = "risk_state"

    id: Mapped[int] = mapped_column(primary_key=True)
    strategy_id: Mapped[int] = mapped_column(
        ForeignKey("strategies.id", ondelete="CASCADE"), index=True
    )
    account_login: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    account_server: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    day_key: Mapped[str] = mapped_column(String(32), nullable=False)
    day_start_equity: Mapped[float] = mapped_column(nullable=False)
    daily_peak_equity: Mapped[float] = mapped_column(nullable=False)
    total_peak_equity: Mapped[float] = mapped_column(nullable=False)
    reset_count: Mapped[int] = mapped_column(default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        server_default=func.now(), onupdate=func.now(), nullable=False
    )

    __table_args__ = (
        UniqueConstraint(
            "strategy_id",
            "account_login",
            "account_server",
            "day_key",
            name="uq_risk_state_strategy_account_day",
        ),
    )


class RiskEvent(Base):
    __tablename__ = "risk_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    strategy_id: Mapped[int] = mapped_column(
        ForeignKey("strategies.id", ondelete="CASCADE"), index=True
    )
    account_login: Mapped[str] = mapped_column(
        String(32), nullable=False, server_default="", index=True
    )
    account_server: Mapped[str] = mapped_column(
        String(64), nullable=False, server_default="", index=True
    )
    event_type: Mapped[str] = mapped_column(String(32), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False, default="")
    actor: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    day_key: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    before_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    after_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now(), nullable=False)
