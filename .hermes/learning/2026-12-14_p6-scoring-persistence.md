# Lesson: scoring snapshots and weight audit (P6-T2)

- date: 2026-12-14
- task: P6-T2 — persist scoring snapshots and weight changes
- outcome: success
- evidence: `pytest backend/tests/test_scoring_persistence.py -q` -> 4 passed؛ full suite -> 129 passed؛ commit `TBD`.
- root_cause: not_applicable
- lesson: snapshots must store the flattened weights and full component map (not references), so later weight changes cannot rewrite history; audit the previous flat weights in the same row. Enforce list limits at the query layer (1..200) and map weight-validation errors to 422. Reconstructing group shares from flat weights on read keeps `GET /weights` consistent with the audit without storing duplicates.
- action: P6-T3 (strategy/ML score separation and transparency). No live trading; scoring is not an execution path.
- status: applied
- review: self/2026-12-14

## جزئیات

- چه اتفاق افتاد: migration 0010 (score_snapshots/score_weight_changes) + `backend/app/models/scoring.py` + `backend/app/services/scoring_persistence.py` + schemas + route `GET/POST /api/scores`, `GET/POST /api/scores/weights` + ثبت در main + `test_scoring_persistence.py` (۴ تست).
- چرا: پلن P6-T2 خواست snapshot غیرقابلتغییر، تنظیم وزن با audit و API محدودکننده.
- بررسی نشده/ناتیفای: صفحهٔ مقایسهٔ UI، اعمال retroactive وزن (عمداً توصیف نمیشود). بعدی/ناتیفای.
- commit: `TBD`.