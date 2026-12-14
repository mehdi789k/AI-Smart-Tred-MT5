# Lesson: بهینهسازی walk-forward با عدم look-ahead (P3-T4)

- date: 2026-12-14
- task: P3-T4 — walk-forward optimizer with purge/embargo, IS/OOS windows, parameter grid, metric selection
- outcome: success
- evidence: `pytest backend/tests/test_optimizer.py -q` -> 3 passed؛ full suite -> 55 passed؛ commit `4780189`; deterministic grid, insufficient bars, OOS metric selection.
- root_cause: not_applicable
- lesson: در بهینه‌سازی walk-forward، IS برای آموزش/اعتبارسنجی نیست، بلکه برای ثابت کردن پارامتر در OOS است؛ انتخاب بر اساس متریک OOS انجام شود؛ purge/embargo برای جلوگیری از look-ahead بین پنجرهها ضروری است؛ شبکه پارامترها را از استراتژی بگیر و با itertools.product بساز.
- action: P4-T1 را با گیت ریسک/اجرا و تست محدودیت شروع کن.
- status: applied
- review: self/2026-12-14

## جزئیات

- چه اتفاق افتاد: `services/optimizer/run.py` با `OptimizerConfig`، `WindowResult`، `OptimizerResult` و `optimize_walk_forward` ساخته شد؛ 3 تست سبز شد.
- چرا: پلن P3-T4 نیاز به بهینه‌سازی بدون look-ahead و انتخاب بر اساس OOS داشت.
- بررسی نشده/ناتیفای: API/DB برای بهینه‌سازی، Postgres، integration MT5؛ اینها بعدی/ناتیفای.
- commit: `4780189` feat: add walk-forward optimizer.