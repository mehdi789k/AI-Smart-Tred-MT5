# ADR 0001: اتصال به MetaTrader 5 از طریق پکیج پایتون

- **تاریخ:** ۲۰۲۶-۱۲-۱۴
- **وضعیت:** Accepted (پایهٔ طراحی؛ اتصال واقعی ترمینال در این محیط تست نشده)
- **دومخاطب:** پیادهساز backend/worker، تستها، بهرهبردار
- **مستندات consulted:** صفحهٔ Python Integration در MQL5 Reference و نمونهٔ اتصال/دادهٔ آن.

## ۱. زمینه

پروژه باید دادهٔ کندل/تیک و وضعیت حساب/سفارش/پوزیشن را از MetaTrader 5 بخواند و در آینده سفارش/بستن را ارسال/همتراز کند. بستهٔ `MetaTrader5` برای ویندوز و با اتصال به ترمینال باز/واردشده طراحی شده و مکانیک آن در کانتینر ساده نیست.

محیط فعلی:

- Windows 11، Python 3.14.10، `MetaTrader5==5.0.6231` (wheel `cp314`) نصب و import موفق.
- ترمینال MT5/حساب در این محیط در دسترس نیست؛ بنابراین `initialize()` واقعی و سفارش واقعی **تست نشده** است.
- PostgreSQL محلی در دسترس است، اما اطلاعات ورود/دیتابیس در `.env` تنظیم نشده؛ `/ready` با پیشفرض DB 503 و با SQLite موقت 200 است (smoke).
- صفحات تخصصی توابع (initialize/order_send/copy_rates_range) با استخراج خودکار `403` دادند؛ ADR بر اساس صفحهٔ اصلی مستندات/فهرست توابع/نمونهٔ رسمی نوشته شد. موارد نیازمند تأیید در ستون «نیازمند آزمایش» هستند.

## ۲. تصمیم

1. **Adapter جدا:** یک `Protocol`/پورت برای اتصال MT5 و دو پیادهسازی: `FakeMT5` (تست) و `MT5Real` (ویندوز/ترمینال). API/داشبورد هرگز مستقیماً ترمینال را صدا نزنند؛ worker/adapter مالک اتصال است.
2. **واقعی فقط در میزبان ویندوز:** ترمینال MT5 باز/ورودشده، نسخهٔ پایتون/بستهٔ سازگار، و یک حساب/ترمینال در هر هستهٔ اجرا. برای چندحساب، هاست/ترمینال جدا و هماهنگکنندهٔ مرکزی (بعدی).
3. **paper-first:** پیشفرض paper؛ سفارش زنده فقط با approval/گیت/ریسک و مسیر سفارش، نه از این ADR.
4. **تست/hermetic:** unit tests با `FakeMT5` و DB موقت؛ integration جدا با مارک و `RUN_MT5_INTEGRATION=1` و دمو/آزمایشی؛ CI عادی سفارش زنده ارسال نمی‌کند.
5. **خطا/نامعلوم:** خطای شبکه/timeout نتیجهٔ نامعلوم است؛ ابتدا positions/orders/history را همتراز کن؛ fill => filled/تیک/دولت، بدون fill => unknown/هشدار/ممنوعیت retry تا همتراز. `last_error` را لاگ کن، ولی آن را تنها شاهد نگیر.

## ۳. آنچه مستند/تأیید شده است

| مورد | وضعیت | نکته/شاهد |
|---|---|---|
| نصب/آپدیت بسته | مستند | `pip install MetaTrader5` / `--upgrade` |
| import بسته در Python 3.14 | تأییدشده در محیط | `MetaTrader5==5.0.6231`، `cp314`، import ok |
| `initialize`/شutdown | مستند | ارتباط با ترمینال/بستن اتصال؛ در محیط واقعی تست نشده |
| `account_info`/terminal_info | مستند | اطلاعات حساب/ترمینال/نسخه؛ واقعی تست نشده |
| `symbols_get`/symbol_info/symbol_select | مستند | فهرست/تفاصیل/انتخاب نماد در MarketWatch؛ واقعی تست نشده |
| `copy_rates_range`/from/from_pos | مستند | کندل در بازه/از تاریخ/از ایندکس؛ نمونه با `datetime`/TIMEFRAME |
| `copy_ticks_*` | مستند | تیک/تایم‌فریم tick؛ اختیاری برای دقت بیشتر |
| `orders_get`/positions_get/history_orders_get/history_deals_get | مستند | سفارش/پوزیشن/سفارش/دولت تاریخ؛ پایهٔ همترازی |
| `order_check`/order_send | مستند | بررسی کفایت/ارسال درخواست؛ واقعی/سفارش زنده تست نشده |
| `order_calc_margin`/order_calc_profit | مستند | محاسبهٔ مارجین/سود با ارز حساب؛ پایهٔ سایز/ریسک |
| `version`/last_error | مستند | نسخه/خطای آخر؛ لاگ/تشخیص |

