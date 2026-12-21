# Runbook (P0/P1/P2-T1/P2-T2/P2-T3/P2-T4/P2-T5/P3-T1/P3-T2/P3-T3/P3-T4/P4-T1/P4-T2/P4-T3/P4-T4/P5-T1/P5-T2/P5-T3/P5-T4/P5-T5/P5-T6/P6-T1/P6-T2/P6-T3/P7-T1/P7-T2/P7-T3/P7-T4/P7-T5/P7-T6/P7-T7/P8-T1/P8-T2/P8-T3/P8-T4/P8-T5/P9-T1/P9-T2/P9-T3/P9-T4/P9-T5/P9-T6/P9-T7/P9-T8/P9-T9/P9-T10)

- **تاریخ:** ۲۰۲۶-۱۲-۱۸ (بهروزرسانی زنده/دمو)؛ نسخهٔ اصلی ۲۰۲۶-۱۲-۱۴
- **وضعیت:** P0–P9 کد/تست/مستندات/مigration 0025/داشبورد/ML/backtest/auth/بکاپ staging/5.1/5.2/5.3/5.4/5.5/5.6 دارد؛ اما هیچ سفارش دمویی/لایو/24h shadow/auto ارسال/اجرا نشده. `scripts/send_live_demo.py` و gate live/approval/resolution/shadow کد/تست دارند؛ `PAPER_ONLY=false/LIVE_DEMO=true/LIVE_APPROVAL_ENABLED=true/LIVE_SHADOW=false` در `.env` محلی است، ولی `live_approvals=1` (id1 active)، `live_orders=2` هر دو `rejected` (`script error before send`، بدون send/ticket) و `live_trades=0`؛ tuple سفارش دمو موجود نیست. 5.4 broker snapshot 0022/worker/API/UI انجام شد (commit 389d08c)؛ migration 0022 روی production پس از بکاپ/restore staging اعمال شد؛ 5.2 graceful stop/start و `--check` سبز شد (commit 5.2)؛ 5.1/5.3/5.5/5.6 ops/persistence/docs انجام/مستند شد: `--install --no-register` exit 0، `--install` default/register بدون elevation exit 5، `--start`/`--check`/`--status` exit 0، task registered/one owner/1 child؛ backup/restore staging 35/35؛ launcher/check/checker 0؛ reboot/elevated/offsite/encryption/production restore/app update/rollback staging script (no production restore). Manual sender SL/TP الزامی و `--send-one --confirm DEMO-LIVE` است؛ close/flat/integration real/acceptance/24h shadow/auto کوچک/launcher reboot/elevated/production restore/offsite/encryption/3.4 acceptance ناتمام/نامعین. هیچ ادعای live/acceptance بدون evidence نباشد.
- **مرجع:** `docs/architecture.md`، `docs/adr/0001-mt5-adapter.md`، پلن.

### ۰.۵) بهروزرسانی ۲۰۲۶-۱۲-۲۰ (کد/تست/گیتها)

