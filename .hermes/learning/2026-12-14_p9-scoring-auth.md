# Lesson: scoring auth (P9-T7)

- date: 2026-12-14
- task: P9-T7 — scoring auth
- outcome: success
- evidence: `pytest backend/tests/test_scoring_api.py -q` -> 2 passed؛ full suite -> 184 passed؛ commit `TBD`.
- root_cause: not_applicable
- lesson: Routes using a sub-dependency (`get_scoring_db`) need `get_db` overridden too when their auth dependency resolves through the base; otherwise the login hits the real DB. Override both keys and restore them, and add 401 coverage for read and write scoring paths.
- action: final verification/report or real MT5/Postgres integration. No live trading.
- status: applied
- review: self/2026-12-14

## جزئیات

- چه اتفاق افتاد: routes/scoring.py (current_user) + test_scoring_api.py (fixture ورود/override دو کلید + تست 401) + build/full.
- چرا: گام بعد سخت‌سازی مسیرهای scoring.
- بررسی نشده/ناتیفای: integration MT5/Postgres و restore production (not verified). بعدی/ناتیفای.
- commit: `TBD`.
