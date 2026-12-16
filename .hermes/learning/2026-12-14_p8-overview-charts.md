# Lesson: dashboard overview, charts, and positions/orders (P8-T2)

- date: 2026-12-14
- task: P8-T2 — overview, charts, positions/orders
- outcome: success
- evidence: `pytest backend/tests/test_dashboard_api.py -q` -> 3 passed؛ full suite -> 169 passed؛ `npm run build` exit 0؛ `npm test` -> 3/3؛ commit `TBD`.
- root_cause: not_applicable
- lesson: Add read-only dashboard endpoints (`/api/positions`, `/api/orders`, `/api/equity` with an equity curve from closed trades, `/api/bars`) rather than mocking in the frontend. PaperTrade requires `created_at`, and closed trades need `exit_time`/`exit_price` (NOT NULL) — seed those in API tests. FastAPI keyword-only `*, db: DbSession` is needed once other params have defaults. Dependency overrides leak between test modules; install/replace per fixture and restore. Frontend: hooks must be called in a stable order — `chartSymbol` depends on the `symbols` memo, so derive it after the memo. Tests need `cleanup` in setup when modules share the DOM; `findByTestId` for async chart data. Keep charts dependency-free SVG for this milestone.
- action: P8-T3 strategies/code/backtest/optimization workflows. No live trading; no real MT5/Postgres integration.
- status: applied
- review: self/2026-12-14

## جزئیات

- چه اتفاق افتاد: routes/dashboard.py (positions/orders/equity/bars) + main include + test_dashboard_api.py (۳ تست) + Overview (polling/filters/cards/tables/SVG charts) + Charts.tsx + smoke tests (۳) + build/tests.
- چرا: پلن P8-T2 خواست overview، نمودار، پوزیشن/سفارش و polling/فیلتر.
- بررسی نشده/ناتیفای: نمودارهای با کتابخانهٔ حرفهای/حرکت زندهٔ واقعی و MT5/Postgres integration (not verified). بعدی/ناتیفای.
- commit: `TBD`.
