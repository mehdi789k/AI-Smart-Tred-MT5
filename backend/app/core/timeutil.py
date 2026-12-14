from __future__ import annotations

from datetime import UTC, datetime, timedelta


def _naive_server(value: datetime) -> datetime:
    # Server clock values are naive; if an aware value is passed, drop its tzinfo
    # and treat it as the server clock rather than silently converting it.
    return value.replace(tzinfo=None) if value.tzinfo is not None else value


def _naive_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value
    return value.astimezone(UTC).replace(tzinfo=None)


def server_to_utc(server_dt: datetime, offset_seconds: int) -> datetime:
    """Convert a naive server-clock datetime to aware UTC.

    ``offset_seconds`` is server clock minus UTC clock (e.g. UTC+2 -> 7200).
    """
    server_naive = _naive_server(server_dt)
    return (server_naive - timedelta(seconds=offset_seconds)).replace(tzinfo=UTC)


def utc_to_server(utc_dt: datetime, offset_seconds: int) -> datetime:
    """Convert an aware/naive UTC datetime to a naive server-clock datetime."""
    utc_naive = _naive_utc(utc_dt)
    return utc_naive + timedelta(seconds=offset_seconds)


def calibrate_offset(server_now: datetime, utc_now: datetime) -> int:
    """Return server clock minus UTC clock in seconds."""
    return int((_naive_server(server_now) - _naive_utc(utc_now)).total_seconds())
