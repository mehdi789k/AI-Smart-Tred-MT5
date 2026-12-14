# معماری پلتفرم ترید هوشمند MetaTrader 5

- **تاریخ:** ۲۰۲۶-۱۲-۱۴
- **وضعیت:** اساساً طراحی/بنیان P0؛ کد ترید/اجرا زنده نیست.
- **مرجع:** برنامهٔ اجرا، ADR 0001، سند مقیاس/اجنتها.

## ۱. هدف و دامنه

ساخت پلتفرم پایتون/PostgreSQL/وب که دادهٔ انتخابی کاربر از MT5 را جمعآوری/بهروزرسانی/پردازش کند، بکتست/بهینهسازی/یادگیری ماشین/امتیازدهی انجام دهد، مدیریت سرمایه/ریسک و تنظیمات نماد را کنترل کند و در حالت **paper** (و بعداً live با گیت/تأیید) سفارش بفرستد.

دامنهٔ اولیه: تککاربر/میزی، ویندوز، PostgreSQL محلی، ترمینال MT5 باز/ورودشده برای integration، paper-first. چندکاربر/چندحساب/ابر/میکروسرویس بعدی است.

## ۲. دیاگرام منطقی

```text
MT5 terminal (Windows, logged in)
   │  MetaTrader5 Python package (Real adapter)
   ▼
MT5 adapter (Protocol: FakeMT5 / MT5Real)
   │
   ▼
Ingest worker ──► PostgreSQL
   │                ├── symbols / symbol_settings
   │                ├── bars / data_sync_state
   │                ├── strategies / versions / backtests / trades
   │                ├── ml_models / decisions / risk_state / audit
   │                └── backups / logs
   │
FastAPI API (read/commands, no direct terminal)
   │                │
   │                └── scheduler/worker (ingest, cycles, training, resets, backups)
   │
Dashboard React/TS (fa/en, RTL) ── API (auth/session)
```

- **API:** FastAPI + SQLAlchemy 2 + Alembic + Pydantic. درخواستها/وضعیت را میخواند/نمیشود؛ منطق تکراری در `services`.
- **Worker:** ingest، cycle استراتژی، بکتست/بهینهسازی، آموزش ML، ریزش، بکاپ. یک قطعی API نباید داده/اجرا را کامل متوقف کند (با ایمن/لاگ).
- **MT5 adapter:** `FakeMT5` برای تست؛ `MT5Real` فقط ویندوز/ترمینال/حساب. Writer واحد برای ترمینال/سفارش.
- **Dashboard:** React+TS+Vite، TanStack Query، نمودار/Monaco، i18n fa/en/RTL. بدون راز/تماس مستقیم بروکر/DB.
- **Data:** PostgreSQL با یکتایی `(symbol_id, timeframe, utc_time)`؛ watermark بهازای نماد/TF؛ Alembic.

## ۳. اجزا و مسئولیتها

| لایه | مسئولیت | غیرمسئولیت |
|---|---|---|
| Adapter | اتصال/داده/سفارش/همترازی با MT5 | تصمیم ریسک/گیت زنده |
| Ingest | validate symbol، زمان/UTC، fetch/upsert/watermark/freshness | سیگنال/استراتژی |
| Strategy/Backtest | registry، بدون look-ahead، هزینه/contract size، متریک/optimizer | اجرا/ریسک زنده |
| ML | features/labels/split بدون leakage، artifact/registry/provenance | جانشین مدیریت ریسک |
| Risk/Execution | sizing/reset/settings/paper/live gate/kill switch/reconcile | تغییر مستند/کد بدون تست |
| API | اعتبارسنجی/ورودی/وضعیت/عملیات امن | منطق پرتکرار/اتصال مستقیم |
| Dashboard | مشاهده/کنترل/تنظیم/لاگ/بکاپ | دکمهٔ live بدون gate/تأیید |
| Ops/Backup | backup/manifest/retention/staging restore/لاگ/runbook | تغییر production بدون تأیید |

## ۴. جریان اصلی

```text
sync/whitelist → validate symbol & contract → fetch bars (server→UTC, verify boundaries)
  → upsert + watermark (after commit) → freshness
  → signal on last closed bar → features/ML (optional) → risk/execution policy
  → paper fill OR live approval gate → order_check/order_send → broker fill
  → reconcile positions/deals → trade/audit/logs → dashboard
```

قواعد سخت:

- بدون نماد/whitelist فعال: خطای صریح، نه `no_signal`.
- سیگنال فقط از کندل بستهٔ آخر؛ بدون دادهٔ آینده.
- قبل از live: approval متصل به حساب/سرور/اتصال/هش سیاست + kill switch + ریسک/سیاست؛ هر نبود ⇒ رد/لاگ.
- timeout/خطای شبکه = نامعلوم؛ همترازی قبل از `failed`/retry کور. fill ⇒ `filled`+ticket/deal؛ بدون fill ⇒ `unknown`+هشدار/ممنوعیت retry.
- تغییر نسخه/سیاست نباید ریسک بکتست/آزمونشده را پنهان کند؛ نسخه/پارامتر/سیاست خروج ثبت شود.
- `contract_size` در محاسبهٔ پول/ریسک بخشی است، نه برچسب.

## ۵. گیتهای زنده (جدا از `mode=live`)