نمونهٔ رسمی: `initialize`، `terminal_info`، `version`، `copy_ticks_from/range`، `copy_rates_from/from_pos/range`، `shutdown`؛ دادهها tupleها و زمان ثانیه است. مستندات نمونه Python 3.8 ذکر میکند، اما بستهٔ نصبشده روی 3.14 (cp314) import شد.

## ۴. آنچه نیازمند آزمایش/تأیید است

- `initialize()` با ترمینال/حساب/سرور واقعی؛ خطا/لاگ/پنجرهٔ ورود؛ آیا ترمینال باید بالاتر از پروسه باشد.
- مبنای زمان: server time/timezone/DST، تبدیل server→UTC، مرزهای `copy_rates_range`، خالی/نادرست/نبود داده؛ retry و re-key.
- نام نماد/پسوند بروکر، symbol_select، trade mode/contract size/min/max/step، سشن/تعطیلات.
- `order_check`/order_send: ساخت درخواست/فیلدهای اجباری، `magic`/comment، market/limit/both، partial fill، reject/cancel، timeout.
- همترازی: positions/orders/history بعد از timeout/خطا؛ ticket/deal؛ closed/duplicate؛ retry.
- همزمانی: چند فرآیند/ترد به یک ترمینال/حساب؛ محدودیت API/terminal؛ قفل writer.
- نسخهٔ ترمینال/بسته و تغییرات API؛ Python 3.14 wheel (در این محیط نصب شد، ولی اتصال واقعی نه).
- صفحات تخصصی 403 برای استخراج خودکار؛ تأیید دستی/مستند نسخهٔ همخوان.

## ۵. قرارداد پیشنهادی adapter

```text
initialize(config) -> bool/result
shutdown() -> None
version() / last_error()
account_info() / terminal_info()
symbols_total() / symbols_get() / symbol_info(name) / symbol_select(name)
copy_rates_range(symbol, timeframe, start_utc, end_utc) -> ordered bars/empty/error
copy_rates_from / copy_rates_from_pos (اگر لازم)
copy_ticks_* (اختیاری)
orders_get(symbol/ticket) / positions_get(symbol/ticket)
history_orders_get / history_deals_get(range/filter)
order_check(request) -> result
order_send(request) -> result/reconciliation handle
```

قواعد:

- خروجی/خطا را تایپ کن؛ `None`/empty را با خطا/وضعیت صریح تفکیک کن.
- زمان ورودی/خروجی را با offset/UTC کنترل کن؛ فرض نکن server time است.
- همهٔ فراخوانیها با correlation id/لاگ ساختارمند؛ بدون راز/کد امنیتی.
- `FakeMT5` دادهٔ تعینی/مرتب/تکرارپذیر بدهد؛ تستها به ترمینال/وام زنده وصل نشوند.
- `MT5Real` فقط در worker/هایست ویندوز؛ API/داشبورد read-only/درخواستدهنده.

## ۶. پیامدها

- وابستگی به ویندوز/ترمینال/حساب؛ مقیاس افقی ساده نیست؛ برای چندحساب، هاست/ترمینال جدا.
- تست واحد سریع/هرمتغیر؛ integration کند/شرطی و فقط دمو/آزمایشی.
- ریسک سفارش زنده از این لایه جدا/گیتشده است؛ adapter نباید gate را دور بزند.
- بکاپ/لاگ/آزمایش integration باید بتوانند «not verified» را صادق گزارش کنند.

## ۷. تست/اعتبارسنجی

- Unit: `FakeMT5` برای initialize/shutdown/account/symbol/rates/orders/positions/history؛ مرتب بودن/خالی/خطا/تکرار.
- Integration: `@pytest.mark.integration`، پیشفرض skip؛ با `RUN_MT5_INTEGRATION=1` و حساب دمو؛ `initialize` bool، `account_info` non-null، rates ordered/bounds، symbol validation؛ بدون ارسال سفارش زنده.
- اگر ترمینال/حساب نبود: `skipped`/block با دلیل، نه سبز جعلی.
- بعد از تغییر adapter: suite کامل + integration جدا + lint/build (اگر رفرانسی) + مستند/ADR بهروز.

## ۸. مرجعها

- `https://www.mql5.com/en/docs/python_metatrader5` (فهرست توابع/نمونه)
- صفحات تخصصی `mt5initialize_py`، `mt5ordersend_py`، `mt5copyratesrange_py` (در این محیط 403 برای استخراج خودکار)
- نصب/نسخه: `MetaTrader5==5.0.6231`، Python 3.14.10، Windows 11
- برنامه/ADRهای بعدی: اتصال واقعی/همترازی/مجوز زنده.