"""Reproduce the recorded XAUUSD_l H1 sync failure (data_sync_state.error).

Recorded error on 2026-12-16:
  'data coverage failed for XAUUSD_l H1: coverage missing:
   first=2026-12-15T06:00:00+00:00, last=2026-12-16T05:00:00+00:00'

The requested worker window for H1 is [now-1d, now]. With now=2026-12-16T05:30Z
the window is 2026-12-15T05:30Z .. 2026-12-16T05:30Z. The broker returned the
first bar at 06:00 (one hour after the window start) — i.e. the first closed
bar BEFORE 06:00 was simply not available from copy_rates_range for that day
(the H1 day grid starts at 06:00 server-adjacent time), and the current retry
(expand one bar per side) still cannot produce a bar at 05:30.

Invariants under test:
1. A start-edge gap of at most one bar is acceptable when the series is
   contiguous and reaches the window end (the 06:00 vs 05:30 case).
2. A larger start gap (a real hole in history) or a hole in the middle must
   fail loudly and must NOT advance the watermark.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from app.adapters.mt5_client import Rate
from app.services.ingest import IngestError, fetch_rates

OFFSET = 12_600  # 3.5h; matches runtime default


def _h1_rate(utc_dt: datetime, close: float) -> Rate:
    server = utc_dt + timedelta(seconds=OFFSET)
    return Rate(
        time=server.replace(tzinfo=None),
        open=close - 0.5,
        high=close + 1.0,
        low=close - 1.0,
        close=close,
        tick_volume=100,
    )


class LateFirstBarClient:
    """Broker returns no bar before (start + one hour) on every call."""

    def __init__(self, rates: list[Rate]) -> None:
        self.rates = rates
        self.calls = 0

    def copy_rates_range(self, symbol, timeframe, start, end):
        self.calls += 1
        # The data itself starts at 06:00 UTC (the broker H1 day grid), so the
        # window simply begins one bar late; no extra hour filter here.
        return [r for r in self.rates if r.time >= start and r.time <= end]


def test_edge_start_gap_with_end_reached_is_accepted() -> None:
    # Window 2026-12-15T05:30Z .. 2026-12-16T05:30Z; broker grid starts at
    # 06:00 so the first returned bar is 06:00 (05:30-06:00 partial start).
    # Series is contiguous up to 05:00 on 12-16 and end - 1 bar <= 05:00.
    rates = [
        _h1_rate(datetime(2026, 12, 15, 6, tzinfo=UTC) + timedelta(hours=h), 2600.0 + h)
        for h in range(24)  # 06:00 12-15 .. 05:00 12-16
    ]
    client = LateFirstBarClient(rates)
    got = fetch_rates(
        client,
        "XAUUSD_l",
        "H1",
        datetime(2026, 12, 15, 5, 30, tzinfo=UTC),
        datetime(2026, 12, 16, 5, 30, tzinfo=UTC),
        offset_seconds=OFFSET,
    )
    assert got[0].time == datetime(2026, 12, 15, 6, tzinfo=UTC)
    assert got[-1].time == datetime(2026, 12, 16, 5, tzinfo=UTC)
    assert len(got) == 24


def test_large_start_gap_is_rejected() -> None:
    # Broker starts 15:00 UTC while the window starts 05:30 UTC: a real 9.5h
    # hole at the start, not a one-bar day-grid edge. Must fail loudly.
    rates = [
        _h1_rate(datetime(2026, 12, 15, 15, tzinfo=UTC) + timedelta(hours=h), 2600.0 + h)
        for h in range(15)  # 15:00 .. 05:00 next day
    ]
    with pytest.raises(IngestError, match="data coverage failed"):
        fetch_rates(
            LateFirstBarClient(rates),
            "XAUUSD_l",
            "H1",
            datetime(2026, 12, 15, 5, 30, tzinfo=UTC),
            datetime(2026, 12, 16, 5, 30, tzinfo=UTC),
            offset_seconds=OFFSET,
        )


def test_middle_hole_is_rejected() -> None:
    # Missing 09:00 and 10:00 UTC bars leave a 3-hour hole (two missing bars):
    # that is a real outage, not a single skipped print, and must fail loudly.
    rates = [
        _h1_rate(datetime(2026, 12, 15, 6, tzinfo=UTC) + timedelta(hours=h), 2600.0 + h)
        for h in range(24)
        if h not in (3, 4)  # 09:00 and 10:00 UTC on 12-15
    ]
    with pytest.raises(IngestError, match="data coverage failed"):
        fetch_rates(
            LateFirstBarClient(rates),
            "XAUUSD_l",
            "H1",
            datetime(2026, 12, 15, 5, 30, tzinfo=UTC),
            datetime(2026, 12, 16, 5, 30, tzinfo=UTC),
            offset_seconds=OFFSET,
        )


def test_single_middle_bar_gap_is_accepted() -> None:
    # Brokers routinely omit one hourly bar (real MT5 XAUUSD_l H1 lost the
    # 03:30 server bar). One missing bar is tolerated and logged; two or more
    # still fail. Expect 23 bars spanning the window.
    rates = [
        _h1_rate(datetime(2026, 12, 15, 6, tzinfo=UTC) + timedelta(hours=h), 2600.0 + h)
        for h in range(24)
        if h != 3  # 09:00 UTC missing on 12-15
    ]
    got = fetch_rates(
        LateFirstBarClient(rates),
        "XAUUSD_l",
        "H1",
        datetime(2026, 12, 15, 5, 30, tzinfo=UTC),
        datetime(2026, 12, 16, 5, 30, tzinfo=UTC),
        offset_seconds=OFFSET,
    )
    assert len(got) == 23
    assert got[0].time == datetime(2026, 12, 15, 6, tzinfo=UTC)
    assert got[-1].time == datetime(2026, 12, 16, 5, tzinfo=UTC)
