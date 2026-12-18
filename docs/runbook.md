# Runbook (P0/P1/P2-T1/P2-T2/P2-T3/P2-T4/P2-T5/P3-T1/P3-T2/P3-T3/P3-T4/P4-T1/P4-T2/P4-T3/P4-T4/P5-T1/P5-T2/P5-T3/P5-T4/P5-T5/P5-T6/P6-T1/P6-T2/P6-T3/P7-T1/P7-T2/P7-T3/P7-T4/P7-T5/P7-T6/P7-T7/P8-T1/P8-T2/P8-T3/P8-T4/P8-T5/P9-T1/P9-T2/P9-T3/P9-T4/P9-T5/P9-T6/P9-T7/P9-T8/P9-T9/P9-T10)

- **تاریخ:** ۲۰۲۶-۱۲-۱۴
- **وضعیت:** P0 foundation، P1 (schema/whitelist/ingest/sync API)، P2-T1 (backtest engine بدون lookahead)، P2-T2 (contract size/هزینه)، P2-T3 (registry/استراتژیهای بومی)، P2-T4 (API استراتژی/نسخهها)، P2-T5 (پایداری اجرای بکتست)، P3-T1 (متریکهای بکتست)، P3-T2 (خروجی CSV/JSON)، P3-T3 (حذف اجرا)، P3-T4 (بهینهسازی walk-forward)، P4-T1 (گیت ریسک)، P4-T2 (گیت اجرا)، P4-T3 (کد استراتژی: upload/download/diff) و P4-T4 (امنیت/opt-in/audit) تکمیل شد؛ P5-T1 (ویژگی/برچسب/سپلیت بدون لوور)، P5-T2 (آموزش/متریک/artifact با سقف حجم)، P5-T3 (ثبت مدل/promotion/یکتایی) و P5-T4 (worker زمانبندیشده/Idempotent با قفل) و P5-T5 (استنتاج/provenance روی تصمیم) و P5-T6 (مقایسهٔ OOS/ML value) و P6-T1 (موتور امتیاز) و P6-T2 (snapshot/تغییر وزن با audit) و P6-T3 (تفکیک/شفافیت استراتژی و ML) و P7-T1 (سایز ریسک با contract size) و P7-T2 (ریزش روزانه/کل با audit) و P7-T3 (تنظیمات نماد) و P7-T4 (ماشین حالت paper) و P7-T5 (گیت approval زنده) و P7-T6 (kill switch/همترازی) و P7-T7 (E2E paper) و P8-T1 (اسکلت داشبورد/احراز)، P8-T2 (overview/چارت/پوزیشن/سفارش) و P8-T3 (استراتژی/کد/بکتست/بهینه‌سازی) و P8-T4 (مدل‌ها/ریسک) هم تکمیل شد؛ هیچ کد ترید/اجرا زنده‌ای نیست؛ پیش‌فرض paper-only.
- **مرجع:** `docs/architecture.md`، `docs/adr/0001-mt5-adapter.md`، پلن.

## ۱. وضعیت فعلی/چکلیست آنی

- حالت: paper-only؛ live approval خاموش/غیرفعال؛ استراتژی فعال: SMA 20/50 H1 روی XAUUSD_l (long-only، ۰.۲۵٪ ریسک، حداکثر ۲ پوزیشن)؛ نماد/تایمفریم از بروکر/داده تأیید شود.
- API: `/health` → 200؛ `/ready` → 503 با پیش‌فرض DB بدون اعتبار؛ 200 با SQLite موقت (smoke). `/api/symbols`، `/api/strategies`، `/api/meta`، `/api/backtests`، `POST /api/sync/bars`، `GET /api/data/status` فعال‌اند (adapter پیش‌فرض FakeMT5).
- تست فعلی: 220 تست Python واحد (health/migration/fake/whitelist/time/ingest bounds/upsert/sync/backtest no-lookahead/backtest costs/strategies/strategy API/code API/custom security/ML no-leakage/ML train/ML registry/ML scheduler/ML decision provenance/ML value/scoring/scoring persistence/scoring separation/risk sizing/risk reset/symbol settings/paper execution/live gate/reconciliation/e2e paper/runtime paper/dashboard API/export/backtest delete/optimizer/risk gates/execution gate/backup PG staging/ops status/logging/run_once recording/auth short-password login) + 15 تست فرانت smoke (login→overview، overview با توکن، فیلتر نماد + نمودارها، فرم بهینه‌سازی، اعتبارسنجی ریزش، صفحات تنظیمات/لاگ، URL builder /api)؛ integration MT5/واقعی: sync واقعی 16/16 موفق، ولی ترید زنده/دمو با تأیید انسانی تست نشده.
- آخرین sync: واقعی و موفق — 16/16 state `ok` (پس از اصلاح: یک کندل مفقود در H1 پذیرفته و لاگ میشود؛ حفرهٔ دو کندل و بیشتر رد میشود)؛ یک paper buy بستهشده و یک paper buy باز روی XAUUSD_l/H1 (paper)؛ WorkerRun آخر `ok` با filled 1؛ Task Scheduler `AI Smart MT5 Stack` با action درست (double-quoted path) ثبت شده و تست شد: stop → Start-ScheduledTask → API/worker/web بالا، LastTaskResult 0؛ مرور احراز هویتشده انجام شد: login با vault (admin) و ۱۰ route (overview/strategies/optimization/models/scoring/risk/live/backups/logs/settings) بدون خطا، و full reload روی overview؛ صفحهٔ settings از فیلد اشتباه `mt5_symbol` به `symbol` اصلاح شد (commit `0051f57`) و تست فرانت بهروز شد. هیچ live order نفرستده شد.
- داده/دیتابیس: `.env` ساخته/پر شده (git-ignored)؛ `DATABASE_URL`/MT5 از محیط‌کاربر. `/api/ops/status` (bearer) وضعیت/alertها و `logs/api.jsonl`/`logs/worker.jsonl` را می‌دهد؛ بکاپ/restore staging با `POST /api/backup`، `GET /api/backups`، `POST /api/restore` (staging-only) و `scripts/manual_backup_restore_check.py`.

