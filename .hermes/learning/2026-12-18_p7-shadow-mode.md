# Lesson: shadow observation mode for the live worker (2026-12-18)

- date: 2026-12-18
- task: P7.1 — add a shadow mode that logs intended live entries and never sends
- outcome: success
- evidence: 2 new tests in `backend/tests/test_runtime_live.py` pass (`test_live_cycle_shadow_logs_intent_without_send_or_ledger`, `test_shadow_gate_allows_observation_without_live_flags`); full non-integration suite exit 0; ruff/compileall exit 0; shadow uses `Settings.live_shadow`/`.env.example`/CLI `--shadow`, a dedicated `shadow_mode` gate, skips resolution/exits, and logs `shadow_order_planned` with no new live ledger rows. No live order was sent.
- root_cause: the live worker had no observation mode, so enabling live was effectively the first send; rollout needed a no-send shadow phase before manual/tiny live.
- lesson: add a shadow gate before the order path, log the intended intent after sizing/validation but before Decision/send, skip broker-side exits/resolution in shadow, and assert sends/checks/ledger counts stay zero. The 24-hour observation/manual comparison and phases 7.2+ remain human/manual gates; this is not live trading acceptance.
- action: keep the shadow mode/tests/config; next work is phase 7.2 (explicit manual demo order with approval/terminal) or documentation/rollback; no live order was sent and paper is untouched.
- status: applied
- review: self/2026-12-18

## جزئیات

- `backend/app/core/config.py`: `live_shadow` default false; `.env.example`: `LIVE_SHADOW=false`.
- `backend/app/services/risk/live_config.py`: `live_execution_gate(..., shadow=True)` returns `shadow_mode` for observation only.
- `backend/workers/live_runtime.py`: `run_cycle/run_once/--shadow`; skip resolution/exits and add a `shadow_order_planned` detail before the live execution gate/send; status `shadow`.
- tests: no sends/checks/ledger changes, gate allows shadow with paper-only flags; full suite/ruff/compile.
- remaining: 24h observation/manual comparison, 7.2 explicit manual demo order with approval/terminal, 7.3-7.5; no live order sent.