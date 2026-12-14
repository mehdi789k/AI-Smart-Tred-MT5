# Lesson: پایداری اجرای بکتست و منحنی/معاملات (P2-T5)

- date: 2026-12-14
- task: P2-T5 — POST/GET backtest runs with trades, equity curve, assumptions
- outcome: success
- evidence: `pytest backend/tests -q -m "not integration"` -> 41 passed؛ `test_backtest_api.py` -> 5 passed؛ migration 0003 و جداول جدید در SQLite؛ commit `94fd1ac`؛ ایزولاسیون DB تستها `3395b85`.
- root_cause: not_applicable
- lesson: dependency های DB را بین ماژولهای تست جدا کن، چون کلید `app.dependency_overrides` تابع `get_db` مشترک است و یک override می‌تواند هر دو route را عوض کند؛ دادههای پشتیبان/معاملات/منحنی را با run ذخیره کن و metrics را صریح ثبت کن؛ اجرای sync است و metrics کامل/حذف/خروجی هنوز پیوند نیافتهاند.
- action: P3-T1 metrics (net profit/expectancy/PF/drawdown/...) را با تست اضافه کن؛ بعد export/delete/optimization.
- status: applied
- review: self/2026-12-14

## جزئیات

- چه اتفاق افتاد: مدلها و migration 0003، schemaها، service و `/api/backtests` اضافه شد؛ POST run، GET list/detail، ذخیره معاملات/منحنی/assumptions؛ تست 5 موردی با موفقیت/بازه بدون کندل/سیگنال خارجی/هزینه نامعتبر/استراتژی ناموجود.
- چرا: پلن P2-T5 نیاز به اجرای پایدار بکتست و عدم افتادن داده/متریک جعلی داشت.
- بررسی نشده/ناتیفای: Postgres 0003 (SQLite Alembic موفق)، auth، حذف/خروجی، اجرای غیرهمزمان، metrics کامل؛ اینها P3/بعدی.
- commit: `94fd1ac` feat: persist backtest runs, trades, and curves.