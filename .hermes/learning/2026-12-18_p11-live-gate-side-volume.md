# Lesson: side-aware SL/TP and live volume policy (2026-12-18)

- date: 2026-12-18
- task: P7/P11 — enforce side-aware SL/TP and live volume min/max/step before broker in the manual/demo execution path
- outcome: success
- evidence: `pytest backend/tests/test_execution_gate.py backend/tests/test_live_execution.py backend/tests/test_send_live_demo_cli.py -q` → 33 passed; full non-integration suite/ruff/compileall/checker/web 16/16 green; commit 8939f79. No live order sent; no real terminal/close/flat/acceptance run.
- root_cause: `ExecutionContext` had no side and `_validate_order` assumed long-only SL/TP; `execute_live_order` did not enforce volume min/max/step before broker, and the manual sender accepted omitted SL/TP.
- lesson: Live order contexts must carry side explicitly; SL/TP direction must be validated per buy/sell; approval volume min/max/step must be checked before any broker check/send; the manual sender should require SL/TP. Sell orders with an invalid stop/TP must be denied before constructing/validating a broker request.
- action: Added `side` to `ExecutionContext` and passed it from the manual sender/live runtime; added sell-aware SL/TP errors; added volume policy helper/test; made `--sl/--tp` required; added TDD tests. Commit 8939f79. Full suite/ruff/compile/checker/web green.
- status: applied
- review: self/2026-12-18; full non-integration suite, targeted tests, ruff, compileall, checker, web build/test; real terminal/close/flat/acceptance still not verified.

## جزئیات
- `backend/app/services/risk/execution_gate.py`: side-aware SL/TP checks; positive price/side validation.
- `backend/app/services/risk/approvals.py`: `_validate_volume_policy` before broker; `math` import.
- `backend/workers/live_runtime.py` / `scripts/send_live_demo.py`: pass `side`; manual sender requires SL/TP.
- `backend/tests/test_execution_gate.py`: sell valid/invalid SL/TP tests.
- `backend/tests/test_live_execution.py`: volume outside policy denies before broker.
- Remaining gate: exact order tuple/approval/terminal owner; real close/flat/24h shadow/auto/acceptance not run.