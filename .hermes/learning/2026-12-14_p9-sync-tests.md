# Lesson: sync test isolation (P9-T11b)

- date: 2026-12-14
- task: P9-T11b — sync test isolation
- outcome: success
- evidence: each sync test passes individually; full suite -> 187 passed؛ commit `TBD`.
- root_cause: test_sync_invalid_range_records_error_status relied on EURUSD seeded by a previous test, so it failed when run alone; no autouse cleanup/seed.
- lesson: Add an autouse drop/create fixture and seed required fixtures per test; never rely on cross-test ordering for API data-status assertions.
- action: final verification/report or real MT5/Postgres integration. No live trading.
- status: applied
- review: self/2026-12-14

## جزئیات

- چه اتفاق افتاد: test_sync_api.py (autouse cleanup + seed EURUSD) + اجرای isolated و full.
- چرا: رفع جزئیات sync/order dependence.
- بررسی نشده/ناتیفای: integration MT5/Postgres (not verified). بعدی/ناتیفای.
- commit: `TBD`.
