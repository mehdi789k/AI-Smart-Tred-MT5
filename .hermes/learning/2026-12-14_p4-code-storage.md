# Lesson: ذخیره کد استراتژی در نسخهها (P4-T3)

- date: 2026-12-14
- task: P4-T3 — strategy code upload/download/diff API
- outcome: success
- evidence: `pytest backend/tests/test_custom_api.py -q` -> 7 passed؛ full suite -> 79 passed؛ commit `d97d4e4`.
- root_cause: not_applicable
- lesson: migration 0004 adds nullable `strategy_versions.code`; upload to version > current creates that version and bumps `strategy.version`, upload to current/older updates in place. Never compile/execute on upload (tests store invalid syntax). Diff via `difflib.unified_diff` split into added/removed lines; missing code must be 404, not empty string.
- action: P4-T4 (security/ownership) یا P5 ML را انتخاب کن؛ no live trading.
- status: applied
- review: self/2026-12-14

## جزئیات

- چه اتفاق افتاد: `code_service.py` با `upload_code`/`download_code`/`diff_codes` و سه route در `strategies.py` ساخته شد؛ ۷ تست سبز شد؛ migration 0004 اعمال شد.
- چرا: پلن P4-T3 برای ذخیره/دانلود/diff کد استراتژی در نسخهها نیاز داشت.
- بررسی نشده/ناتیفای: Monaco/UI وب، احراز هویت/مالکیت، اجرای بکتست روی کد آپلودشده، تاریخچه git. بعدی/ناتیفای.
- commit: `d97d4e4` feat: add strategy code upload/download/diff API.