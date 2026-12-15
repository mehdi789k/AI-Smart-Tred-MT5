# Lesson: scheduled idempotent ML worker (P5-T4)

- date: 2026-12-14
- task: P5-T4 — scheduled, idempotent training worker with lock
- outcome: success
- evidence: `pytest backend/tests/test_ml_scheduler.py -q` -> 5 passed؛ full suite -> 114 passed؛ commit `TBD`.
- root_cause: not_applicable
- lesson: idempotency keys on a data fingerprint (not timestamps) so repeated jobs skip; take a DB lock with TTL and owner-checked reentrancy; do training + model insert in one transaction so a failure rolls back and leaves the active model untouched; log every outcome to a worker-runs table; SQLite returns naive datetimes for timezone columns, so normalize before comparing.
- action: P5-T5 (inference/provenance). No live trading; auto-promotion stays opt-in.
- status: applied
- review: self/2026-12-14

## جزئیات

- چه اتفاق افتاد: migration 0008 (data_fingerprint, ml_worker_runs, ml_worker_locks) + `backend/app/services/ml/scheduler.py` + `ml/scheduler.py` facade + `test_ml_scheduler.py` (۵ تست).
- چرا: پلن P5-T4 خواست worker زمانبندیشده/Idempotent با قفل و بدون تغییر مدل فعال در صورت شکست.
- بررسی نشده/ناتیفای: چرخهٔ زمانبندی/ cron framework، resume جزئی، promotion خودکار پیشفرض. بعدی/ناتیفای.
- commit: `TBD`.