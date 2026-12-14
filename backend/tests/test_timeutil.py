from __future__ import annotations

from datetime import UTC, datetime

from app.core.timeutil import calibrate_offset, server_to_utc, utc_to_server


def test_server_utc_roundtrip_and_calibration() -> None:
    offset = 7200  # UTC+2
    server = datetime(2026, 1, 1, 4, 0)
    utc = server_to_utc(server, offset)
    assert utc == datetime(2026, 1, 1, 2, 0, tzinfo=UTC)
    assert utc_to_server(utc, offset) == server
    assert calibrate_offset(server, utc) == offset


def test_negative_offset_roundtrip() -> None:
    offset = -18000  # UTC-5
    utc = datetime(2026, 1, 1, 1, 0, tzinfo=UTC)
    server = utc_to_server(utc, offset)
    assert server == datetime(2025, 12, 31, 20, 0)
    assert server_to_utc(server, offset) == utc
