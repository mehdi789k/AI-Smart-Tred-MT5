from __future__ import annotations

from datetime import UTC, datetime

import pytest
from app.adapters.mt5_client import Rate
from app.services.ingest import IngestError, fetch_rates


def _rate(hour: int, minute: int, close: float) -> Rate:
    return Rate(
        time=datetime(2026, 1, 1, hour, minute),
        open=close - 0.01,
        high=close + 0.02,
        low=close - 0.02,
        close=close,
        tick_volume=10,
    )


def _rates() -> list[Rate]:
    return [_rate(2, 0, 1.1000), _rate(2, 1, 1.1010), _rate(2, 2, 1.1020)]


class ClockClient:
    def __init__(self, rates: list[Rate], drop_last_on_first: bool = False) -> None:
        self.rates = rates
        self.drop_last_on_first = drop_last_on_first
        self.calls = 0

    def copy_rates_range(
        self,
        symbol: str,
        timeframe: str,
        start: datetime,
        end: datetime,
    ) -> list[Rate]:
        self.calls += 1
        selected = [rate for rate in self.rates if start <= rate.time <= end]
        if self.drop_last_on_first and self.calls == 1:
            selected = selected[:-1]
        return selected


def test_fetch_rates_converts_server_time_to_utc() -> None:
    client = ClockClient(_rates())
    rates = fetch_rates(
        client,
        "EURUSD",
        "M1",
        datetime(2026, 1, 1, 0, 0, tzinfo=UTC),
        datetime(2026, 1, 1, 0, 3, tzinfo=UTC),
        offset_seconds=7200,
    )
    assert [rate.time for rate in rates] == [
        datetime(2026, 1, 1, 0, 0, tzinfo=UTC),
        datetime(2026, 1, 1, 0, 1, tzinfo=UTC),
        datetime(2026, 1, 1, 0, 2, tzinfo=UTC),
    ]
    assert [rate.close for rate in rates] == [1.1000, 1.1010, 1.1020]
    assert client.calls == 1


def test_fetch_rates_retries_with_one_bar_overlap() -> None:
    client = ClockClient(_rates(), drop_last_on_first=True)
    rates = fetch_rates(
        client,
        "EURUSD",
        "M1",
        datetime(2026, 1, 1, 0, 0, tzinfo=UTC),
        datetime(2026, 1, 1, 0, 3, tzinfo=UTC),
        offset_seconds=7200,
    )
    assert len(rates) == 3
    assert client.calls == 2


def test_fetch_rates_raises_when_coverage_still_missing() -> None:
    client = ClockClient(_rates()[:1])
    with pytest.raises(IngestError):
        fetch_rates(
            client,
            "EURUSD",
            "M1",
            datetime(2026, 1, 1, 0, 0, tzinfo=UTC),
            datetime(2026, 1, 1, 0, 3, tzinfo=UTC),
            offset_seconds=7200,
        )
    assert client.calls == 2
