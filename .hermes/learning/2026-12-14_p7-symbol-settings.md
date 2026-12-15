# Lesson: per-symbol settings with merge-safe partial updates (P7-T3)

- date: 2026-12-14
- task: P7-T3 — per-symbol execution settings
- outcome: success
- evidence: `pytest backend/tests/test_symbol_settings.py -q` -> 6 passed؛ full suite -> 148 passed؛ commit `TBD`.
- root_cause: not_applicable
- lesson: partial updates must merge onto the current row and validate the merged result, not the patch alone — otherwise an invalid combination slips through. Overnight sessions need an explicit flag (end <= start allowed only then), and `both` needs a timeout. Model JSON needs an explicit type/default; a plain `Mapped[list[int]]` on JSON worked here, but keep the explicit `JSON` type when columns are added by migration. Dependency overrides keyed by the imported `get_db` function are shared across routers, so tests must install/replace the override per fixture and restore it (a stale override from another test caused 404s only in the full-suite run).
- action: P7-T4 (paper execution state machine). No live trading; settings are not an execution path.
- status: applied
- review: self/2026-12-14

## جزئیات

- چه اتفاق افتاد: migration 0012 (ستهای تنظیمات نماد) + model/سکهمای `symbol_settings` + service (validate/patch/replace) + routes GET/PATCH/PUT + test_symbol_settings.py (۶ تست) + fixture برای override درست.
- چرا: پلن P7-T3 خواست تنظیمات per-symbol با اعتبارسنجی سشن/روزها/order type و حفظ فیلدهای فعال در partial update.
- بررسی نشده/ناتیفای: ساخت سفارش از این تنظیمات (P7-T4) و اعتبارسنجی بروکر واقعی برای contract/min/max. بعدی/ناتیفای.
- commit: `TBD`.