- commitهای کد: `89b8e9e` (انتخاب نماد پیش از order_check)؛ `b820c46` (causal/feature و promotion model 11)؛ `768cd07` (مدل 10/9)؛ `d01c173` (مدل 7/8)؛ `a75bdac` (گیت/رد 6/4-c)؛ `f6a6a25` (split/features/exit/model_id)؛ `2806674` (viewer لاگ decisions/execution)؛ `d3ae13d` (ML ۳ مدل/آموزش از تریدها، endpoint `/api/ml/training/runs/from-trades`، UI Models، scheduler model_type، AES-GCM/offsite backup/routes، UI Backups، تست whitelist DELETE) و `78ca297` (ساخت پدر staging قبل از decrypt offsite + ۴ تست route offsite)؛ `3a5b970` (i18n) و `81f9e97` (logs retention/CLI/Logs metadata).
- baseline بهروز: backend `360 passed, 1 deselected` (74.08s)؛ web `27 passed`؛ build/ruff/compile/checker سبز؛ alembic `0025_settings_audit (head)`؛ commit code/tests جدا از dirty pre-existing.
- امروز: ML model 11 `run12/version 10` gradient_boosting active (acceptance 259/18 ویژگی/324 non-run15؛ OOS/leakage pass؛ `ml_models=11` با ۱ active/۱ archived/۹ candidate/cleaned)؛ model 12 `run13` XRPUSD_l/H1 gradient_boosting candidate (test 0.4783 < baseline 0.7101؛ promote نشده)؛ model 2 archived؛ run28 XAUUSD_l/H1 با ۱ ترید کافی برای ML نبود؛ logs policy 30/200k/manual با `logs_retention.py`/`prune_logs.py`/tests/dry-run 0/0 و هیچ purge زنده؛ viewer/filter/pagination/read-only سبز؛ scheduler/last_purged_at implemented (default manual، auto mode در worker)؛ backup staging 35/35 tables/sha و staging drop؛ demo preflight بدون approval `no_active_approval`/written=false و live counts 0.
- offsite/encryption: AES-GCM + manifest/plaintext checksum + `POST /api/backup/offsite`، `GET /api/backups/offsite`، `POST /api/restore/offsite`؛ restore فقط staging و production 403؛ UI Backups کارت ساخت/فهرست/بازیابی staging.
- ML/API: `test_api_trains_from_closed_trades` سبز؛ `test_model_variants_train_and_serialize` ۳ مدل؛ scheduler model_type؛ UI Models کارت آموزش از تریدها. `ml_models=11` با ۱ active (model 11 `run12/version 10` gradient_boosting، acceptance 259/18 ویژگی/324 non-run15، OOS/leakage pass) و ۱ archived + ۹ candidate/cleaned؛ `ml_training_runs=11`. Coverage probe: run13/model12 XRPUSD_l/H1 gradient_boosting candidate (test 0.4783 < baseline 0.7101؛ promote نشده)؛ run28 XAUUSD_l/H1 فقط ۱ ترید داشت و مدلی نساخت. پوشش بیشتر نماد/TF و acceptance نسبت به strategy-only باقی است.
- لاگ: `/api/logs/decisions` و `/api/logs/execution` + تبهای Logs + ستون `logs.net_profit`؛ smoke تست. `decisions=3`، `strategy_execution_logs=0`، `ml_training_runs=11`. policy 30/200k/manual با `logs_retention.py`/`prune_logs.py`/tests/dry-run 0/0؛ هیچ purge خودکار/زنده اجرا نشد؛ `last_purged_at` با prune/auto ست میشود (پیشفرض null تا اولین prune)؛ scheduler/last_purged_at implemented؛ viewer/filter/pagination/read-only سبز.
- Settings/whitelist: UI full fields + add/remove با aria-label؛ smoke تست POST/DELETE؛ backend `test_whitelist` سبز.
- live/دمو: `live_approvals=1` (id1 active)، `live_orders=2` هر دو `rejected` (`script error before send`، بدون send/ticket)، `live_trades=0`؛ paper 3/3؛ هیچ سفارش/پوزیشن/restore production/offsite/encryption تولیدی انجام نشد. سفارش دمو بدون tuple/approval/connection fingerprint اجرا نمیشود؛ 3-b نیازمند tuple کامل و approval است.
- باقیمانده: ML پوشش/acceptance نسبت به strategy-only، restore production/offsite/encryption با gate، سفارش دمو با tuple/approval؛ docs/commit امروز با 360/27/0025 انجام شد. i18n صفحات/Logs ترجمه، key parity و smoke/build سبز؛ centralization P2 با `i18n.test.ts` (کلیدهای fa/en برابر و همهٔ `t()` keys موجود). logs scheduler/last_purged_at/viewer/filter/pagination/redaction یکپارچه implemented (default manual)؛ Settings inventory/audit (API/UI/test) فعال است؛ dirty pre-existing (backtest engine/service، live_runtime، launcher، pyproject، `test_backtest_exits.py`، `qa_*`) commit نشده و جدا است.
- Alembic: از ریشه `.venv/Scripts/python.exe -m alembic -c alembic.ini current`؛ اجرای `cd backend` + `-c alembic.ini` نادرست است (`No 'script_location' key`). 0022 برای 5.4 تاریخچه است؛ head فعلی `0025_settings_audit`.

## ۱. وضعیت فعلی/چکلیست آنی

