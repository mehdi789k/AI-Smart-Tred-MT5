from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, DateTime, Float, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, utcnow


class ScoreSnapshot(Base):
    __tablename__ = "score_snapshots"

    id: Mapped[int] = mapped_column(primary_key=True)
    strategy_id: Mapped[int | None] = mapped_column(ForeignKey("strategies.id"), nullable=True)
    backtest_run_id: Mapped[int | None] = mapped_column(
        ForeignKey("backtest_runs.id"), nullable=True
    )
    model_id: Mapped[int | None] = mapped_column(ForeignKey("ml_models.id"), nullable=True)
    symbol: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    timeframe: Mapped[str] = mapped_column(String(16), nullable=False)
    strategy_score: Mapped[float] = mapped_column(Float, nullable=False)
    ml_score: Mapped[float] = mapped_column(Float, nullable=False)
    score_total: Mapped[float] = mapped_column(Float, nullable=False)
    components: Mapped[dict[str, float]] = mapped_column(JSON, nullable=False)
    weights: Mapped[dict[str, float]] = mapped_column(JSON, nullable=False)
    config: Mapped[dict[str, object]] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class ScoreWeightChange(Base):
    __tablename__ = "score_weight_changes"

    id: Mapped[int] = mapped_column(primary_key=True)
    strategy_total: Mapped[float] = mapped_column(Float, nullable=False)
    ml_total: Mapped[float] = mapped_column(Float, nullable=False)
    weights: Mapped[dict[str, float]] = mapped_column(JSON, nullable=False)
    previous_weights: Mapped[dict[str, float]] = mapped_column(JSON, nullable=False)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )