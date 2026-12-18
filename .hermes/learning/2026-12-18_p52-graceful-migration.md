# Lesson: cooperative launcher shutdown and production 0022 migration

- date: 2026-12-18
- task: P5.2 cooperative launcher stop/start; P5.4 production 0022 after backup/restore staging
- outcome: success
- evidence: `workers/shutdown.py` (flag + `sleep_until_stop`), launcher `runtime_control.ps1` writes flag/waits 20s/force fallback; new-code `--stop` logged "shutdown flag set" and "worker stopped gracefully" with no force fallback; `--start` and `--check` exit 0 (migration 0022 head, backup 0.1h, task/worker/API/web); full suite/ruff/compile/checker/web 16/16 green; backup/restore staging 34/34 counts; Alembic 0022 production after backup; commit 5.2 code/test/launcher and docs/plan/lesson.
- root_cause: old workers were started before the new loop and did not poll the flag (first `--stop` needed force fallback), and the production DB was at 0021 while the new snapshot code expected 0022; the backup/restore staging existed before applying 0022.
- lesson: deploy/restart the new worker loop before testing graceful stop; poll the shutdown flag in 1s ticks during the cycle sleep so the launcher's 20s wait sees a clean exit; take a real backup and restore-staging validation before production schema changes; verify Alembic head/backup age/task in `--check`; do not claim graceful stop for pre-change processes.
- action: keep the flag in the worker loop and launcher; rerun `--stop`/`--start`/`--check` after future code/worker restarts; rerun backup/restore staging before future migrations; the live order tuple/approval, 1.3/1.4/24h/auto/close-flat/acceptance, 5.1 reboot/elevated, 5.3 production restore/offsite/encryption, 5.5/5.6 remain.
- status: applied
- review: reboot/elevated registration, production restore/offsite/encryption, live order tuple/approval, and 24h/auto/acceptance evidence still pending; no live order/production restore performed.