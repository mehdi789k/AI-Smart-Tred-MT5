#!/usr/bin/env python3
"""Refresh tracked market data, repairing multi-bar gaps from tick history.

Read-only with respect to trading: it upserts bars and data-sync states, never
places orders.  Run it manually or let the paper worker do it each cycle
(``--sync``).  Exits nonzero when any tracked series could not be repaired.
"""

from __future__ import annotations

import argparse
import sys
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.adapters.factory import MT5UnavailableError, get_mt5_client  # noqa: E402
from app.core.db import SessionLocal  # noqa: E402
from app.services.data_repair import ensure_market_data  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--symbol", help="only this MT5 symbol")
    parser.add_argument("--timeframe", help="only this timeframe (M5, H1, ...)")
    parser.add_argument(
        "--lookback-days",
        type=int,
        default=30,
        help="maximum staleness/backfill window (default: 30)",
    )
    parser.add_argument(
        "--offset-seconds",
        type=int,
        default=12_600,
        help="server clock minus UTC (default: 12600 for UTC+03:30)",
    )
    args = parser.parse_args(argv)

    try:
        api = get_mt5_client()
    except MT5UnavailableError as exc:
        print(f"MT5 unavailable: {exc}")
        return 2

    now = datetime.now(UTC)
    with SessionLocal() as db:
        results = ensure_market_data(
            db,
            api,
            now=now,
            offset_seconds=args.offset_seconds,
            lookback_days=args.lookback_days,
            symbol=args.symbol,
            timeframe=args.timeframe,
        )

    if not results:
        print("No tracked symbol/timeframes needed a refresh.")
        return 0

    width = max(len(item.symbol) for item in results) + 2
    print(f"{'symbol':<{width}}{'tf':<6}{'status':<8}{'filled':>8}{'missing':>9}  last_utc / error")
    failures = 0
    for item in results:
        last = item.last_utc.isoformat() if item.last_utc else "-"
        print(
            f"{item.symbol:<{width}}{item.timeframe:<6}{item.status:<8}"
            f"{item.bars_filled:>8}{item.missing_bars:>9}  {last} {item.error or ''}"
        )
        failures += item.status != "ok"
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())