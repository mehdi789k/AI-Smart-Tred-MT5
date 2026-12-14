---
name: mt5-data-ingest
description: دریافت و نرمالسازی کندلهای MT5 با watermark و تازگی.
version: 0.1.0
author: Mehdi Karimiyan, Hermes Agent
license: MIT
platforms: [windows]
metadata:
  hermes:
    tags: [mt5, ingest, postgres, time, watermark]
---

# دریافت و نرمالسازی دادهٔ MT5

## When to Use

- فاز P1 (DB/نماد/whitelist/ingest) و هر تغییر در adapter، time/UTC، fetch، upsert، watermark، freshness یا sync API.
- وقتی دادهٔ کندل/شکاف/تازگی/خطای sync بررسی میشود.
- **Not for:** منطق استراتژی/بکتست/ML یا ریسک/اجرا؛ آن اسکیلهای مربوطه را ببین.

## Prerequisites / Read First

- برنامهٔ پلن، ADR MT5، مدل `bars`/`data_sync_state`، تنظیمات زمان/دیتابیس.
- `FakeMT5` و تستهای موجود؛ integration فقط با `RUN_MT5_INTEGRATION=1` و دمو.
- Baseline: تست/build قبلی و شکستهای پیشین. تستهای این اسکیل به DB زنده/وام وصل نشوند.

## Procedure

1. **قرارداد adapter:** `Protocol` با `initialize/shutdown/account_info/symbol_info/copy_rates_range/positions_get/orders_get/history_deals_get/order_check/order_send` (مجموعهٔ لازم). Dataclassهای ساده (`Rate`, `SymbolInfo`, `AccountInfo`). `FakeMT5` دادهٔ تعینی/مرتب برمیگرداند.
2. **زمان:** برای هر اتصال/نماد `server_offset_minutes` نگه دار؛ server→UTC صریح. پنجرهٔ درخواست را server-time بزن، برگشتی را UTC کن، اول/آخر را با پنجرهٔ درخواست تطبیق بده. اگر نخواند، پنجره را جابهجا و دوباره (حداکثر ۲ بار)؛ بعد خطای صریح. جابهجایی بزرگ را re-key/upsert کن، نه update درجا.
3. **اعتبارسنجی نماد:** وجود/تطبیق case-insensitive، trade mode، امکان سفارش، `contract_size`/min/max/step. افزودن دوباره idempotent؛ نماد نامعتبر خطای صریح (نه `no_signal`).
4. **دریافت/نگهداری:** بازهها را تکهپارچه کن؛ batch/COPY ۵k-۵۰k ردیف؛ upsert بر اساس `(symbol_id, timeframe, utc_time)`؛ watermark بهازای نماد/TF بعد از commit داده؛ overlap کوتاه ۱-۲ کندل؛ rate limit/backoff؛ backfill بدون بازRefresh کامل.
5. **وضعیت/تازگی:** `last_utc`, `last_success_at`, counts, status/error؛ سن آخرین کندل با انتظار TF مقایسه؛ stale صریح. دادهٔ کهنه برای سفارش زنده ممنوع؛ paper هشدار/مکث بر اساس سیاست. `/health` نباید تازگی DB را جعلی تأیید کند.
6. **کیفیت داده:** تکراری/نامرتب/شکاف/مرز ناقص/تغییر نماد یا TF. تعداد کندل مورد انتظار را چک کن؛ شکاف/خطا را لاگ و هشدار بده؛ recover با overlap/backfill، نه حذف بیتوجه داده.
7. **API:** `POST /api/sync/bars` (symbol/TF/range اختیاری) و `GET /api/data/status`؛ خطا 4xx/422 با دلیل؛ correlation id در لاگ. sync تکراری idempotent باشد.
8. **تستها:** time conversion/boundary/re-fetch/upsert duplicate/watermark error/invalid symbol/freshness. Integration جدا و skip پیشفرض.

## Invariants

- بدون whitelist/نماد فعال، ارزیابی/دریافت نکن؛ خطا صریح ثبت شود.
- watermark فقط بعد از commit داده جلو برود؛ خطا watermark را جلو نمیفرستد.
- تکرار یک کندل باید idempotent باشد (upsert، نه ردیف دوم).
- زمان/server offset/DST فرض نشود؛ داده/تست کنترل شود.
- هیچ تستی به DB زنده/وام/حساب زنده وصل نشود؛ integration skip سبز جعلی نباشد.
- `contract_size` برچسب نیست؛ در محاسبهٔ پول/ریسک بخشی از داده/سیاست است.

## Verification

- `pytest backend/tests/test_timeutil.py backend/tests/test_ingest_bounds.py backend/tests/test_ingest_upsert.py backend/tests/test_sync_api.py -q` (نامها مطابق پروژه).
- شاهد: command → passed/failed/ساختار خروجی؛ اگر integration اجرا نشد، `skipped` با دلیل؛ اگر شکست، علت و فایل/تست.
- تغییر رفتار: تست اول (RED) → کمترین تغییر → suite کامل. اگر move/تغییر import/startup است: suite/build کامل و revert در صورت شکست.
- گزارش: چه تغییر کرد، چه شاهدی، چه چیزی ناتیفای (مثلاً integration live).