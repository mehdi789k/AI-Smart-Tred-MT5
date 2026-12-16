# Lesson: PostgreSQL backup/restore staging and ops monitoring (T4.1/T4.2/T5 partial)

- date: 2026-12-16
- task: T4.1/T4.2/T5.1/T5.2 — PG backup/restore staging, ops monitoring, browser route walk
- outcome: partial
- evidence: full backend 216 passed/1 deselected; web 12/12; ruff/compile clean; manual backup/restore 32 tables/105186 bars/worker_runs 2/api_errors 1 at backup time (test `/ready` 503 cleaned from the real DB afterwards); real ops worker/backup/disk/terminal/api_errors ok with 4 M5 stale + XAUUSD_l/H1 data_error alerts; browser 11 routes redirected to `/login` gate with no 500/blank; authenticated walk/full reload/forms blocked by no vault login (`save_login` prompt_unavailable); commit TBD.
- root_cause: not_applicable (T5.1 credential dependency; backup test isolation fixed by temp backup dir and request-scoped ApiError recording)
- lesson: PG backups must use a staging target and validate table counts/checksum before/after restore; production restore stays 403 unless a human explicitly allows it after staging. Record worker cycles and 5xx in separate request-scoped paths so tests cannot write production rows. Keep backup tests hermetic with a temp backup dir. A real-browser authenticated route walk needs a saved vault login; do not type or ask for a password in chat, and do not call a blocked route walk green.
- action: add the app login to the vault and re-run the authenticated browser walk/full reload; repair/sync M5 and XAUUSD_l/H1 data; production restore/Task Scheduler elevation only with explicit approval; final commit.
- status: applied
- review: self/2026-12-16

## جزئیات

- چه اتفاق افتاد: `backup.py` PostgreSQL custom dump/manifest/SHA/retention/staging restore/validation؛ `WorkerRun`/`ApiError` migrations 0018/0019؛ `run_once` recording؛ `/api/ops/status` با alerts؛ JSON logs/rotation؛ request-scoped ApiError؛ تست‌ها و اجرای واقعی/backup staging.
- چرا: پلن T4.1/T4.2/T5.1/T5.2 خواست بکاپ/پایش و E2E؛ T5.1 با credentials بسته شد.
- بررسی نشده/ناتیفای: production restore/offsite/encryption؛ Task Scheduler elevation؛ رفع sync داده؛ مرور احراز هویت‌شده در مرورگر واقعی. بعدی/ناتیفای.
- commit: `TBD` (changeset نهایی؛ hash در git log/پاسخ نهایی).