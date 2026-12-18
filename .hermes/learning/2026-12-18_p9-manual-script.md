# Lesson: manual gated one-order demo sender (2026-12-18)

- date: 2026-12-18
- task: P7.2 tooling — dry-run manual live/demo sender with explicit confirm and replay/revoke tests
- outcome: success
- evidence: `scripts/send_live_demo.py` defaults to read-only dry run; real send requires `--send-one --confirm DEMO-LIVE`; it enforces paper_only/live_demo/live_approval_enabled/shadow config, active approval/account/server/connection/policy/kill/limits, uses the existing `execute_live_order`, replays without a new send, and has no auto-close/retry. 6 tests pass (dry-run/no broker, exact confirmation, send/replay/revoke, kill switch, connection mismatch, paper-only block); full suite/ruff/compile/checker to be re-run. No live order was sent; paper untouched.
- root_cause: the plan required a separate manual dry-run/send-one script, but only the worker/approval CLI existed; a manual operator had no safe single-order path or explicit confirmation boundary.
- lesson: default dry-run, explicit `--confirm DEMO-LIVE`, reuse the execution gate/service, verify the approval binding and policy hash, replay by request id, and never auto-close/retry; print ticket/deal/position and require manual close/flat. Real terminal/integration and 7.2 execution remain human/manual.
- action: keep the script/tests; next is an explicit manual real-terminal run with approval/terminal or docs/verification; no live order sent.
- status: applied
- review: self/2026-12-18

## جزئیات

- `scripts/send_live_demo.py`: dry-run default; `--send-one --confirm DEMO-LIVE`; no bypass; no retry/auto-close.
- `backend/tests/test_send_live_demo_cli.py`: 3 tests pass; dry-run doesn't construct broker, exact confirmation, send/replay/revoke.
- runbook/plan/ADR updated; remaining real terminal/close/flat/integration and actual 7.2/7.3 execution gated.
- no live order sent; `PAPER_ONLY=true`/paper untouched.