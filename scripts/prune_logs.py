"""Manually prune decision/execution logs by the retention policy.

Dry run is the default; --yes is required to commit. This never runs as a
background job, so enabling retention does not silently delete history.
"""

from __future__ import annotations

import argparse
import json

from app.core.config import get_settings
from app.core.db import SessionLocal
from app.services.logs_retention import prune_logs


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--retention-days", type=int, default=None)
    parser.add_argument("--max-rows", type=int, default=None)
    parser.add_argument(
        "--yes",
        action="store_true",
        help="commit the purge; without it the run is a dry run",
    )
    args = parser.parse_args(argv)
    settings = get_settings()
    retention_days = (
        args.retention_days
        if args.retention_days is not None
        else settings.log_retention_days
    )
    max_rows = (
        args.max_rows if args.max_rows is not None else settings.log_max_rows
    )
    if retention_days < 0:
        parser.error("--retention-days must be >= 0")
    if max_rows <= 0:
        parser.error("--max-rows must be > 0")

    with SessionLocal() as db:
        result = prune_logs(
            db,
            retention_days=retention_days,
            max_rows=max_rows,
            commit=args.yes,
            dry_run=not args.yes,
        )
        print(
            json.dumps(
                {
                    "dry_run": not args.yes,
                    "retention_days": retention_days,
                    "max_rows_per_table": max_rows,
                    "cutoff": result.cutoff.isoformat(),
                    "decisions_deleted": result.decisions_deleted,
                    "execution_deleted": result.execution_deleted,
                    "decisions_remaining": result.decisions_remaining,
                    "execution_remaining": result.execution_remaining,
                },
                ensure_ascii=False,
                default=str,
                indent=2,
            )
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())