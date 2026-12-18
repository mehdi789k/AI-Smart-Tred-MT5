# Lesson: live reconciliation for unknown orders and broker-side closes (2026-12-18)

- date: 2026-12-18
- task: P5 — resolve unknown/sent live orders and open trades from broker state without sending
- outcome: success
- evidence: 8 tests in `backend/tests/test_live_resolution.py` pass (position+deal bind, partial volume, no-fill, pending order, broker-side close, ambiguous positions, already-closed no-op, full state); full non-integration pytest exit 0; ruff/compileall exit 0; `scripts/resolve_live.py --all --actor desk --reason "smoke: terminal not running"` returned `{"target":"all","orders":0,"trades":0,"errors":0,"details":[]}` exit 0 with no send; `live_runtime.run_cycle` calls `resolve_live_state` before `_close_open_exits`; no live order was sent.
- root_cause: `reconcile_order` only handled Paper orders; live unknown/partial/broker-side-close states had no resolver, and the worker's exits relied on local bars, so an SL/TP close or lost response could leave the ledger stale and retries ambiguous.
- lesson: read broker positions/orders/history, bind the actual position/deal/volume/ticket, treat multiple results and no-fill as explicit ambiguous/unknown states, never resend, and run resolution before time-based exits. A CLI with actor/reason is the manual/job path; the worker must call it every cycle.
- action: keep the service/CLI/worker hook and tests; phase 6 dashboard still needs a live/demo read-only view; no live order was sent, and demo/manual order integration remains a separate human-gated step.
- status: applied
- review: self/2026-12-18

## جزئیات

- service: `backend/app/services/live_resolution.py` — `resolve_live_order`, `resolve_live_trade`, `resolve_live_state`; binds order/trade/reconciliation, never sends.
- CLI: `scripts/resolve_live.py --all|--order-id|--trade-id --actor ... --reason ...`; exit 2 for unresolved/manual states or MT5 unavailable.
- worker: `backend/workers/live_runtime.py` resolves unknown/sent orders and open trades before `_close_open_exits`, and reports counts/errors.
- tests: fill/position+deal, partial fill, no-fill, pending broker order, broker-side close with PnL/costs, ambiguous positions, already-closed no-op, full state; fake broker counts `sends`/`close_calls` to prove no resend/double close.
- remaining: dashboard/ops live view (phase 6), manual demo order integration, and real broker-side SL/TP integration on the demo terminal.