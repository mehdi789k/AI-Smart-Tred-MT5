"""Fail-closed MT5 client selection with a process-wide client.

The real terminal should be owned by one process (worker/API) and initialized
once. FakeMT5 is available only for explicit local development/test use.
"""

from __future__ import annotations

import threading

from app.adapters.fake_mt5 import FakeMT5
from app.adapters.mt5_client import MT5Client
from app.adapters.mt5_real import MT5Real
from app.core.config import get_settings

_client: MT5Client | None = None
_lock = threading.Lock()


class MT5UnavailableError(RuntimeError):
    """Raised when the real MT5 terminal/account cannot be started."""


def _build_client() -> MT5Client:
    settings = get_settings()
    if settings.allow_fake_mt5 and settings.environment in {"dev", "test"}:
        return FakeMT5()

    real = MT5Real()
    if not real.initialize():
        raise MT5UnavailableError(f"MT5 unavailable: {real.last_error()}")
    return real


def get_mt5_client() -> MT5Client:
    global _client
    if _client is not None:
        return _client
    with _lock:
        if _client is None:
            _client = _build_client()
        return _client


def reset_mt5_client_for_tests() -> None:
    """Drop the cached client (tests only)."""
    global _client
    with _lock:
        _client = None