## ۲. پیشنیازها

- Windows 11؛ Python 3.13/3.14 (این محیط 3.14.10؛ `MetaTrader5==5.0.6231` cp314 نصب شد).
- PostgreSQL 18 محلی (در دسترس روی `localhost:5432`) با کاربر/دیتابیس/رمز.
- ترمینال MT5 ویندوز (برای integration واقعی/دمو)؛ ترمینال باز/ورودشده.
- Node 24/npm 11 (برای web؛ بعد از P8).
- Docker اختیاری؛ daemon فعلی فعال نیست (PostgreSQL محلی استفاده میشود).

## ۳. نصب/تنظیم

```powershell
cd "D:\Nojom mali\robat metatreder5\AI Smart Tred MT5"
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -U pip
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
Copy-Item .env.example .env
```

- `DATABASE_URL`/رمز PostgreSQL/مسیر MT5/حساب (اگر integration) را در `.env` پر کن. `.env` git نیست.
- اگر `MetaTrader5` روی پایتون/ویندوز نصب نشد: `[mt5]` extra/نسخهٔ سازگار/پایتون 3.13 را بررسی کن.
- سرویس/دیتابیس PostgreSQL را روشن/آماده کن. ساخت دیتابیس/کاربر با مدیر DB یا دستور اضاءت مرکزی (بعدی).
- Alembic/migrations تا P1/P0-T5 نهایی نشده؛ `alembic upgrade head` را فقط بعد از setup migrations و backup/راستیآزمایی اجرا کن.

## ۴. شروع/توقف

