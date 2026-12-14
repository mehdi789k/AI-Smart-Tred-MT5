# Lesson: registry استراتژی و چهار استراتژی بومی (P2-T3)

- date: 2026-12-14
- task: P2-T3 — BaseStrategy/registry و SMA/RSI/MACD/Donchian
- outcome: success
- evidence: `pytest backend/tests -q -m "not integration"` -> 30 passed؛ `test_strategy_registry.py` -> 7 passed؛ چهار kind ثبت شده، SMA صعودی buy، نزولی با allow_short=false بدون sell، با true sell، مقیاس قیمتی سیگنالها را حفظ میکند، پارامتر نامعتبر رد میشود؛ commit `0341060`.
- root_cause: not_applicable
- lesson: registry باید بر اساس kind کار کند و استراتژیها فقط کندلهای بسته را بخوانند و سری کامل سیگنال برگردانند؛ SMA فعلی فیلتر fast/slow است، نه crossover واقعی؛ API/نسخه/پایداری و SL/TP هنوز پیوند نیافتهاند.
- action: P2-T4 را با CRUD/مشخصات/نسخهها و اعتبارسنجی نوع ناشناس شروع کن؛ بعد P2-T5 API بکتست و ذخیره.
- status: applied
- review: self/2026-12-14

## جزئیات

- چه اتفاق افتاد: `base.py`, `registry.py` و ماژولهای `sma/rsi/macd/donchian` اضافه شد؛ تست registry/ساختار/مقایسه/مقیاس/اعتبارسنجی نوشته شد و 7 تست سبز شد.
- چرا: پلن P2-T3 به یک رجیستری قابل استفاده در API و بکتست و استراتژیهای بومی بدون hardcode نماد/قیمت نیاز داشت.
- چه چیزی بررسی نشد/ناتیفای: API استراتژی/نسخهها، دیتابیس، SL/TP داخل کندل و اتصال به بکتست؛ اینها P2-T4/P2-T5/بعدی هستند.
- اقدام بعدی: P2-T4 با `test_strategy_api.py`؛ مدل/میکریشن/مسیر CRUD و `/api/meta`؛ بعد P2-T5 با engine/costs فعلی.

## Commitها

- `0341060` feat: add strategy registry and four built-in strategies