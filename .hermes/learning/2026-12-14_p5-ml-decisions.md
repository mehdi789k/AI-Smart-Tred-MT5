# Lesson: ML inference and decision provenance (P5-T5)

- date: 2026-12-14
- task: P5-T5 — inference, provenance, decisions table
- outcome: success
- evidence: `pytest backend/tests/test_ml_decision_provenance.py -q` -> 3 passed؛ full suite -> 117 passed؛ commit `TBD`.
- root_cause: not_applicable
- lesson: inference should fail closed and explicitly — no active model or a schema mismatch becomes `ml_evaluated=false` + `ml_filtered`, never a silent default and never a disagreement. Persist model id/version with the decision so provenance is auditable, and count disagreements only over evaluated rows. SQLite naive datetimes again required tz-normalization in prior work; keep comparisons tz-aware.
- action: P5-T6 (OOS value comparison). No live trading; no API exposure yet.
- status: applied
- review: self/2026-12-14

## جزئیات

- چه اتفاق افتاد: migration 0009 (جدول decisions با ستونهای provenance) + `backend/app/services/ml/decision.py` (predict_artifact/predict_active/record_decision/count_disagreements) + facade `ml/predict.py` + `test_ml_decision_provenance.py` (۳ تست).
- چرا: پلن P5-T5 خواست استنتاج با نسخهٔ فعال و ذخیرهٔ provenance روی تصمیمها، با رفتار fail-closed بدون مدل.
- بررسی نشده/ناتیفای: API برای ثبت/مشاهدهٔ تصمیمها، اسکورینگ دستهای/زمانبندیشده. بعدی/ناتیفای.
- commit: `TBD`.