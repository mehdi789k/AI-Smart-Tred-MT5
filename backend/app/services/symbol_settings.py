"""Per-symbol execution settings with merge-safe partial updates (P7-T3).

Partial updates only touch supplied keys; the merged result is validated
before commit. Overnight sessions are explicit (end <= start is allowed only
when session_overnight is true), and order_type "both" requires a timeout.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Symbol, SymbolSettings
from app.models.base import utcnow

DEFAULT_WEEKDAYS = [0, 1, 2, 3, 4, 5]

DEFAULT_SETTINGS: dict[str, Any] = {
    "is_enabled": True,
    "fixed_volume": None,
    "risk_percent": None,
    "order_type": "market",
    "timeout_seconds": None,
    "break_even_trigger": None,
    "break_even_amount": None,
    "session_start": "00:00",
    "session_end": "00:00",
    "session_overnight": False,
    "weekdays": list(DEFAULT_WEEKDAYS),
    "max_hold_seconds": None,
    "allow_short": True,
    "contract_size": 1.0,
    "volume_min": 0.01,
    "volume_max": 100.0,
    "volume_step": 0.01,
}


class SymbolSettingsError(ValueError):
    pass


class SymbolNotFoundError(KeyError):
    pass


def _parse_hm(value: str) -> tuple[int, int]:
    try:
        hours_text, minutes_text = value.split(":")
        hours, minutes = int(hours_text), int(minutes_text)
    except (ValueError, AttributeError):
        raise SymbolSettingsError(
            f"invalid time {value!r}; expected HH:MM"
        ) from None
    if not (0 <= hours < 24 and 0 <= minutes < 60):
        raise SymbolSettingsError(f"invalid time {value!r}; expected HH:MM")
    return hours, minutes


def validate_settings(values: dict[str, Any]) -> None:
    order_type = values.get("order_type", "market")
    if order_type not in {"market", "limit", "both"}:
        raise SymbolSettingsError("order_type must be market, limit or both")
    if order_type == "both" and not values.get("timeout_seconds"):
        raise SymbolSettingsError("order_type 'both' requires timeout_seconds > 0")

    start = _parse_hm(values.get("session_start", "00:00"))
    end = _parse_hm(values.get("session_end", "00:00"))
    overnight = bool(values.get("session_overnight", False))
    if end <= start and not overnight:
        raise SymbolSettingsError(
            "session end must be after start unless session_overnight is true"
        )

    weekdays = values.get("weekdays") or list(DEFAULT_WEEKDAYS)
    if any(not isinstance(day, int) or day < 0 or day > 6 for day in weekdays):
        raise SymbolSettingsError("weekdays must be integers between 0 and 6")
    if len(set(weekdays)) != len(weekdays):
        raise SymbolSettingsError("weekdays must not contain duplicates")

    volume_min = float(values.get("volume_min", 0.01))
    volume_max = float(values.get("volume_max", 100.0))
    volume_step = float(values.get("volume_step", 0.01))
    if volume_min <= 0 or volume_max < volume_min or volume_step <= 0:
        raise SymbolSettingsError("volume limits/step are invalid")

    contract_size = float(values.get("contract_size", 1.0))
    if contract_size <= 0:
        raise SymbolSettingsError("contract_size must be positive")

    fixed_volume = values.get("fixed_volume")
    if fixed_volume is not None and float(fixed_volume) <= 0:
        raise SymbolSettingsError("fixed_volume must be positive")
    risk_percent = values.get("risk_percent")
    if risk_percent is not None and not (0 < float(risk_percent) <= 100):
        raise SymbolSettingsError("risk_percent must be between 0 and 100")

    max_hold = values.get("max_hold_seconds")
    if max_hold is not None and int(max_hold) <= 0:
        raise SymbolSettingsError("max_hold_seconds must be positive")


def _values_for_symbol(db: Session, symbol: str) -> dict[str, Any] | None:
    row = db.scalar(
        select(SymbolSettings)
        .join(Symbol, Symbol.id == SymbolSettings.symbol_id)
        .where(Symbol.mt5_symbol == symbol)
    )
    if row is None:
        return None
    return {
        "is_enabled": row.is_enabled,
        "fixed_volume": row.fixed_volume,
        "risk_percent": row.risk_percent,
        "order_type": row.order_type,
        "timeout_seconds": row.timeout_seconds,
        "break_even_trigger": row.break_even_trigger,
        "break_even_amount": row.break_even_amount,
        "session_start": row.session_start,
        "session_end": row.session_end,
        "session_overnight": row.session_overnight,
        "weekdays": list(row.weekdays),
        "max_hold_seconds": row.max_hold_seconds,
        "allow_short": row.allow_short,
        "contract_size": row.contract_size,
        "volume_min": row.volume_min,
        "volume_max": row.volume_max,
        "volume_step": row.volume_step,
    }


def _get_symbol(db: Session, symbol: str) -> Symbol:
    row = db.scalar(select(Symbol).where(Symbol.mt5_symbol == symbol))
    if row is None:
        raise SymbolNotFoundError(symbol)
    return row


def _settings_row(db: Session, symbol_id: int) -> SymbolSettings:
    row = db.scalar(
        select(SymbolSettings).where(SymbolSettings.symbol_id == symbol_id)
    )
    if row is None:
        row = SymbolSettings(symbol_id=symbol_id, **DEFAULT_SETTINGS)
        db.add(row)
        db.flush()
    return row


def _out(symbol: str, values: dict[str, Any]) -> dict[str, Any]:
    return {"symbol": symbol, **values}


def patch_settings(
    db: Session, symbol: str, changes: dict[str, Any]
) -> dict[str, Any]:
    symbol_row = _get_symbol(db, symbol)
    row = _settings_row(db, symbol_row.id)
    current = _values_for_symbol(db, symbol) or dict(DEFAULT_SETTINGS)
    merged = {**current, **changes}
    validate_settings(merged)
    for key, value in merged.items():
        setattr(row, key, value)
    row.updated_at = utcnow()
    db.commit()
    db.refresh(row)
    return _out(symbol, merged)


def replace_settings(
    db: Session, symbol: str, values: dict[str, Any]
) -> dict[str, Any]:
    symbol_row = _get_symbol(db, symbol)
    row = _settings_row(db, symbol_row.id)
    merged = {**DEFAULT_SETTINGS, **values}
    validate_settings(merged)
    for key, value in merged.items():
        setattr(row, key, value)
    row.updated_at = utcnow()
    db.commit()
    db.refresh(row)
    return _out(symbol, merged)


def get_settings(db: Session, symbol: str) -> dict[str, Any] | None:
    values = _values_for_symbol(db, symbol)
    if values is None:
        return None
    return _out(symbol, values)


def ensure_utc_now() -> datetime:
    return datetime.now(UTC)