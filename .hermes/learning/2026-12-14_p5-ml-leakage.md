# Lesson: leakage-safe features/labels/split (P5-T1)

- date: 2026-12-14
- task: P5-T1 — ML features, labels, and time-series split without leakage
- outcome: success
- evidence: `pytest backend/tests/test_ml_no_leakage.py -q` -> 9 passed؛ full suite -> 93 passed؛ commit `TBD`.
- root_cause: not_applicable
- lesson: every feature must be trailing (min_periods=1) so row t never reads a later bar; `future_shuffle` after a cutoff is a cheap causality probe. Labels use `close[t+horizon]` only, NaN when the forward window is incomplete. Splits need `gap = purge + embargo` between segments and must reject configs that leave no test rows.
- action: P5-T2 (training with size guard and walk-forward). No live trading; keep fitting scalers/selectors on train only.
- status: applied
- review: self/2026-12-14

## جزئیات

- چه اتفاق افتاد: ساخت `ml/features.py`، `ml/label.py`، `ml/split.py`، `ml/__init__.py`، افزودن `"."` به pythonpath در pyproject و `test_ml_no_leakage.py` با ۹ تست.
- چرا: پلن P5-T1 نیاز به ابزارهای بدون لوور قبل از آموزش مدل داشت.
- بررسی نشده/ناتیفای: آموزش مدل، artifact، registry، scheduler، provenance. بعدی/ناتیفای.
- commit: `TBD`.