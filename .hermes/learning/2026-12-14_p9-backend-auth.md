# Lesson: backend bearer auth (P9-T1)

- date: 2026-12-14
- task: P9-T1 — backend auth
- outcome: success
- evidence: `pytest backend/tests/test_auth_api.py -q` -> 3 passed؛ full suite -> 177 passed؛ commit `TBD`.
- root_cause: not_applicable
- lesson: SQLite returns naive datetimes, so token expiry comparisons must normalize tz-aware/naive values (paper had the same bug). Store only SHA-256 token hashes and revoke on logout; never put raw tokens or default credentials in code. Use PBKDF2 via stdlib to avoid new dependencies. FastAPI route deps need the same dependency-override restore pattern as other tests.
- action: optional scoring/live-approval UI and real MT5/Postgres integration. No live trading.
- status: applied
- review: self/2026-12-14

## جزئیات

- چه اتفاق افتاد: models/auth.py + migration 0016 + schemas/auth.py + services/auth.py (PBKDF2/tokens) + routes/auth.py (login/me/logout) + test_auth_api.py (۳ تست) + app wiring + build/tests.
- چرا: پلن/کار درست کرد endpointهای احراز هویت بکند که فرانت قبلاً mock میکرد.
- بررسی نشده/ناتیفای: integration MT5/Postgres و restore production (not verified). بعدی/ناتیفای.
- commit: `TBD`.