1. **Approval:** شیء جدا با `account_login/server/connection_id/policy_hash/approved_by/approved_at`؛ تغییر معنیادار باطل، no-op حفظ. Gate روی مسیر سفارش، نه فقط API.
2. **Kill switch:** مستقل، غیرفعالکردن همهٔ سفارشهای زنده بدون تغییر mode.
3. **تأیید هر سفارش:** اگر فعال، مستقل از kill switch؛ بدون آن ارسال نشود.
4. **Account/connection binding:** approval حساب A نباید حساب B را مجاز کند؛ مغایرت/قطع اتصال => رد.
5. **Reconciliation:** unknown قبل از retry؛ بستن broker-side قبل از time exit؛ رد ردیف closed.
6. **Go-live:** چکلیست OOS/n/DD/هزینه/بکاپ/restore/لاگ/approval؛ هیچ arming خودبهخود؛ ناکافی => paper/disabled.

## ۶. داده/مدل (کلیدی)

`users`, `app_settings`, `symbols`, `symbol_settings`, `bars`, `data_sync_state`, `strategies`, `strategy_versions`, `backtests`, `backtest_trades`, `optimization_runs`, `ml_models`, `ml_training_runs`, `decisions`, `trades`, `broker_sync`, `risk_state`, `risk_events`, `audit_logs`, `backups` (خلاصه؛ جزئیات در پلن).

- `bars` یکتای `(symbol_id, timeframe, utc_time)`؛ upsert؛ watermark بعد از commit.
- `strategy_versions` غیرقابل تغییر؛ هر تغییر معنیادار نسخه/تاریخ/actor.
- `decisions` شامل provenance ML (`ml_side/ml_reason/ml_evaluated/model_id/model_version`)؛ بدون provenance شاهد اختلاف نیست.
- `risk_state/risk_events` قبل/بعد/actor/دلیل؛ daily reset ≠ کل DD/peak.
- `backups` manifest/checksum/scope/retention/restore verification.

## ۷. زمان/امنیت/محدودیتها

- MT5 server time/timezone/DST/نام نماد/پسوند/سشن/تعطیلات باید داده/تست کنترل شود؛ فرض نکن.
- `contract_size` و min/max/step از بروکر؛ حجم با `order_calc_profit/margin`/سیاست؛ رد با دلیل عددی.
- راز/کد امنیتی/اطلاعات کارت در repo/لاگ/فرانت نباشد؛ `.env`/secret manager، رمزنگاری بکاپ/offsite (تصمیم/پیاده بعدی).
- کد سفارشی/پایتون آزاد فقط با ایزوله/opt-in/محدودیت؛ پیشفرض built-in/قالب محدود.
- بکتست پیشبینی است، نه شاهد زنده؛ OOS/walk-forward/purged/embargo و هزینه/فرض صریح.
- Python/MT5: ویندوز/ترمینال/نسخه/بسته؛ Docker daemon فعلی فعال نیست؛ API/worker باید روی میزبان MT5 باشند.

## ۸. مقیاس (خلاصه)

- سقف سخت: ترمینال/حساب/ویندوز؛ مقیاس API/worker فشار ترمینال را کم نمیکند.
- S0: یک کاربر/میزب/paper؛ S1: بیشتر نماد/تاریخ/backtest/ML با queue/partition/retention؛ S2+: چندکاربر/چندحساب/هاست جدا (اختیاری/مؤجّل).
- اندازهگیری/SLO/گلوگاه: تازگی داده، صف/job، API p95، دیسک/بکاپ؛ اول ایندکس/partition/cache/queue، بعد شاردing/میکروسرویس.
- جزئیات: `docs/scaling-and-agents.md`.

## ۹. MVP و خارج از دامنه

**MVP (paper-first):** whitelist/ingest/freshness؛ استراتژی بومی/بکتست/هزینه/contract size/metrics/export/delete؛ walk-forward/apply با حفظ ریسک/خروج؛ استراتژی سفارشی با validation/اجرا ایزوله (یا DSL)؛ ML per symbol/TF با leakage-safe/OOS/provenance؛ امتیازدهی؛ ریسک/سرمایه/تنظیمات نماد/paper execution/gates/reconciliation؛ داشبورد fa/en/RTL با صفحات کلیدی؛ بکاپ/رستور/لاگ/runbook؛ E2E paper.

**بعد از MVP/مؤجّل:** live واقعی با go-live/approval؛ چندکاربر/چندحساب/ابر/میکروسرویس؛ سختسازی کامل کد سفارشی آزاد؛ تحلیل/قابلیتهای پیشرفته.

Traceability ۲۷ نیازمندی: `docs/requirements-traceability.md`.

## ۱۰. تصمیمهای باز

- ایزولهسازی کد سفارشی: DSL/قالب اول؛ پایتون آزاد با opt-in/ایزوله.
- retention M1 (۳۰/۹۰ روز)، محل/رمزنگاری/offsite بکاپ، CI/CD از اول، scope چندکاربر/چندحساب.
- دامنهٔ ML (فیلتر/سیگنال، paper/live، حداقل نمونه).
- برای چندحساب: هاست جدا یا یک ترمینال/حساب چندحسابی (بسته به بروکر/مجوز).

## ۱۱. وضعیت فعلی

- P0: ساختار/env/config/health/ready/ADR/مستندات؛ paper-first، بدون کد ترید/اجرا زنده.
- `/health` 200؛ `/ready` 503 با پیشفرض DB بدون اعتبار، 200 با SQLite موقت (smoke).
- تست فعلی: health/ready با fake ping (3 تست). Integration MT5/واقعی: not verified.
- Next: P1 DB/schema/ingest، سپس P2 backtest، P7 paper/live gates.