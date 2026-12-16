# Lesson: frontend API contract smoke (P10-T1)

- date: 2026-12-14
- task: P10-T1 — API contract smoke
- outcome: success
- evidence: `pytest backend/tests/test_api_contract_smoke.py -q` -> 1 passed؛ full suite -> 188 passed؛ commit `TBD`.
- root_cause: not_applicable
- lesson: A real-API smoke must override every router DB key the frontend pages touch (`get_db`, scoring sub-dependency, strategies/backtests/export), otherwise it falls through to Postgres. Assert empty-list/default shapes for empty-state pages, not just status codes.
- action: final verification/report or browser E2E/real MT5/Postgres integration. No live trading.
- status: applied
- review: self/2026-12-14

## جزئیات

- چه اتفاق افتاد: test_api_contract_smoke.py (fixture ورود و override چند کلید DB) + build/full.
- چرا: تست اتصال واقعی smokeها در سطح API.
- بررسی نشده/ناتیفای: browser E2E و integration MT5/Postgres (not verified). بعدی/ناتیفای.
- commit: `TBD`.