- حالت: paper-only؛ live approval خاموش/غیرفعال؛ استراتژی فعال: SMA 20/50 H1 روی XAUUSD_l (long-only، ۰.۲۵٪ ریسک، حداکثر ۲ پوزیشن)؛ نماد/تایمفریم از بروکر/داده تأیید شود.
- API: `/health` → 200؛ `/ready` → 503 با پیش‌فرض DB بدون اعتبار؛ 200 با SQLite موقت (smoke). `/api/symbols`، `/api/strategies`، `/api/meta`، `/api/backtests`، `POST /api/sync/bars`، `GET /api/data/status` فعال‌اند (adapter پیش‌فرض FakeMT5).
- تست فعلی: 360 تست Python واحد (health/migration/fake/whitelist/time/ingest bounds/upsert/sync/backtest no-lookahead/backtest costs/strategies/strategy API/code API/custom security/ML no-leakage/ML train/ML registry/ML scheduler/ML decision provenance/ML value/scoring/scoring persistence/scoring separation/risk sizing/risk reset/symbol settings/paper execution/live gate/reconciliation/e2e paper/runtime paper/dashboard API/export/backtest delete/optimizer/risk gates/execution gate/backup PG staging/offsite/encryption/ops status/logging/run_once recording/auth short-password login/settings audit) + 27 تست فرانت smoke (login→overview، overview با توکن، فیلتر نماد + نمودارها، فرم بهینه‌سازی، اعتبارسنجی ریزش، صفحات تنظیمات/لاگ/backups/settings whitelist، inventory/audit Settings، URL builder /api)؛ integration MT5/واقعی: sync واقعی 16/16 موفق، ولی ترید زنده/دمو با تأیید انسانی تست نشده.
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
- manual order: `python scripts/send_live_demo.py --symbol XAUUSD_l --side buy --volume 0.01 --sl <SL> --tp <TP> ...` ابتدا dry-run (بدون broker/DB write)؛ برای send واقعی `--send-one --confirm DEMO-LIVE` با approval فعال/terminal/owner؛ SL/TP الزامی است و gate side-aware/volume min/max/step قبل از broker بررسی میکند؛ خروجی ticket/deal/position/SL/TP را نشان میدهد و auto-close/retry ندارد؛ close/flat بعدی با تأیید انسانی.
- بکاپ/رستور production فقط staging/validate/تأیید/انسان.
- تغییر رفتار/گیت/تست/ریسک با تست/مرور/commit جدا؛ سبز جعلی/حذف gate ممنوع.

## ۱۲. بهروزرسانی runbook

- بعد از هر فاز/تغییر عملیاتی: حالت/آستانه/command/مسیر/تست/build/بکاپ/integration/ناتیفای را بهروز کن.
- دستورها/مسیرها با محیط واقعی (Python/DB/MT5/port) تطبیق داده شود؛ تاریخ/نسخه/اختیارها تصریح.
- قبل از live: go-live checklist (paper مدت/OOS/ریسک/بکاپ/restore/لاگ/approval)؛ ناکافی => paper/disabled.

## ۱۳. وضعیت نهایی (۲۰۲۶-۱۲-۱۸)

- Backend: **full non-integration suite سبز** (قبل از 8939f79: 220+؛ بعد از افزودن تستها شمارش خروجی را ثبت کن)؛ `ruff`/`compileall`/checker سبز؛ web build/test 16/16 سبز؛ `check_hermes_project.py` سبز.
- پلان P0–P9/مigration 0022/داشبورد/ML/backtest/auth/بکاپ staging/لانچر check/start/stop/guide/backup-restore staging/5.1/5.2/5.3/5.4/5.5/5.6 تکمیل/تست/مستند شده؛ live execution/approval/resolution/shadow/manual sender با fake و gate side/volume اضافه شده (commit 8939f79).
- ناتمام/نامعین: approval/order tuple/سفارش دمو واقعی/close/flat integration real/24h shadow/auto کوچک/acceptance/launcher reboot/elevated/production restore/offsite/encryption/3.4 acceptance. 5.1/5.2/5.3/5.4/5.5/5.6 ops/persistence/docs انجام/مستند شده؛ 5.1/5.3/5.5/5.6 با gaps؛ 5.4 production migration/backup staging انجام شده؛ هیچ live order/restore production/تغییر production انجام نشده. 3.3 shadow 10 چرخه/مقایسه و account scoping انجام شد; 5.6 app update/rollback staging script و backup/restore staging/verify smoke سبز شد; production restore/acceptance بلاک.
- هیچ ترید زنده/restore تولیدی/تغییر داده در install/QA انجام نشده؛ تستها hermetic/FakeMT5؛ `--check/--start/--stop/--open/--status`/duplicate owner تست شدند؛ `--install --no-register` via bat exit 0 و `--install` default/register بدون elevation exit 5 (install موفق/ثبت ناموفق)؛ graceful stop/start با کد جدید تست شد؛ reboot/elevated/Task Scheduler با reboot ثبت نشده؛ migration 0022/backup staging/restore staging 35/35 اعمال/تست شده؛ 5.1/5.3/5.5/5.6 ops/persistence/docs انجام/مستند شده؛ 5.3 offsite/encryption/production restore و 5.6 app rollback staging script (no production restore)؛ 3.4/acceptance decision HOLD/manual-only و harness/tests اضافه شد؛ evidence فعلی HOLD (بدون 24h/مقایسهٔ کامل/manual/flat)؛ real 24h/manual/tiny auto gate انسانی باقی است؛ live/auto بلاک.
