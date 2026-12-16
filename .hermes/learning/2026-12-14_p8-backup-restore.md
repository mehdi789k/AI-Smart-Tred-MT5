# Lesson: staging backup/restore API and UI (P8-T5)

- date: 2026-12-14
- task: P8-T5 — backup/restore staging
- outcome: success
- evidence: `pytest backend/tests/test_backup_api.py -q` -> 3 passed؛ full suite -> 174 passed؛ `npm run build` exit 0؛ `npm test` -> 7/7؛ commit `TBD`.
- root_cause: not_applicable
- lesson: Backups need per-backup manifests (`manifest-<id>.json`), not one shared manifest, otherwise listing overwrites/omits earlier backups. Verify SHA-256 before copy and restore to a staging path; API-level production blocking must happen before filesystem work. FastAPI endpoints with no body should not declare a required empty model (returns 422). UI restore needs the user to select a backup first; tests must click the radio.
- action: final verification/full-suite report. No live trading; no production restore or real Postgres/MT5 integration.
- status: applied
- review: self/2026-12-14

## جزئیات

- چه اتفاق افتاد: services/backup.py (manifest/checksum/restore staging) + routes/backup.py (POST/GET/restore) + config backup_dir + test_backup_api.py (۳ تست) + page Backups.tsx + route/nav + smoke (۷) + build.
- چرا: پلن P8-T5 خواست بکاپ/رستور با manifest/checksum و هشدار staging.
- بررسی نشده/ناتیفای: restore production و Postgres/MT5 integration (not verified). بعدی/ناتیفای.
- commit: `TBD`.
