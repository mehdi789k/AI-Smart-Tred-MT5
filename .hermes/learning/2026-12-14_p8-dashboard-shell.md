# Lesson: dashboard shell, routing, and authentication (P8-T1)

- date: 2026-12-14
- task: P8-T1 — dashboard shell, routing, authentication
- outcome: success
- evidence: `npm run build` -> exit 0 (tsc + vite build); `npm test` -> 2/2 smoke tests passed; commit `TBD`.
- root_cause: not_applicable
- lesson: Scaffold a minimal Vite+React+TS+Tailwind app in `web/` and keep tests with a mocked API (`vi.mock("./api/client")`) so routes render without a backend. Shared module mocks must use `vi.hoisted` before the mock factory. Auth currently expects `/api/auth/login` and `/api/auth/me`, which the backend does not implement yet — document the contract and flag it rather than faking a real session. Token in localStorage is acceptable for a paper shell only; httpOnly cookie is preferred once backend auth exists. Keep the frontend free of secrets and live trading.
- action: P8-T2 (overview/charts/positions/orders). No live trading; auth backend still pending.
- status: applied
- review: self/2026-12-14

## جزئیات

- چه اتفاق افتاد: web/ Vite+React+TS+Tailwind، AuthProvider/login/me، Layout، صفحات login/overview/placeholders، تست vitest 2 مورد، README با قرارداد API، build و تست سبز.
- چرا: پلن P8-T1 خواست اسکلت داشبورد با routing/layout/auth/smoke.
- بررسی نشده/ناتیفای: backend /api/auth/login و /api/auth/me پیاده نشده؛ smoke mock میکند؛ اجرا واقعی با backend واقعی باقی است. بعدی/ناتیفای.
- commit: `TBD`.