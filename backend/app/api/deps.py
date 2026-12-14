from __future__ import annotations

from app.adapters.fake_mt5 import FakeMT5
from app.adapters.mt5_client import MT5Client


def get_mt5_client() -> MT5Client:
    """Default in-process client for P1; replace with MT5Real in the worker/runtime."""
    return FakeMT5()