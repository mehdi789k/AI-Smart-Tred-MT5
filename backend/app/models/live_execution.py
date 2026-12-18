"""Live/demo order and trade persistence (Phase 2).

Paper keeps its tables; live rows are separate so metrics can never be mixed.
The service writes an intent before the broker call, then binds the real
ticket/deal or records an ambiguous outcome. Reconciliation rows carry either
``paper_order_id`` or ``live_order_id``.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class LiveOrder(Base):
    __tablename__ = "live_orders"

    id: Mapped[int] = mapped_column(primary_key=True)
    strategy_id: Mapped[int] = mapped_column(ForeignKey("strategies.id"), nullable=False)
    symbol: Mapped[str] = mapped_column(String(128), nullable=False)
    side: Mapped[str] = mapped_column(String(8), nullable=False)
    order_type: Mapped[str] = mapped_column(String(16), nullable=False)
    volume_requested: Mapped[float] = mapped_column()
    volume_filled: Mapped[float | None] = mapped_column(nullable=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    request_price: Mapped[float] = mapped_column()
    limit_price: Mapped[float | None] = mapped_column(nullable=True)
    stop_loss: Mapped[float | None] = mapped_column(nullable=True)
    take_profit: Mapped[float | None] = mapped_column(nullable=True)
    magic: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    comment: Mapped[str] = mapped_column(Text, nullable=False, default="")
    broker_ticket: Mapped[str | None] = mapped_column(String(64), nullable=True, unique=True)
    deal_id: Mapped[str | None] = mapped_column(String(64), nullable=True, unique=True)
    approval_id: Mapped[int | None] = mapped_column(
        ForeignKey("live_approvals.id", ondelete="SET NULL"), nullable=True, index=True
    )
    connection_id: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    policy_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    request_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    filled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reject_code: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    reject_reason: Mapped[str] = mapped_column(Text, nullable=False, default="")
    last_error: Mapped[str] = mapped_column(Text, nullable=False, default="")


class LiveTrade(Base):
    __tablename__ = "live_trades"

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(
        ForeignKey("live_orders.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    strategy_id: Mapped[int] = mapped_column(ForeignKey("strategies.id"), nullable=False)
    symbol: Mapped[str] = mapped_column(String(128), nullable=False)
    side: Mapped[str] = mapped_column(String(8), nullable=False)
    volume: Mapped[float] = mapped_column()
    entry_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    entry_price: Mapped[float] = mapped_column()
    stop_loss: Mapped[float | None] = mapped_column(nullable=True)
    take_profit: Mapped[float | None] = mapped_column(nullable=True)
    max_hold_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    contract_size: Mapped[float] = mapped_column(default=1.0, nullable=False)
    broker_ticket: Mapped[str | None] = mapped_column(String(64), nullable=True)
    deal_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    magic: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    position_ticket: Mapped[str | None] = mapped_column(String(64), nullable=True)
    exit_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    exit_price: Mapped[float | None] = mapped_column(nullable=True)
    bars_held: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    gross_pnl: Mapped[float] = mapped_column(default=0.0, nullable=False)
    costs: Mapped[float] = mapped_column(default=0.0, nullable=False)
    net_pnl: Mapped[float] = mapped_column(default=0.0, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="open")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
