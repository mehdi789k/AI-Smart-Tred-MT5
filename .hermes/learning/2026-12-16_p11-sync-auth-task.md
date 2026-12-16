# Lesson: sync gaps, legacy short passwords, Task Scheduler quoting (2026-12-16)

- date: 2026-12-16
- task: T1/T2/T3 — real MT5 sync H1, admin login through vault, Task Scheduler auto-start
- outcome: partial
- evidence: real worker `--once --sync` first failed with first=08:00/last=08:00 and a real 1-bar H1 hole; after `_missing_bar_count <= 1` + start-edge cap: 16/16 data_sync_state ok, worker `{"status":"ok","filled":1}`, 220 passed; login with 5-char vault password returned 422 before, 401 after removing min_length=8 from LoginRequest; Task Scheduler with single-quoted path returned 0xFFFFFF00 and started nothing; after updating the action to a double-quoted path, stop → Start-ScheduledTask → API/worker/web up, LastTaskResult 0; web 15/15, build/ruff/compile/checker green.
- root_cause: (1) `_covers` rejected any gap, including one broker-printed hourly bar and the 35-min day-grid start edge, but also accepted arbitrary start holes in the first attempt — both fixed by capping start lag at one bar and allowing at most one missing bar anywhere (2+ still fails); (2) `LoginRequest.password.min_length=8` re-applied the creation policy at login, so a legacy 5-char password could never authenticate (422 instead of 401); (3) the scheduled task action wrapped the spaced path in single quotes, which Task Scheduler passed through and the action failed (256), so it started nothing.
- lesson: treat a one-bar broker omission as a warning, not an outage, but never silently accept a start hole that advances the watermark; do not re-apply password complexity on login (hash check is the gate); scheduled-task paths with spaces need double quotes in the action, and the task must be tested by stopping the stack and letting the task start it — a green manual StartAll does not prove the task action.
- action: keep the one-missing-bar rule and the login schema fix; update the task action on any path change; update the vault with the admin password (≥8 chars) to unblock the authenticated browser walk; production restore/live order adapter remain out of scope.
- status: applied
- review: self/2026-12-16

## جزئیات

- sync: XAUUSD_l H1 lost the 03:30 server bar (00:00 UTC) in a 1-day window; one missing bar accepted and logged (`data gap: ...`), 2+ missing bars still raise `IngestError`; watermark advances only with contiguous/reaching data.
- auth: `LoginRequest` now min_length=1/max_length=1024; creation/update still enforce 8+ via `create_user`; a short wrong password returns 401, added test.
- launcher/task: `Set-ScheduledTask` action uses `"$root\scripts\runtime_control.ps1"` with double quotes; verified stop → task start → all running → `--status` 0.
- remaining: browser authenticated walk (vault still has the old 5-char password; user must update the Hermes vault entry), production restore, live order adapter.