# Lesson: ML model registry and promotion (P5-T3)

- date: 2026-12-14
- task: P5-T3 — model registry, promotion, symbol/timeframe uniqueness
- outcome: success
- evidence: `pytest backend/tests/test_ml_model_registry.py -q` -> 7 passed؛ full suite -> 109 passed؛ commit `TBD`.
- root_cause: not_applicable
- lesson: enforce one active model per (symbol, timeframe) with a partial unique index and version per key (max+1), not global. Promotion is the only place that flips `is_active`, archiving the previous model; never mutate immutable fields (features/metrics/artifact). Schema validation should reject unknown feature columns and wrong schema_version at registration time, before any row is written.
- action: P5-T4 (scheduled idempotent training). Manual promotion only for now; no live trading.
- status: applied
- review: self/2026-12-14

## جزئیات

- چه اتفاق افتاد: migration 0007 + `MlModel` + `backend/app/services/ml/registry.py` + API `/api/ml/models` و promote + `ml/models.py` facade + `test_ml_model_registry.py` (۷ تست).
- چرا: پلن P5-T3 خواست یک مدل فعال برای هر (نماد، تایمفریم) با نسخه و تاریخچهٔ غیرقابل‌تغییر.
- بررسی نشده/ناتیفای: promotion خودکار/policy، scheduler، provenance در تصمیم‌ها. بعدی/ناتیفای.
- commit: `TBD`.