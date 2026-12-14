# Lesson: API استراتژی، نسخهگذاری و payload کامل (P2-T4)

- date: 2026-12-14
- task: P2-T4 — CRUD/مشخصات/نسخهها/API استراتژی
- outcome: success
- evidence: `pytest backend/tests -q -m "not integration"` -> 36 passed؛ `test_strategy_api.py` -> 6 passed؛ migration 0002 و unique constraint در SQLite؛ `/api/meta` چهار type را برمیگرداند؛ PATCH ناقص 422، نوع ناشناس/پارامتر نامعتبر 422، ویرایش کامل نسخه 2 را میسازد؛ commit `d1a76a0`.
- root_cause: not_applicable
- lesson: PATCH را full-payload نگه دار تا partial update نگوید؛ payload ناقص را 422 کن نه merge؛ `validate_params` استراتژی هم باید به `StrategyValidationError` تبدیل شود وگرنه 500 میدهد؛ `StrategyVersionResponse` نیاز به `from_attributes=True` دارد. Auth/execution/بکتست هنوز پیوند نیافته.
- action: P2-T5 را با persistence run/معاملات/assumptions شروع کن؛ بعد auth/authorization.
- status: applied
- review: self/2026-12-14

## جزئیات

- چه اتفاق افتاد: مدلها و migration 0002، schemaها، service، route `/api/strategies` و `/api/meta` اضافه شد؛ تست API/نسخه/422/حذف نوشته شد.
- چرا: پلن P2-T4 نیاز به CRUD استراتژی و تاریخچهٔ تغییر معنیادار بدون patch ناقص داشت.
- بررسی نشده/ناتیفای: Postgres 0002 اجرا نشد (SQLite Alembic موفق)، auth/authorization، اجرای استراتژی در بکتست، SL/TP؛ اینها بعدی/بعدیاند.
- commit: `d1a76a0` feat: add strategy CRUD API with version history.