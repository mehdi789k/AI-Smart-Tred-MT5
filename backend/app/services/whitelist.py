from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.adapters.mt5_client import MT5Client, SymbolInfo
from app.models.symbol import Symbol, SymbolSettings

# MT5 SYMBOL_TRADE_MODE: LONGONLY=1, SHORTONLY=2, CLOSEONLY=3, FULL=4.
_ALLOWED_TRADE_MODES = {1, 2, 4}


class WhitelistError(Exception):
    pass


class WhitelistValidationError(WhitelistError):
    pass


class SymbolNotFoundError(WhitelistError):
    pass


def _find(db: Session, symbol: str) -> Symbol | None:
    return db.scalar(
        select(Symbol).where(func.lower(Symbol.mt5_symbol) == symbol.strip().lower())
    )


def _is_tradeable(info: SymbolInfo) -> bool:
    return (
        info.trade_enabled
        and info.order_enabled
        and info.trade_mode in _ALLOWED_TRADE_MODES
    )


def _is_valid_specs(info: SymbolInfo) -> bool:
    if info.contract_size <= 0:
        return False
    if info.volume_step <= 0:
        return False
    if info.volume_min < 0:
        return False
    if info.volume_max > 0 and info.volume_min > info.volume_max:
        return False
    return True


def _validate(info: SymbolInfo) -> None:
    if not _is_tradeable(info):
        raise WhitelistValidationError(
            f"symbol {info.name!r} is not tradable/orderable or its trade mode is not allowed"
        )
    if not _is_valid_specs(info):
        raise WhitelistValidationError(
            f"symbol {info.name!r} has invalid contract size/volume settings"
        )


def add_symbol(db: Session, api: MT5Client, symbol: str) -> Symbol:
    name = symbol.strip()
    if not name:
        raise WhitelistValidationError("symbol is required")

    info = api.symbol_info(name)
    if info is None:
        raise WhitelistValidationError(f"symbol not found in MT5: {name!r}")
    _validate(info)

    existing = _find(db, name)
    if existing is None:
        existing = Symbol(
            mt5_symbol=info.name,
            display_name=info.description or info.name,
            is_tradeable=True,
            is_whitelist=True,
        )
        db.add(existing)
        db.flush()
        existing.settings = SymbolSettings(
            is_enabled=True,
            fixed_volume=None,
            risk_percent=None,
            contract_size=info.contract_size,
            volume_min=info.volume_min,
            volume_max=info.volume_max or 100.0,
            volume_step=info.volume_step,
        )
    else:
        existing.is_whitelist = True
        existing.is_tradeable = True
        existing.display_name = info.description or existing.display_name or existing.mt5_symbol
        if existing.settings is None:
            existing.settings = SymbolSettings(
                is_enabled=True,
                fixed_volume=None,
                risk_percent=None,
                contract_size=info.contract_size,
                volume_min=info.volume_min,
                volume_max=info.volume_max or 100.0,
                volume_step=info.volume_step,
            )
        else:
            existing.settings.contract_size = info.contract_size
            existing.settings.volume_min = info.volume_min
            existing.settings.volume_max = info.volume_max or existing.settings.volume_max
            existing.settings.volume_step = info.volume_step

    db.commit()
    db.refresh(existing)
    return existing


def remove_symbol(db: Session, symbol: str) -> None:
    existing = _find(db, symbol)
    if existing is None:
        raise SymbolNotFoundError(f"symbol not found: {symbol!r}")
    db.delete(existing)
    db.commit()


def list_symbols(db: Session, whitelist_only: bool = False) -> list[Symbol]:
    stmt = select(Symbol).order_by(Symbol.mt5_symbol)
    if whitelist_only:
        stmt = stmt.where(Symbol.is_whitelist.is_(True))
    return list(db.scalars(stmt).all())