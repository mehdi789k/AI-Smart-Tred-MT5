# SECURITY — Custom Strategy Execution (P4-T4)

Custom Python strategies are treated as **untrusted input**, not as application code.

## Default posture

- `CUSTOM_STRATEGY_EXECUTION_ENABLED` (backend setting `custom_strategy_execution_enabled`) defaults to **`false`**.
- A strategy must also set `allow_python_execution: true` (explicit opt-in on the strategy).
- Both gates must pass for `allowed=true`. If either is false the decision is `allowed=false` with a reason, and it is still audited.
- **Nothing executes.** The execution-check endpoint only evaluates the policy and writes a `strategy_execution_logs` row. `executed` is always `false` in this phase; the isolated runner from the plan is not wired yet.

## What is audited

Every request to `POST /api/strategies/{id}/versions/{version}/execution-check` writes a row with: strategy id, version, SHA-256 of the submitted code, allowed flag, reason, timestamp. Use this table to answer "was code checked, when, and was it allowed?" without storing or running the code.

## Boundaries / risks

- This is **not** a sandbox. A future runner must use a separate process/container with CPU/memory/time limits, no DB/network/secrets by default, and must not run in the web process.
- Until then, uploading code does **not** compile or execute it (verified by test). Treat uploaded code as untrusted data.
- `allow_python_execution` is a single global opt-in per strategy; there is no per-user role model yet.
- Deleting a strategy cascades its versions and execution logs. Disabled strategies should be disabled in the UI/API before deletion so the audit trail is meaningful.

## Required before any real execution

1. Isolated runner with hard limits (CPU/memory/wall-clock) and no network/DB by default.
2. Approval workflow for production code (who opted in, when, why).
3. Signing/checksum verification of the exact code that will run.
4. Monitoring/alerting on denied attempts and on unexpected audit volume.
5. Documented rollback: disable global opt-in first, then delete the strategy.

## Operational checklist

- Keep the global opt-in off unless a specific strategy needs it.
- Prefer built-in registry strategies (sma/rsi/macd/donchian) over custom Python.
- Review `strategy_execution_logs` periodically; deny spikes indicate probing.
- Back up the DB before enabling execution; migration 0005 is additive and reversible.