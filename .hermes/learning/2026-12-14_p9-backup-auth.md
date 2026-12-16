# Lesson: backup/restore auth (P9-T6)

- date: 2026-12-14
- task: P9-T6 — backup auth
- outcome: success
- evidence: `pytest backend/tests/test_backup_api.py -q` -> 4 passed؛ full suite -> 183 passed؛ commit `TBD`.
- root_cause: not_applicable
- lesson: TestClient auth fixtures should override `get_db` with an isolated SQLite engine and log in inside the fixture; filesystem settings can stay monkeypatched independently. Add a 401 test for every method/endpoint, not just the write path.
- action: final verification/report or real MT5/Postgres integration. No live trading.
- status: applied
- review: self/2026-12-14

## جزئیات

- چه اتفاق افتاد: routes/backup.py (current_user) + test_backup_api.py (fixture ورود + تست 401) + build/full.
- چرا: گام بعد سخت‌سازی مسیرهای staging backup/restore.
- بررسی نشده/ناتیفای: restore production و integration MT5/Postgres (not verified). بعدی/ناتیفای.
- commit: `TBD`.