API (پنجره/پروسيس جدا):

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --reload
```

Worker/اسکدولر (پس از پیادهسازی P1+):

```powershell
.\.venv\Scripts\python.exe -m workers.scheduler
```

Web (پس از P8):

```powershell
npm install
npm run dev --prefix web
```

توقف API (ویندوز):

```powershell
taskkill /PID <pid> /F
netstat -ano | findstr :8000
```

- اگر پورت اشغال شد: PID را از `netstat`/Task Manager پیدا و توقف کن؛ `winerror 10048` یعنی پورت مبهم/اشغال است.
- Health فقط API را نشان میدهد؛ scheduler/worker را جدا بررسی کن (log/last_run/cycle events).

### ۴.۱ فایل اجرایی/خودکار (ویندوز)

`run AI Smart MT5.bat` منوی نصب/آپدیت، بررسی/عیب‌یابی، شروع API+worker paper+web، توقف کامل و راهنما دارد؛ flags `--install/--check/--start/--start-live/--stop/--guide/--help`. `--start` paper است و `--start-live` بعد از gate/terminal، paper را قطع و یک worker live را بالا می‌آورد؛ `--status` دقیقاً یک worker می‌خواهد و با صفر/چند worker exit 3 می‌دهد. `--check` دو+ worker را `FAIL`/exit 2 می‌دهد. `--check` exit 0/2، `--start` 0/3، `--stop` 0/4؛ لاگ‌ها `logs/bat.log` و `logs/runtime.log` و خروجی سرویس‌ها در `logs/*.out/.err`. `--start` double-start/تکراری worker را مدیریت می‌کند و `/ready` صبر می‌کند؛ `--start` روی paper موجود/لحظهٔ live رد میشود و `--start-live` پس از gate/terminal paper را قطع میکند؛ `--stop` پورت/هر دو worker را می‌بندد و task logon را end/delete می‌کند. `--install` venv/pip/npm/build/alembic را idempotent اجرا می‌کند و task logon را ثبت می‌کند؛ ثبت Task Scheduler بدون elevation `Access is denied` می‌دهد (نیاز elevated یا `schtasks`؛ install همچنان exit 0). جزئیات/محدودیت‌ها: `docs/RUN_WINDOWS.md`. stop force-kill است؛ cycleها commit‌شده‌اند؛ داده/بکاپ دست نخورد.
- Health فقط API را نشان میدهد؛ scheduler/worker را جدا بررسی کن (log/last_run/cycle events).

## ۵. Health/Ready

```powershell
curl http://127.0.0.1:8000/health
curl http://127.0.0.1:8000/ready
```

- `/health`: بدون DB؛ 200 `{"status":"ok"}`.
- `/ready`: با DB/پینگ موفق 200 `{"status":"ready"}`؛ با خطای DB 503 `not_ready`. 200 کاذب نباید باشد.
- اگر `/ready` 503: `DATABASE_URL`/خدمت PostgreSQL/رمز/پورت/مسیر را بررسی کن؛ لاگ API/uvicorn.

## ۵.۱ API همگام‌سازی دستی

```powershell
curl -X POST http://127.0.0.1:8000/api/sync/bars `
  -H "Content-Type: application/json" `
  -d "{\"symbol\":\"EURUSD\",\"timeframe\":\"M1\",\"start\":\"2026-01-01T00:00:00Z\",\"end\":\"2026-01-01T00:03:00Z\",\"offset_seconds\":0}"

curl "http://127.0.0.1:8000/api/data/status?symbol=EURUSD&timeframe=M1"
```

- `POST /api/sync/bars` با `symbol/timeframe/start/end/offset_seconds` داده را می‌خواند، تبدیل سرورزمان→UTC می‌کند، bars را upsert می‌کند و watermark را بعد از commit داده به‌روز می‌کند. پاسخ `status/bars/last_utc/error/correlation_id` دارد؛ نماد/محدوده نامعتبر 422 و ردیف `data_sync_state` با `status=error` ثبت می‌شود.
- `GET /api/data/status` با فیلترهای اختیاری `symbol/timeframe` freshness، آخرین موفقیت، تعداد کندل و خطا را نشان می‌دهد.
- Adapter پیش‌فرض `FakeMT5` است (دادهٔ ثابت)؛ برای MT5 واقعی/دمو integration جدا و با ترمینال/حساب تست شود. نمونه‌های بالا با FakeMT5 معتبرند، نه شاهد اتصال واقعی.
- لاگ‌ها `correlation_id` دارند؛ برای پیگیری همان id در لاگ/پاسخ استفاده کن.

## ۶. تست/لینت

```powershell
.\.venv\Scripts\python.exe -m pytest backend/tests -q -m "not integration"
.\.venv\Scripts\python.exe -m pytest backend/tests -q -m integration
.\.venv\Scripts\python.exe -m ruff check backend/app backend/tests
```

- تست‌ها hermetic/DB موقت و FakeMT5؛ هیچ تستی به DB زنده/وام/حساب زنده وصل نشود.
- integration MT5 جدا: `RUN_MT5_INTEGRATION=1` و دمو/آزمایشی؛ بدون ترمینال/حساب → skipped/block با دلیل، نه سبز جعلی.

## ۷. MT5/integration

- ترمینال MT5 ویندوز را باز/ورود کن؛ برای integration دمو/مقدار کوچک.
- `MetaTrader5` فقط روی ویندوز و با ترمینال/پروسهٔ سازگار کار میکند؛ کانتینر ساده نیست.
- API/داشبورد نباید مستقیماً ترمینال/سفارش زنده بفرستند؛ writer/worker/gate.
- اگر `initialize()`/داده/همترازی شکست خورد: ADR 0001/لاگ `last_error`/آزمایش دمو؛ نتیجه را «not verified»/skip گزارش کن، نه سبز.

## ۸. بکاپ/رستور (پس از P9)

- full/section، manifest/checksum/scope/retention؛ manual/scheduled از یک تابع retention.
- restore پیشفرض staging/موقت، validate (schema head/شمارش/checksum)، بعد production با تأیید/audit.
- خطا = production دستنخورده؛ بدون staging/تأیید production رد.
- بکاپ روی همان هاست کافی نیست؛ offsite/رمزنگاری/تست restore تصمیم/پیاده بعدی.

## ۹. لاگ/پایش

- structlog JSON/rotation، correlation id، فیلدهای سیگنال/سفارش/ریسک/همترازی؛ بدون راز/کد امنیتی/اطلاعات کارت.
- جداول event/decision/order/risk/audit؛ viewer/filter/CSV/retention (P9).
- متریک/هشدار: تازگی داده، صف/job، خطا، API p95، دیسک، سن بکاپ/restore (پس از پیادهسازی).

## ۱۰. عیبیابی مقدماتی

- `/ready` 503: DB/رمز/سرویس/پورت/`DATABASE_URL`.
- API بالا نیست/پورت اشغال: `netstat`/PID/`taskkill`/لاگ.
- MT5 initialize/داده: ترمینال/ورود/نسخه/بسته/مسیر/server time/نام نماد؛ integration دمو.
- تست شکست: baseline/تست/فیکستر/integration skip؛ علت/فایل/تست؛ gate/تست را برای سبز حذف نکن.
- دادهٔ کهنه/شکاف: freshness/sync/retry/backfill/overlap؛ watermark/کیفیت.
- خطای Python 3.14/پکیج: نسخه/وheel/`MetaTrader5`/پایتون 3.13.

## ۱۱. ایمنی/گیتها

- paper-first؛ live فقط با approval/account/connection/policy/kill switch/تأیید سفارش/ریسک/Reconciliation.
- هر timeout/خطای شبکه = unknown؛ همترازی قبل از failed/retry کور. برای حل همان وضعیت از `scripts/resolve_live.py --all --actor <actor> --reason "<reason>"` استفاده کن (فقط positions/orders/history و بهروزرسانی دفتر؛ بدون send). `--order-id/--trade-id` برای یک رکورد؛ exit 2 برای MT5 ناموجود/ambiguous/pending/unknown/partial که نیاز به تعیین دستی دارد. worker هر cycle پیش از exits این کار را انجام میدهد. داشبورد `/live-dashboard` فقط از جداول live میخواند، بدون MT5/ارسال؛ paper جدا است.
- shadow: `cd backend && ..\.venv\Scripts\python.exe -m workers.live_runtime --once --shadow` (یا `LIVE_SHADOW=true` در loop) سیگنال/سفارشِ موردنظر را log میکند ولی send نمیکند و رکورد live جدید نمیسازد؛ برای مقایسهٔ ۲۴ ساعته/manual با paper است، نه جایگزین acceptance. اگر ترمینال/حساب در دسترس نباشد exit 2 میدهد.
- rollout/rollback/approval: `docs/live-rollout-and-rollback.md` شامل ADR، checklist تأیید، rollback و محدودیتها؛ live demo فقط با approval فعال/terminal/limits و تأیید صریح.
- manual order: `python scripts/send_live_demo.py --symbol XAUUSD_l --side buy --volume 0.01 ...` ابتدا dry-run (بدون broker/DB write)؛ برای send واقعی `--send-one --confirm DEMO-LIVE` با approval فعال/terminal owner؛ خروجی ticket/deal/position را نشان میدهد و auto-close/retry ندارد؛ close/flat بعدی با تأیید انسانی.
- بکاپ/رستور production فقط staging/validate/تأیید/انسان.
- تغییر رفتار/گیت/تست/ریسک با تست/مرور/commit جدا؛ سبز جعلی/حذف gate ممنوع.

## ۱۲. بهروزرسانی runbook

- بعد از هر فاز/تغییر عملیاتی: حالت/آستانه/command/مسیر/تست/build/بکاپ/integration/ناتیفای را بهروز کن.
- دستورها/مسیرها با محیط واقعی (Python/DB/MT5/port) تطبیق داده شود؛ تاریخ/نسخه/اختیارها تصریح.
- قبل از live: go-live checklist (paper مدت/OOS/ریسک/بکاپ/restore/لاگ/approval)؛ ناکافی => paper/disabled.

## ۱۳. وضعیت نهایی (۲۰۲۶-۱۲-۱۶)

- Backend: **205 passed**؛ `ruff`/`compileall` سبز؛ web build سبز و **12/12** smoke سبز؛ `check_hermes_project.py` سبز (lesson status اصلاح شد).
- پلن P0-P10 بسته شد؛ hardening T3.5 (worker paper + 0017 lock + 5 تست)، T3.6/T6 (bat/helper، start/check/stop/guide، install) انجام شد. اجرای واقعی worker یک paper buy ثبت کرد و cycle دوم با `position_open` skip شد؛ sync با شکاف پنجرهٔ H1 هشدار داد و worker از DB جلو رفت.
- ناتمام: T4.1 backup/restore PostgreSQL، T4.2 پایش/هشدار، T5.1/T5.2 E2E مرورگر/گزارش نهایی، integration واقعی MT5/Postgres، restore production، ثبت Task Scheduler با elevation (در شل غیرمجاز access denied). live order/restore production انجام نشده.
- هیچ ترید زنده/restore تولیدی/تغییر داده در install انجام نشده؛ تست‌ها hermetic/FakeMT5؛ bat `--check/--start/--stop/--guide` exit 0 (سرویس‌های ایستا WARN) و `--install` exit 0 با هشدار task registration.
