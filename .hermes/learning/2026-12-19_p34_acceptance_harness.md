# Lesson: acceptance harness and 3.4 manual-only HOLD (2026-12-19)

- date: 2026-12-19
- task: 3.4 decision / acceptance harness and evidence gates
- outcome: success
- evidence: full non-integration suite green; ruff/compileall/checker green; `test_acceptance.py` 5/5 green; `scripts/acceptance_report.py` on the 10-cycle evidence returns HOLD (missing 24h window, 181 error cycles, incomplete comparison) with exit 2 by design; commit ad82ac9. No auto/arm/kill/live order/production change.
- root_cause: a 10-cycle shadow sample cannot support a manual/tiny-auto decision; acceptance needs a reproducible evidence bundle (24h window, cycle coverage, zero live sends, paper-vs-shadow comparison, manual close/flat) and a status that distinguishes PASS from HOLD/NO_GO.
- lesson: acceptance must be an explicit evidence contract, not a status label; keep no-send/manual/flat gates separate per phase, require 24h coverage and non-trivial signals, and treat missing evidence as HOLD and safety/close failures as NO_GO. Never enable auto on a HOLD sample.
- action: added `backend/app/services/acceptance.py`, `scripts/acceptance_report.py`, `backend/tests/test_acceptance.py`, current evidence JSON, 3.4 decision/next-steps report, and plan/docs updates; TDD tests; commit ad82ac9.
- status: applied
- review: self/2026-12-19; full non-integration suite, targeted acceptance tests, ruff, compileall, checker, CLI HOLD/exit 2; real 24h shadow/manual/close-flat/tiny-auto evidence not run.

## جزئیات

- `backend/app/services/acceptance.py`: phase-aware PASS/HOLD/NO_GO evaluator; shadow requires zero live sends; manual/tiny-auto require a filled/closed/flat live order and an active approval; 24h window/coverage, zero errors, complete paper-vs-shadow comparison with non-trivial signals, drawdown/slippage/freshness limits. Missing evidence is HOLD; safety/close/mismatch failures are NO_GO.
- `scripts/acceptance_report.py`: read-only CLI; exit 0 only PASS, 2 for HOLD/NO_GO; never changes arm/kill/DB.
- `backend/tests/test_acceptance.py`: 10-cycle HOLD, complete 24h shadow PASS, shadow live send NO_GO, unflat manual NO_GO, kill-switch NO_GO.
- `.hermes/reports/2026-12-18_shadow-10-cycles-evidence.json`: current 10-cycle/181-error evidence; evaluates HOLD.
- `.hermes/reports/2026-12-19_3.4-acceptance-start.md`: 1-3-1 decision, recommendation A/manual-only, definition of done, current result, implementation plan.
- Remaining: real 24h shadow with export, manual demo one-order/close-flat, then tiny-auto policy/limits; no auto enabled.