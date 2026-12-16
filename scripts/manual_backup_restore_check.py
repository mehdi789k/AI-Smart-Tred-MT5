"""Manual PostgreSQL backup/restore staging check (development only).

Creates a real pg_dump custom backup, restores it to a separate staging
database, compares a few table counts, and drops the staging database unless
--keep is given. It never restores over the source database.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from app.core.config import get_settings
from app.services.backup import (
    _drop_staging_database,
    create_database_backup,
    restore_postgres_staging,
)
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

KEY_TABLES = (
    "users",
    "strategies",
    "bars",
    "paper_orders",
    "paper_trades",
    "decisions",
    "risk_states",
    "data_sync_state",
    "worker_runs",
    "api_errors",
)


def _table_exists(engine, name: str) -> bool:
    with engine.connect() as conn:
        return bool(
            conn.execute(
                text("SELECT to_regclass(:name) IS NOT NULL"), {"name": f"public.{name}"}
            ).scalar()
        )


def _count(engine, name: str) -> int:
    with engine.connect() as conn:
        return int(conn.execute(text(f'SELECT count(*) FROM "{name}"')).scalar() or 0)


def _public_table_count(engine) -> int:
    with engine.connect() as conn:
        return int(
            conn.execute(
                text(
                    "SELECT count(*) FROM information_schema.tables "
                    "WHERE table_schema = 'public' AND table_type = 'BASE TABLE'"
                )
            ).scalar()
            or 0
        )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backup-dir", default="backups")
    parser.add_argument("--staging-db", default="ai_smart_trading_restore_t41")
    parser.add_argument("--keep", action="store_true", help="keep the staging database")
    args = parser.parse_args()

    settings = get_settings()
    if settings.environment == "production":
        print("refusing: environment=production; use a non-production environment")
        return 2

    backup_dir = Path(args.backup_dir)
    backup_dir.mkdir(parents=True, exist_ok=True)
    backup = create_database_backup(settings, backup_dir)
    print(
        json.dumps(
            {
                "backup_id": backup.id,
                "engine": backup.engine,
                "file": backup.file,
                "sha256": backup.sha256,
                "size_bytes": backup.size_bytes,
                "table_count": backup.table_count,
                "source_redacted": backup.source,
            },
            ensure_ascii=False,
            indent=2,
        )
    )

    restore_postgres_staging(
        backup_dir / backup.file,
        backup,
        staging_database=args.staging_db,
        source_url=settings.database_url,
    )

    source_engine = create_engine(settings.database_url)
    staging_engine = create_engine(
        make_url(settings.database_url).set(database=args.staging_db)
    )
    try:
        rows = []
        ok = _public_table_count(source_engine) == _public_table_count(staging_engine)
        for name in KEY_TABLES:
            if _table_exists(source_engine, name) and _table_exists(staging_engine, name):
                source_count = _count(source_engine, name)
                staging_count = _count(staging_engine, name)
                rows.append(
                    {
                        "table": name,
                        "source": source_count,
                        "staging": staging_count,
                        "ok": source_count == staging_count,
                    }
                )
                ok = ok and source_count == staging_count
        print(
            json.dumps(
                {
                    "staging_database": args.staging_db,
                    "public_table_count_source": _public_table_count(source_engine),
                    "public_table_count_staging": _public_table_count(staging_engine),
                    "tables": rows,
                    "ok": ok,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        if not ok:
            return 1
    finally:
        source_engine.dispose()
        staging_engine.dispose()

    if not args.keep:
        _drop_staging_database(settings.database_url, args.staging_db)
        print(f"dropped staging database {args.staging_db}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())