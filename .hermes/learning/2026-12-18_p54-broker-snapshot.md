# Lesson: read-only live broker snapshot for dashboard freshness (2026-12-18)

- date: 2026-12-18
- task: P5.4 — dashboard labels/provenance: worker-owned broker snapshot, freshness/stale/error/unavailable, no second MT5 client
- outcome: success
- evidence: full non-integration suite green; targeted dashboard/runtime tests green; Alembic 0022 upgrade to head on temp SQLite green; ruff/compileall/checker green; web build/test 16/16 green; commit 389d08c. Production DB migration/backup not applied; no live order.
- root_cause: the dashboard read only ledger tables and had no broker-owned freshness signal, so positions/orders/equity could look current while the worker was down or MT5 was unreadable; adding a second MT5 client in the API would violate the worker ownership boundary.
- lesson: write one read-only snapshot from the live worker (account/server/connection/equity/balance/positions/orders/status/error) and expose the latest row with age/is_stale; API/UI must read that row, never initialize MT5; add unavailable/error/stale alerts and a migration. Validate Alembic on a temp DB before production; production still needs backup/migration approval.
- action: added model/migration 0022/worker helper/API schema/route/UI and TDD tests; full suite/ruff/compile/checker/web 16/16 green; temp Alembic 0022 green; commit 389d08c. Production migration remains a deploy gate.
- status: applied
- review: self/2026-12-18; full non-integration suite, targeted tests, ruff, compileall, checker, web build/test, temp Alembic upgrade; production backup/migration/acceptance not run.

## جزئیات
- `backend/app/models/live_approval.py`: `LiveBrokerSnapshot` JSON positions/orders, status/equity/balance/error, connection/source.
- `backend/migrations/versions/0022_live_broker_snapshot.py`: table/index; down drops.
- `backend/workers/live_runtime.py`: `_write_broker_snapshot` after each cycle; read-only, no send; failure logged, not a trading action.
- `backend/app/api/routes/live.py`: latest snapshot + age/is_stale (>300s) + unavailable/error/stale alerts.
- `web/src/pages/LiveDashboard.tsx`: snapshot card with account/server/status/age/equity/balance/positions/orders/error.
- Tests: missing/ok/stale API, worker snapshot persistence; 16/16 web.
- Remaining: live order tuple/approval/24h/auto/close-flat/launcher graceful/reboot/elevated/production migration/acceptance.