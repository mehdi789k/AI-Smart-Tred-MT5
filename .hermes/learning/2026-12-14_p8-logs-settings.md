# Lesson: logs and settings dashboard views (P8-T5 partial)

- date: 2026-12-14
- task: P8-T5 — logs/settings, backup/restore pending
- outcome: partial
- evidence: `npm run build` exit 0؛ `npm test` -> 6/6؛ full backend suite -> 171 passed؛ commit `TBD`.
- root_cause: not_applicable
- lesson: Logs/settings can reuse existing read endpoints (`/api/backtests`, `/api/orders`, `/api/symbols`, `/api/symbols/{symbol}/settings`) without new backend work. Backup/restore still needs dedicated API routes/UI (manifest/checksum/restore warning) — do not claim it done. Keep language selection in localStorage for now; a global settings API is still pending.
- action: add backup/restore API/UI (staging only, no production restore) and final verification. No live trading.
- status: partial
- review: self/2026-12-14

## جزئیات

- چه اتفاق افتاد: pages/Logs.tsx (فیلتر/جدول بکتست و سفارش) و pages/Settings.tsx (تنظیمات نماد + زبان) + routes/App/Layout + smoke (۶ تست) + build.
- چرا: پلن P8-T5 خواست لاگ/تنظیمات و بکاپ/رستور.
- بررسی نشده/ناتیفای: بکاپ/رستور endpoint/UI و integration MT5/Postgres (not verified). بعدی/ناتیفای.
- commit: `TBD`.
