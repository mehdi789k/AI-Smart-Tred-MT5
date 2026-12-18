from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class KillSwitchState(Base):
    __tablename__ = "kill_switch_state"

    id: Mapped[int] = mapped_column(primary_key=True)
    active: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False, default="")
    actor: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class OrderReconciliation(Base):
    __tablename__ = "order_reconciliations"

    id: Mapped[int] = mapped_column(primary_key=True)
    paper_order_id: Mapped[int | None] = mapped_column(
        ForeignKey("paper_orders.id", ondelete="SET NULL"), index=True, nullable=True
    )
    live_order_id: Mapped[int | None] = mapped_column(
        ForeignKey("live_orders.id", ondelete="SET NULL"), index=True, nullable=True
    )
    broker_ref: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    symbol: Mapped[str] = mapped_column(String(128), nullable=False)
    strategy_id: Mapped[int] = mapped_column(Integer, nullable=False)
    state: Mapped[str] = mapped_column(String(16), nullable=False, default="unknown")
    broker_ticket: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    deal_id: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    message: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
