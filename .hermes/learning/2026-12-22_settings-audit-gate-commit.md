# Lesson: settings audit/parity completed while live/production remain human-gated

- date: 2026-12-22
- task: 4.1/22/26 + 4.6/4.7 gate documentation and commit/verify
- outcome: success
- evidence: `pytest backend/tests -m 'not integration'` → `360 passed, 1 deselected in 74.08s`; `npm test --prefix web` → `27 passed`; `alembic heads` → `0025_settings_audit (head)`; `check_hermes_project.py` → OK; commits `0388802` (settings inventory/audit API/UI/tests) and `f28adb4` (docs/plan baseline/verify). Read-only DB counts: `live_approvals=1`, `live_orders=2` both rejected without send/ticket, `live_trades=0`, `paper_orders/paper_trades=3/3`, `decisions=3`, `strategy_execution_logs=0`, `ml_models=11`, `ml_training_runs=11`, `risk_state=9`, `backtest_runs=28`, `worker_runs=3284`, `bars=99553`, `data_sync_state=14`; staging restore 35/35 passed and staging dropped; no production/offsite/encryption execution.
- root_cause: the audit covered settings inventory/API/UI but audit scope/page centralization and the final commit/verify baseline were left behind; live and production restore paths remained deliberately human-gated.
- lesson: close audit work with an explicit scope note (settings audit only; other pages own their controls) and keep a separate final commit/verify record; do not turn human-gated live/restore work into an implicit "green" by documenting it.
- action: `docs/requirement-status-2026-12-20.md`; `.hermes/plans/2026-12-20_030500-requirement-audit-27.md`; `backend/tests/test_orders_pagination.py`; `web/src/pages/Settings.tsx`; `web/src/i18n.test.ts`
- status: applied
- review: self 2026-12-22