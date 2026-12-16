# Lesson: /api/symbols returns `symbol`, the settings UI expected `mt5_symbol`

- date: 2026-12-16
- task: T2.3/T4 — authenticated browser walk, settings page
- outcome: success
- evidence: authenticated walk showed `/settings` with "خطای دریافت تنظیمات نماد"; live fetch revealed `/api/symbols` returns `[{id, symbol, display_name, ...}]` and `GET /api/symbols/BTCUSD_l/settings` returned 404 only because the UI built `/api/symbols//settings` (row.symbol undefined). After changing the type/options/initial value to `symbol`, the form loaded with all four symbols and 15/15 web tests passed; build green.
- root_cause: the client assumed a field name from an older contract (`mt5_symbol`) that the API never returned; the smoke test fixture repeated the same wrong field, so the suite stayed green while the real page 404'd.
- lesson: verify the real API payload shape in the running app before trusting a fixture or a type; a UI error state can hide a contract mismatch, and a mock that mirrors the bug keeps the suite green. Prefer one shared type/mapper for symbol rows across pages.
- action: use `symbol` in Settings and keep the smoke fixture aligned; add a settings-page assertion that the symbol select is populated from the real field; any new consumer must check `/api/symbols` shape.
- status: applied
- review: self/2026-12-16

## جزئیات

- صفحهٔ settings: `SymbolRow.symbol`، `rows[0].symbol` و option value/text اصلاح شد؛ فیکر smoke هم `symbol` شد.
- شاهد: ۱۰ route احراز هویتشده بدون رشتهٔ خطا؛ reload overview سالم؛ 15/15 vitest؛ build سبز.
- commit: `0051f57`.