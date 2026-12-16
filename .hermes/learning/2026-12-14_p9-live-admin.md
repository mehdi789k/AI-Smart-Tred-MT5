# Lesson: live approval/kill-switch admin API and UI (P9-T2)

- date: 2026-12-14
- task: P9-T2 — live admin API/UI
- outcome: success
- evidence: `pytest backend/tests/test_live_admin_api.py -q` -> 3 passed؛ full suite -> 180 passed؛ `npm run build` exit 0؛ `npm test` -> 8/8؛ commit `TBD`.
- root_cause: not_applicable
- lesson: FastAPI routes with defaulted query params need `*, db: DbSession` to avoid non-default-after-default syntax. List/revoke/kill-switch management should read/write existing models directly and audit through the service; UI confirmations belong on destructive actions. Smoke tests must use `findAllByText` when an account appears in both approvals and attempts.
- action: optional scoring UI and real MT5/Postgres integration. No live trading; no production restore.
- status: applied
- review: self/2026-12-14

## جزئیات

- چه اتفاق افتاد: schemas/live.py + routes/live.py + get_kill_switch + test_live_admin_api.py (۳ تست) + page LiveGate.tsx + route/nav + smoke (۸) + build.
- چرا: پلن/گام بعد خواست مدیریت approval و kill switch با تأیید.
- بررسی نشده/ناتیفای: integration MT5/Postgres و restore production (not verified). بعدی/ناتیفای.
- commit: `TBD`.
