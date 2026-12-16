# Lesson: symbols/settings auth (P9-T10)

- date: 2026-12-14
- task: P9-T10 — symbols auth
- outcome: success
- evidence: `pytest backend/tests/test_symbol_settings.py -q` -> 7 passed؛ full suite -> 187 passed؛ commit `TBD`.
- root_cause: not_applicable
- lesson: Override both `get_db` and the router's DB key when auth is added; the whitelist fixture needs `get_db` and `get_mt5_client` overrides plus login. A 401 test should cover list and settings reads.
- action: final verification/report or real MT5/Postgres integration. No live trading.
- status: applied
- review: self/2026-12-14

## جزئیات

- چه اتفاق افتاد: routes/symbols.py (current_user روی ۵ مسیر) + test_symbol_settings.py (fixture ورود + تست 401) + test_whitelist.py (fixture ورود) + build/full.
- چرا: گام بعد سخت‌سازی مسیرهای نماد/تنظیمات.
- بررسی نشده/ناتیفای: integration MT5/Postgres (not verified). بعدی/ناتیفای.
- commit: `TBD`.
