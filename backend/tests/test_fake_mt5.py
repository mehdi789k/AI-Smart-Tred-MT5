from __future__ import annotations

from datetime import datetime

from app.adapters.fake_mt5 import FakeMT5


def test_fake_mt5_rates_account_positions_are_stable() -> None:
    client = FakeMT5()
    assert client.initialize() is True

    rates = client.copy_rates_range(
        "EURUSD",
        "M1",
        datetime(
            2026,
            1,
            1,
            0,
            0,
        ),
        datetime(
            2026,
            1,
            1,
            0,
            3,
        ),
    )
    assert [rate.time for rate in rates] == [
        datetime(
            2026,
            1,
            1,
            0,
            0,
        ),
        datetime(
            2026,
            1,
            1,
            0,
            1,
        ),
        datetime(
            2026,
            1,
            1,
            0,
            2,
        ),
    ]
    assert [rate.close for rate in rates] == [1.1005, 1.1015, 1.1020]
    assert rates[0].tick_volume == 12

    h1 = client.copy_rates_range(
        "EURUSD",
        "H1",
        datetime(
            2025,
            12,
            31,
            19,
            0,
        ),
        datetime(
            2025,
            12,
            31,
            22,
            0,
        ),
    )
    assert len(h1) == 2

    assert client.account_info() == client.account_info()
    assert client.symbol_info("EURUSD") is not None
    assert client.symbol_info("EURUSDX") is None
    assert len(client.positions_get("EURUSD")) == 1
    assert len(client.orders_get("EURUSD")) == 1
    client.shutdown()
