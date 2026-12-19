# Lesson: account-scoped risk state and staging-only app rollback/DR (2026-12-19)

- date: 2026-12-19
- task: 3.3 shadow mismatches/fixes + 5.6 app update/rollback/DR; risk_state account scoping
- outcome: success
- evidence: full non-integration backend suite green; ruff/compileall/checker green; Alembic 0023 upgrade on temp SQLite green; targeted risk/paper/runtime/dashboard tests green; web build/test 16/16 green; 5.6 backup/rollback/verify smoke green; commit pending/verified. No live order/production DB change/approval bypass.
- root_cause: risk state/events were scoped only by strategy/day, so paper and live accounts shared baselines/peaks and the shadow loop kept running on `broker_account_unavailable` instead of stopping after a hard cycle/error limit.
- lesson: every stateful risk/ledger object must include account login/server in its key and filters; API/dashboard must accept and pass the account, and migrations must backfill a legacy scope before adding the account-scoped unique constraint; loops need explicit max-cycles/max-errors stops and a preflight/unavailable stop. App update/rollback must be staging-only, refuse production restore, and point to the DB backup/restore drill.
- action: added model/Event account columns, reset service account parameters/legacy snapshots, API/dashboard account filters, migration 0023 batch mode (SQLite/Postgres), live/paper account plumbing, loop caps, staging-only `scripts/app_update_rollback.py`, report/plan/lesson updates; TDD tests; commit pending/verified.
- status: applied
- review: self/2026-12-19; full non-integration suite, targeted tests, ruff, compileall, checker, web build/test, temp Alembic 0023, 5.6 smoke; production backup/migration/acceptance not run.

## جزئیات

- `backend/app/models/risk.py`: `RiskState`/events carry `account_login`/`account_server`; unique `(strategy, account_login, account_server, day_key)`.
- `backend/app/services/risk/reset.py`: account parameters in every reset/get/auto path; event audit includes account.
- `backend/app/api/routes/risk.py`/dashboard: account query/JSON fields and filters; `/api/risk/state`/`reset` require account.
- `backend/workers/runtime.py`/live_runtime/paper_e2e: paper `paper/paper`, live broker account login/server.
- `backend/migrations/versions/0023_risk_account_scope.py`: batch SQLite/Postgres, backfill `legacy`, replace unique constraint.
- `backend/workers/live_runtime.py`: `--max-cycles`/`--max-errors`; stops on error cap.
- `scripts/app_update_rollback.py`: staging-only backup marker/rollback/verify; refuses production restore; DB drill via `manual_backup_restore_check.py`.
- `.hermes/reports/2026-12-18_shadow-10-cycles.md`: 10 valid cycles 2055–2064, paper 3/3, live 0, 181 unavailable-cycle error and loop cap fix.
- Remaining: 3.4 manual/tiny auto acceptance, live gate/24h/auto, production migration/backup, 5.1/5.2/5.3/5.5 not part of this commit.