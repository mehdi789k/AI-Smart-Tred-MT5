# Lesson: rollout documentation and rollback checklist (2026-12-18)

- date: 2026-12-18
- task: P8.1 — add ADR/rollback/approval checklist and update plan/lesson/runbook
- outcome: success
- evidence: added `docs/live-rollout-and-rollback.md` (ADR, approval checklist, rollback, limitations); plan 7.4/8.1/8.2/0.5 updated; runbook link; checker passes; no live order was sent and paper is untouched.
- root_cause: phase 8 required ADR/runbook/rollback/approval checklist, but the docs were split across the plan/runbook/lessons without one explicit rollout/rollback ADR; the actual live/manual phases still need a human/terminal gate.
- lesson: make the rollout/rollback/approval checklist one explicit artifact with evidence/limitations; mark 7.4 test coverage separately from real close/flat integration; do not mark 7.2/7.3 done without a human/terminal/approval gate.
- action: keep the ADR/plan/runbook/lesson; next work is phase 7.2 explicit manual demo order with approval/terminal or further documentation/verification; no live order sent.
- status: applied
- review: self/2026-12-18

## جزئیات

- `docs/live-rollout-and-rollback.md`: ADR/rollout، سقفها، approval checklist، rollback، محدودیتها (close/flat integration، 24h، demo≠live).
- plan: 7.4 test coverage (duplicate/timeout/invalid volume/revoke/kill/fake close/flat) separated from real integration; 8.1/8.2; 0.5 defaults.
- runbook/lesson updated; checker OK.
- remaining: 7.2/7.3 actual live demo/auto, 24h shadow/manual comparison, final limit confirmation, real close/flat integration; no live order sent.