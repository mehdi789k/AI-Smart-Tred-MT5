from __future__ import annotations

import os
from datetime import UTC, datetime

import pytest

pytest.importorskip("MetaTrader5")

from app.adapters.mt5_real import MT5Real


def test_real_adapter_is_inert_before_initialize() -> None:
    client = MT5Real()
    assert client.account_info() is None
    assert client.terminal_info() is None
    assert client.symbol_info("EURUSD") is None
    assert client.copy_rates_range(
        "EURUSD",
        "M1",
        datetime(2026, 1, 1, tzinfo=UTC),
        datetime(2026, 1, 2, tzinfo=UTC),
    ) == []
    assert client.orders_get() == []
    assert client.positions_get() == []
    client.shutdown()


@pytest.mark.integration
def test_real_mt5_integration() -> None:
    if not os.getenv("RUN_MT5_INTEGRATION"):
        pytest.skip("RUN_MT5_INTEGRATION=1 not set")

    client = MT5Real()
    try:
        if not client.initialize():
            pytest.skip(f"MT5 unavailable: {client.last_error()}")
        assert client.account_info() is not None
    finally:
        client.shutdown()