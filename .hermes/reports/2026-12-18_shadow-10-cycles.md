# Shadow loop 24h — 10 valid cycles report (2026-12-18/19)

Scope: the shadow loop run of 2026-12-18, after the broker snapshot/approval
harness fixes. The user selected 10 cycles, then stop, then 3.3/3.4.

## Result

- Valid cycles: 10, timestamps 20:30–21:30 (Iran), cycle IDs 2055–2064.
- Every valid cycle: `status=ok`, `errors=0`, `filled=0`, `rejected=0`,
  `skipped=0`; no live order was sent and no live position was created.
- Paper sub-cycle: 3/3 valid; `filled=0`; the paper loop completed without
  sending a live order.
- The extra 181 cycles (after 01:25 UTC) were terminal/broker
  `broker_account_unavailable` errors. The loop did not stop on those errors;
  that is an operational defect, not a signal result.
- No live order, approval bypass, or production database change was made for
  the shadow run. The live risk-state row was inspected/read-only.

## Fixes applied for 3.3

- Loop control: `live_runtime` now supports `--max-cycles` and `--max-errors`
  and stops when either is reached. The 181-error run would have stopped at
  `--max-errors` instead of continuing.
- Risk scoping: `risk_state`/`risk_events` now include `account_login` and
  `account_server`, with a unique `(strategy, account_login, account_server,
  day_key)` constraint. Paper (`paper`/`paper`) and live
  (`91570948`/`SRV-1`) no longer share a baseline/peak.
- API: `/api/risk/state` and `/api/risk/reset` take account credentials;
  the schema exposes the account; `/api/equity` can filter by account.
- Dashboard: the risk-state totals accept account filters.
- Migration 0023 adds the columns, backfills `legacy`, and replaces the
  strategy/day unique constraint with the account-scoped constraint.
- 5.6: `scripts/app_update_rollback.py` provides staging-only backup marker,
  rollback and verify paths; it refuses production restore and points to
  `manual_backup_restore_check.py` for the actual DB drill.

## Acceptance

- 10/10 valid shadow cycles pass with zero fills.
- Paper 3/3; live 0; no sends.
- The loop now has a hard cycle/error cap.
- Account-scoped risk state is covered by API/model/migration tests; the full
  backend suite and frontend build/tests pass.
- 3.4 remains blocked: no live/auto gate has passed, so the live auto path is
  not enabled. 5.6 is implemented as a staging drill; production restore
  remains gated.