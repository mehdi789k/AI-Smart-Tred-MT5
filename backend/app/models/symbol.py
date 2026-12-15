from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, utcnow

DEFAULT_WEEKDAYS = [0, 1, 2, 3, 4, 5]


class Symbol(Base):
    __tablename__ = "symbols"

    id: Mapped[int] = mapped_column(primary_key=True)
    mt5_symbol: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    display_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    is_tradeable: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_whitelist: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    settings: Mapped[SymbolSettings | None] = relationship(
        back_populates="symbol",
        cascade="all, delete-orphan",
        uselist=False,
    )


class SymbolSettings(Base):
    __tablename__ = "symbol_settings"

    id: Mapped[int] = mapped_column(primary_key=True)
    symbol_id: Mapped[int] = mapped_column(
        ForeignKey("symbols.id", ondelete="CASCADE"), unique=True, index=True, nullable=False
    )
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    fixed_volume: Mapped[float | None] = mapped_column(nullable=True)
    risk_percent: Mapped[float | None] = mapped_column(nullable=True)
    order_type: Mapped[str] = mapped_column(String(16), default="market", nullable=False)
    timeout_seconds: Mapped[int | None] = mapped_column(Integer(), nullable=True)
    break_even_trigger: Mapped[float | None] = mapped_column(Float(), nullable=True)
    break_even_amount: Mapped[float | None] = mapped_column(Float(), nullable=True)
    session_start: Mapped[str] = mapped_column(String(5), default="00:00", nullable=False)
    session_end: Mapped[str] = mapped_column(String(5), default="00:00", nullable=False)
    session_overnight: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    weekdays: Mapped[list[int]] = mapped_column(
        JSON, default=lambda: list(DEFAULT_WEEKDAYS), nullable=False
    )
    max_hold_seconds: Mapped[int | None] = mapped_column(Integer(), nullable=True)
    allow_short: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    contract_size: Mapped[float] = mapped_column(Float(), default=1.0, nullable=False)
    volume_min: Mapped[float] = mapped_column(Float(), default=0.01, nullable=False)
    volume_max: Mapped[float] = mapped_column(Float(), default=100.0, nullable=False)
    volume_step: Mapped[float] = mapped_column(Float(), default=0.01, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    symbol: Mapped[Symbol] = relationship(back_populates="settings")