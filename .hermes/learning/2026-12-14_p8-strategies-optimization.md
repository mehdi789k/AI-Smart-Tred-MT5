# Lesson: strategy/backtest/optimization dashboard workflows (P8-T3)

- date: 2026-12-14
- task: P8-T3 — strategies, code, backtests, optimization
- outcome: success
- evidence: `pytest backend/tests/test_optimizer_api.py -q` -> 2 passed؛ full suite -> 171 passed؛ `npm run build` exit 0؛ `npm test` -> 4/4؛ commit `TBD`.
- root_cause: not_applicable
- lesson: Reuse existing strategy/backtest services behind thin read/write endpoints (`/api/optimize`) rather than implementing optimization in the browser. Bar seeds need `created_at`/exit fields for closed trades; optimizer endpoint returns only scalar/window summaries because `WindowResult.all_metrics` contains frozensets and is not JSON-safe. Dependency overrides must be installed/restored per fixture. Frontend: forms need complete payloads (datetime-local -> ISO, numeric strings -> Number) and code/execution-check endpoints use query parameters, not JSON. The optimization form submit is not covered by a browser test; the page is smoke-rendered only.
- action: P8-T4 ML/scoring/risk/live-approval views. No live trading; no real MT5/Postgres integration.
- status: applied
- review: self/2026-12-14

## جزئیات

- چه اتفاق افتاد: schemas/optimizer.py + routes/optimizer.py (/api/optimize) + test_optimizer_api.py (۲ تست) + pages/Strategies.tsx و pages/Optimization.tsx + App/Layout routes + smoke (۴ تست) + build/tests.
- چرا: پلن P8-T3 خواست workflows استراتژی/کد/بکتست/بهینه‌سازی با API و UI.
- بررسی نشده/ناتیفای: اجرای واقعی بکتست/بهینه‌سازی با MT5/Postgres و submit کامل فرم بهینه‌سازی در browser test (not verified). بعدی/ناتیفای.
- commit: `TBD`.
