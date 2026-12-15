from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, utcnow


class Decision(Base):
    __tablename__ = "decisions"
    __table_args__ = (
        UniqueConstraint(
            "strategy_id",
            "symbol",
            "timeframe",
            "bar_time",
            name="uq_decisions_strategy_bar",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    strategy_id: Mapped[int] = mapped_column(
        ForeignKey("strategies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    symbol: Mapped[str] = mapped_column(String(128), nullable=False)
    timeframe: Mapped[str] = mapped_column(String(16), nullable=False)
    bar_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    strategy_side: Mapped[str] = mapped_column(String(8), nullable=False)
    ml_side: Mapped[str | None] = mapped_column(String(8), nullable=True)
    ml_score: Mapped[float | None] = mapped_column(nullable=True)
    ml_confidence: Mapped[float | None] = mapped_column(nullable=True)
    ml_reason: Mapped[str] = mapped_column(Text, nullable=False, default="")
    ml_evaluated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    ml_filtered: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    model_id: Mapped[int | None] = mapped_column(ForeignKey("ml_models.id"), nullable=True)
    model_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )