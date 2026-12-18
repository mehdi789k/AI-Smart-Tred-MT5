# Lesson: worker ownership and launcher single-instance (2026-12-18)

- date: 2026-12-18
- task: P0-2/P3-1 — one worker owner, stack status, live worker/approval CLI
- outcome: success
- evidence: clean `--start` → 0; `--status` → `[OK] Paper worker is running (1 owner, 1 child)` → 0; duplicate dummy root → `[FAIL] Multiple worker owners` → status/start 3; second `python -m workers.runtime --once` while the loop runs → `{"status":"error","reason":"another_worker_running"}` → 3; `--start-live` with paper running and no terminal → `ERROR: MT5 terminal64 is not running` → 3 and paper stayed up (status 0); `--stop` → 0 and final status 3; `--check` stopped/running → `check passed` → 0 after migration 0021; backup `20261218T031802Z-6123d6a1` (2,179,107 bytes, sha256 b977830d…, 32 tables) before `alembic upgrade head`; full non-integration pytest → 0; ruff/compileall → 0.
- root_cause: the launcher counted every matching python process, so a worker's same-commandline child looked like a second owner and `--start` killed/ignored it; the process mutex did not exist; `--check` treated a missing terminal64 as FAIL even for a stopped paper stack; the Postgres DB was at 0019 while migrations 0020/0021 existed.
- lesson: distinguish one owner from same-commandline children using parent PIDs/start times and the DB lock/cycle logs; a process mutex is the real single-owner guard, while the DB lock only serializes cycles. Check prerequisites with the actual mode (terminal is a live prerequisite, not a paper one), and take a backup before every head migration.
- action: keep owner/child detection, the named mutex, gate/terminal checks before a live switch, and the WARN-only terminal check; keep the 0021 backup/head; live start remains blocked by `PAPER_ONLY=true`/no terminal and live order integration is not executed.
- status: applied
- review: self/2026-12-18

## جزئیات

- launcher: `Get-WorkerKinds` counts roots (parent not a worker) as owners and children separately; `Start-Worker`/`Start-LiveWorker` wait for one owner; `Status`/`Check` fail on >1 owner or orphans; `--start-live` checks terminal/gate before stopping paper.
- process guard: `workers/single_instance.py` uses a Windows named mutex (or a lock file on non-Windows); `runtime.main`/`live_runtime.main` wrap the CLI in it; a second process exits 3 with `another_worker_running`.
- migration/backup: backup `20261218T031802Z-6123d6a1` taken before `alembic upgrade head`; Postgres now at `0021_live_trade_position (head)`; `live_trades.magic`/`position_ticket` and `live_orders.magic` exist.
- remaining: live order integration on the demo terminal (terminal/approval not enabled in `.env`), and the parent/child identity is confirmed by one DB owner/cycle log rather than by killing processes.