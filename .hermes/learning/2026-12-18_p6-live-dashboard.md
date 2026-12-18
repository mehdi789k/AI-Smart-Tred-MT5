# Lesson: live/demo dashboard and read-only ledger view (2026-12-18)

- date: 2026-12-18
- task: P6 — add a live/demo dashboard endpoint and page, read-only, with counts, alerts, approvals, and kill-switch state
- outcome: success
- evidence: 3 backend tests in `backend/tests/test_live_dashboard.py` (counts/alerts/kill switch, filters, no MT5) pass; full non-integration suite exit 0; web 16/16 and build exit 0; ruff/compile/checker exit 0; `/api/live/dashboard` is read-only and never initializes MT5; `/live-dashboard` is in the nav with a live/demo label and paper separation; no live order was sent.
- root_cause: live state was only visible through the gate/attempts page; there was no consolidated ledger dashboard, and the API had no read-only live orders/trades view separate from paper.
- lesson: add a dedicated `/api/live/dashboard` and `/live-dashboard` page, label live/demo explicitly, show counts/alerts/approvals/kill switch, and keep the page read-only; test filters and the no-MT5 guarantee. Add a localStorage shim in test setup when the Node/jsdom runtime does not expose one.
- action: keep the endpoint/page/tests; phase 7 (manual demo acceptance/rollout and live order integration) remains; no live order was sent, and paper behavior is untouched.
- status: applied
- review: self/2026-12-18

## جزئیات

- API: `GET /api/live/dashboard` in `backend/app/api/routes/live.py`; schemas in `backend/app/schemas/live.py`; counts/alerts from live tables and kill switch; no MT5 calls.
- UI: `web/src/pages/LiveDashboard.tsx`, route `/live-dashboard`, nav link, smoke mock/test; read-only, Persian labels, live/demo badge, paper separation note.
- tests: 3 backend dashboard tests; full suite; web 16/16; build; ruff/compile/checker.
- remaining: phase 7 manual demo acceptance/rollout, live order integration, and real broker-side close validation.