# برنامهٔ آمادهسازی استفادهٔ روزمره: PostgreSQL، اتصال واقعی MT5، کارگر paper/demo-live، احراز هویت و تحویل

- **تاریخ:** ۲۰۲۶-۱۲-۱۶
- **وضعیت:** حالت plan؛ فقط این فایل نوشته شده. هیچ کد/مشتری/دیتابیس/اتصال زنده‌ای تغییر نکرده و هیچ تریدی ارسال نشده است. اجرا فقط پس از تأیید صریح کاربر.
- **مخاطب:** پیادهساز با صفر زمینه دربارهٔ این مخزن.
- **مرجع:** `.hermes/plans/2026-12-14_033148-mt5-smart-trading-plan.md`، اسکیل `mt5-smart-trading-project`، اسکیل `mt5-data-ingest`، `docs/adr/0001-mt5-adapter.md`، `docs/runbook.md`.
- **توجه:** `AGENTS.md` در این مخزن با unicode نامرئی مسدود شد و بارگذاری نشد. پلن و اسکیلها مرجع‌اند؛ هیچ دستور پنهان/مخرب در آن اجرا نشود.

## ۱. هدف

تکمیل و نهایی کردن پروژه برای استفادهٔ روزمره روی یک میزبان ویندوزی: اتصال واقعی PostgreSQL و MT5، کارگر paper/demo-live امن، احراز هویت کامل، بکاپ/پایش/راه‌اندازی خودکار، فایل اجرایی `run AI Smart MT5.bat`، مستندسازی و راستی‌آزمایی؛ با پیش‌فرض **paper-first** و live-demo فقط روی حساب دمو، و بدون هرگز دور زدن گیت‌های ریسک/تأیید.

## ۲. زمینه، وضعیت فعلی و پیش‌فرض‌ها

### ۲.۱ وضعیت ثبت‌شده در مخزن

- آخرین commit: `e4d6b37` (`docs: record final plan status and verification`).
- Backend: **188 passed، 1 deselected**؛ `ruff`/`compileall` سبز؛ frontend build سبز و **9/9 smoke** سبز — این اعداد آخرین وضعیت ثبت‌شده‌اند، نه گواهی اجرای فعلی. baseline واقعی باید در ابتدا دوباره گرفته شود.
- Migrations تا `0016_auth` هستند (`alembic heads` → `0016_auth (head)`).
- سرویس‌های اصلی: schema/ingest/watermark، استراتژی‌های بومی، بکتست/بهینه‌سازی، ML/امتیاز، ریسک/سایز، paper execution، approval/kill switch/reconciliation، E2E paper، بکاپ SQLite/staging، احراز هویت برای بیشتر routeها.
- داشبورد React/Vite/TypeScript با صفحات overview/strategies/optimization/models/scoring/risk/live/backups/logs/settings و smoke تست‌ها.

### ۲.۲ شکاف‌های قابل تأیید برای این مرحله

1. **کارگر/رانندهٔ واقعی نیست:** `backend/workers` فقط `__init__.py` دارد؛ `get_mt5_client()` در `backend/app/api/deps.py` همیشه `FakeMT5()` برمی‌گرداند. یعنی دادهٔ واقعی و cycleٔ روزانه در مسیر فعلی اجرا نمی‌شود.
2. **اتصال واقعی تأیید نشده:** PostgreSQL روی `localhost:5432` در دسترس است، `C:\Program Files\MetaTrader 5\terminal64.exe` موجود است و بسته `MetaTrader5 5.0.6231` نصب است، اما `.env` وجود ندارد و اتصال واقعی/دریافت داده/کارگر هنوز آزمایش نشده است.
3. **احراز هویت ناقص:** P9-T11 (auth برای strategies/backtests) revert شده (`fc23fbb`). همچنین باید بررسی شود که routeهای dashboard/optimizer/sync/backup/risk/symbols/ml/scoring/live چه سطحی از حفاظت دارند؛ همهٔ routeهای غیرعمومی باید `current_user` و تست 401 داشته باشند.
4. **بکاپ PostgreSQL نیست:** بکاپ فعلی SQLite با restore staging است و دیتابیس غیر-SQLite را 422 می‌دهد؛ برای daily use با PostgreSQL، `pg_dump`/restore staging/offsite/retention لازم است.
5. **مستندات و تحویل ناقص:** `README.md` و `docs/runbook.md` هنوز لحن P0/پلن اولیه دارند؛ راه‌اندازی خودکار، تنظیمات واقعی، backup/restore، monitoring و go-live checklist به‌روز نیست. E2E مرورگر واقعی و restore production هم انجام نشده.
6. **مسیر سفارش زنده کامل نیست:** `MT5Real` در این مخزن adapter خواندنی است (account/symbol/rates/positions/orders) اما `order_send/order_check` ندارد. بنابراین «ترید زنده» را نمیتوان فعال/آزموده اعلام کرد؛ فعلاً paper-first است. برای demo-live/واقعی، adapter سفارش و هم‌ترازی broker جدا و با دمو/تأیید پیاده شود.

### ۲.۳ پیش‌فرض‌های طرح (تا زمانی که کاربر تغییر ندهد)

- میزبان: Windows 11، یک کاربر/یک ترمینال MT5/یک PostgreSQL محلی؛ بدون چندحساب/چندسرور/ابر.
- حالت پیش‌فرض: **paper-first**؛ live-demo فقط با flag/approval صریح و **account=demo**؛ live واقعی مسدود/جدا. `PAPER_ONLY`/`LIVE_APPROVAL_ENABLED` فقط ابزارند، نه جایگزین approval/kill switch.
- دیتابیس: PostgreSQL 18 محلی روی `localhost:5432`؛ migrationها تا head.
- MT5: ترمینال ویندوزی باز/ورودشده در همان میزبان؛ بستهٔ `MetaTrader5` فقط ویندوز و با ترمینال سازگار. حالت دمو/واقعی از `account_info`/تنظیمات خوانده شود، نه فرض.
- استفادهٔ روزمره: دریافت داده، اجرای paper و demo-live با gate، گزارش/داشبورد، بکاپ/پایش. live-demo فقط با تصمیم/تأیید کاربر، دمو/آزمون OOS، approval account/connection/policy، kill switch، تأیید هر سفارش (اگر فعال) و هم‌ترازی. live واقعی فقط با gate جدا و adapter سفارش.
- ML/بهینه‌سازی اختیاری‌اند؛ برای daily paper لازم نیست و فیلتر ML بدون شواهد OOS فعال نشود.

### ۲.۴ اسکیل‌های استفاده‌شده

- `mt5-smart-trading-project`: چرخهٔ تغییر، امنیت live، هم‌ترازی، تست، commit، گزارش فارسی.
- `mt5-data-ingest`: قرارداد adapter/time/UTC، upsert/watermark، تازگی، idempotency، تست hermetic.
- قواعد کلیدی که در این پلن حفظ می‌شوند: paper-first، approval جدا از `mode=live`، اتصال به account/connection/policy، kill switch مستقل، تأیید سفارش مستقل، unknown = retry کور نکردن، `contract_size` در محاسبهٔ پول، بدون look-ahead، بکاپ/restore staging پیش از production.

### ۲.۵ تصمیم‌های نهایی کاربر (۲۰۲۶-۱۲-۱۶)

1. **دامنه:** paper + **live-demo**؛ فقط حساب دمو، نه پول واقعی. اگر ترمینال/حساب واقعی باشد، ربات باید رد/هشدار دهد و live واقعی مسدود بماند.
2. **نمادها/تایمفریم‌ها:** `XAUUSD`، `XRPUSD`، `BTCUSD`، `ZECUSD`؛ TFها `M5`، `H1`، `H4`، `W1`. نام دقیق بروکر/سپند را با `symbol_info` تأیید کن؛ فرض نکن (برچسب‌ها ممکن است با نام داخلی یکی نباشند). `contract_size`/volume از دادهٔ بروکر خوانده شود، نه فرض.
3. **استراتژی/ریسک:** SMA 20/50 روی H1، ۰.۲۵٪ ریسک هر معامله، حداکثر ۲ پوزیشن، ضرر روز ۲٪. پیش‌فرض تکمیلی برای اجرای اولیهٔ دمو: `allow_short=false` (long-only)؛ حداکثر ۲ پوزیشن total/gross؛ max drawdown ۱۰٪ به‌عنوان circuit breaker؛ ۲٪ روز فقط ورودهای جدید را بستن/هشدار. اگر short/semantic دیگری می‌خواهی، اصلاح شود.
4. **استقرار/دسترسی:** محلی/localhost + Task Scheduler برای خودکار.
5. **رازها/بکاپ:** vault + بکاپ محلی + کپی offsite در صورت امکان؛ رمزها در bat/گیت/لاگ نباشد.
6. **ابزار اجرا:** فایل `run AI Smart MT5.bat` با menu نصب، بررسی/عیب‌یابی، شروع همه، توقف کامل، راهنما (بخش T6).

## ۳. معماری/رویکرد پیشنهادی

مونورپو را نگه دار و یک **runtime واحد در ویندوز** بساز که مالک MT5 و مسیر سفارش paper (و فقط در حالت جداگانهٔ live gated) باشد؛ API فقط خواندنی/تنظیمی/تأییدیه ارائه می‌دهد و کارگر با قفل DB cycleها را اجرا می‌کند. PostgreSQL منبع حقیقت است و adapter واقعی fail-closed باشد (بدون terminal/login، هیچ داده/سفارشی ارسال نشود؛ FakeMT5 فقط در تست/dev با فلگ صریح). احراز هویت همهٔ routeهای غیرعمومی، بکاپ PostgreSQL/staging، پایش/هشدار، راه‌اندازی خودکار و مستندسازی عملیاتی مراحل بستن پروژه‌اند.

```
MT5 terminal (Windows, logged in) ──► MT5Real (read-only + later gated order path)
        │                                      │
        ▼                                      ▼
  worker/runtime (paper cycle) ──► PostgreSQL (bars, decisions, orders, trades, risk, audit)
        ▲                                      │
        └── advisory lock/TTL                  └── FastAPI API (reads/config/approvals)
                                                       │
                                               React dashboard (fa/en, RTL)
```

## ۴. تصمیم‌های نهایی کاربر (۲۰۲۶-۱۲-۱۶)

1. **دامنه:** paper + **live-demo**؛ فقط حساب دمو، نه پول واقعی. اگر ترمینال/حساب واقعی باشد، ربات باید رد/هشدار دهد و live واقعی مسدود بماند.
2. **داده:** `XAUUSD`، `XRPUSD`، `BTCUSD`، `ZECUSD`؛ `M5`، `H1`، `H4`، `W1`. نام دقیق بروکر/سپند با `symbol_info` تأیید؛ `contract_size`/volume از دادهٔ بروکر.
3. **استراتژی/ریسک:** SMA 20/50 روی H1، ۰.۲۵٪ هر معامله، حداکثر ۲ پوزیشن، ضرر روز ۲٪. پیش‌فرض تکمیلی: `allow_short=false` (long-only) برای اجرای اولیهٔ دمو؛ ۲ پوزیشن total/gross؛ max DD ۱۰٪ circuit breaker؛ ۲٪ روز فقط ورود جدید/هشدار. اگر short/semantic دیگری می‌خواهی، اصلاح.
4. **استقرار:** محلی/localhost + Task Scheduler.
5. **رازها/بکاپ:** vault + بکاپ محلی + offsite اختیاری؛ رمزها در bat/گیت/لاگ نباشد.
6. **ابزار اجرا:** `run AI Smart MT5.bat` با menu نصب/بررسی-عیب‌یابی/شروع/توقف/راهنما (بخش T6).

## ۵. وظایق گام‌به‌گام

هر وظیفه کوچک و commit‌پذیر است. اگر یک کار بیش از ۵ دقیقه شد، به دو وظیفه تقسیم کن. برای کد: تست شکست اول → اجرا/دیدن شکست → تغییر کمینه → اجرا/سبز → commit. برای infra/config: baseline + راستی‌آزمایی + commit. هیچ تستی به DB زنده/حساب زنده وصل نشود؛ integration جدا و با دلیل skip/پاسخ واقعی.

### فاز ۰ — baseline و ممیزی خواندنی (بدون تغییر فایل)

#### T0.1 — ثبت baseline
- **کار:** از ریشهٔ مخزن، وضعیت git، تست/لینت/build/فرانت را ثبت کن.
- **دستورها (Hermes bash؛ مسیرها forward-slash):**
  ```bash
  cd "/d/Nojom mali/robat metatreder5/AI Smart Tred MT5"
  git status --short --branch
  git rev-parse HEAD
  .venv/Scripts/python.exe -m pytest backend/tests -m "not integration" -p no:warnings
  .venv/Scripts/python.exe -m ruff check ml backend/app backend/tests backend/migrations scoring.py scoring_separation.py
  .venv/Scripts/python.exe -m compileall -q backend ml
  npm run build --prefix web
  npm test --prefix web
  ```
- **خروجی مورد انتظار:** exit 0 برای همه؛ baseline Python نزدیک `188 passed، 1 deselected` (اگر عدد/شکست متفاوت بود، قبل از هر تغییر ثبت و گزارش کن). `ruff`/`compileall`/build/test بدون خطا. اجرای خروجی را پیدایش نکن؛ exit code و تعداد تست را ببین.
- **commit:** `chore: record daily-use baseline`

#### T0.2 — ممیزی احراز هویت routeها
- **کار:** همهٔ ۵۲ route در `backend/app/api/routes` را فهرست کن؛ برای هر route بگو public/protected و آیا `current_user` دارد. `strategies.py` و `backtests.py` مطابق پلن قدیمی بدون auth هستند؛ بقیه را حدس نزن.
- **ابزار:** `search_files` برای `@router.` و `current_user`، و خواندن header/داخل توابع هر route.
- **خروجی مورد انتظار:** جدول route → dependency → 401 test. نام برچسب‌گذاری‌شده: strategies/backtests مطمئناً نیازمندند؛ dashboard/optimizer/sync/backup/risk/symbols/ml/scoring/live بررسی شود. `/api/auth/login`، `/health`، `/ready` عمومی‌اند؛ `/api/meta` تصمیم/document شود.
- **commit:** در همین فاز commit نکن؛ فقط در T2 بعد از کد/تست.

#### T0.3 — ممیزهٔ runtime/backup/مستندات
- **کار:** `backend/workers` را فهرست کن؛ `get_mt5_client` را پیدا کن؛ `order_send/order_check` در adapterها را جستوجو کن؛ `backup.py` را ببین که SQLite-only است یا نه؛ `README/runbook` را با وضعیت فعلی مقایسه کن.
- **دستور/جستوجو:**
  ```bash
  find backend/workers -maxdepth 2 -type f -print
  rg -n "def get_mt5_client|FakeMT5|MT5Real" backend/app
  rg -n "order_send|order_check" backend/app/adapters
  rg -n "sqlite|pg_dump|422" backend/app/services/backup.py
  ```
- **خروجی مورد انتظار:** workers فقط `__init__.py`؛ `get_mt5_client` → `FakeMT5()`؛ `MT5Real` order_send/order_check ندارد؛ backup SQLite-only/staging؛ README/runbook قدیمی. این‌ها به‌عنوان scope تأییدشده در پلن ثبت شوند.
- **commit:** نکن (فقط خواندن).

#### T0.4 — بررسی محیط (خواندنی، بدون اتصال زنده)
- **کار:** PostgreSQL، مسیر MT5، بستهٔ Python، پورت ۸۰۰۰، فضای دیسک را بررسی کن. در plan mode `mt5.initialize()` را اجرا نکن؛ برای implementer T3.3 انجام شود.
- **دستورها:**
  ```bash
  pg_isready -h localhost -p 5432
  .venv/Scripts/python.exe -c "import MetaTrader5 as m; print(m.__version__)"
  ls "/c/Program Files/MetaTrader 5/terminal64.exe"
  ```
- **خروجی مورد انتظار:** `accepting connections`، نسخهٔ بسته، وجود `terminal64.exe`. اگر یکی نبود، متوقف/گزارش کن؛ پیش از هر کد، سخت‌افزار/خدمت را آماده کن.
- **commit:** نکن.

### فاز ۱ — تصمیم‌های انسانی (gate)

#### T1.1 — تثبیت تصمیمها/ثبت در plan/ADR
- **کار:** تصمیمهای بخش ۴ را (demo-live، نمادها/TFها، SMA/risk/short default، localhost/Task Scheduler، vault/backup، bat) در plan/ADR ثبت کن. تنها اصلاح باقی‌مانده: `allow_short` و semantic ۲ پوزیشن؛ پیش‌فرض long-only/total/gross ثبت شده و اگر کاربر تغییر داد اصلاح.
- **قاعده:** demo-live فقط account=demo/approval/kill switch/تأیید؛ live واقعی/restore production شروع نشود.
- **تأیید:** plan/ADR با تصمیمها و محدودیت‌ها؛ اگر live، کارت gate جدا.
- **commit:** docs/plan.

### فاز ۲ — احراز هویت کامل

#### T2.1 — محافظت strategies/backtests
- **کار:** در `backend/app/api/routes/strategies.py` و `backtests.py`، `current_user` را به **همهٔ** methodها اضافه کن (list/get/create/patch/delete/upload/download/diff/execution-check و برای backtests create/list/get/delete/export). از `current_user` در `backend/app/api/routes/auth.py` استفاده کن؛ routeهای backtests از `get_backtest_db/get_export_db` استفاده می‌کنند، پس `user` را جدا اضافه کن. `/api/meta` را public یا protected تعیین کن و مستند کن.
- **نمونهٔ الگو:**
  ```python
  from app.api.routes.auth import current_user
  from app.models import User

  @router.get("/strategies", response_model=list[StrategyResponse])
  def list_strategies(
      user: Annotated[User, Depends(current_user)],
      db: DbSession,
  ) -> list[StrategyResponse]:
      return strategy_service.list_strategies(db)
  ```
  برای backtests، `db` باید `DbSession` همان `get_backtest_db` باشد، نه `get_db`.
- **تست:** در `backend/tests/test_strategy_api.py` و `test_backtest_api.py` فیکسچر per-test با login/token بساز؛ همهٔ `TestClient(app)`های قدیمی را با کلاینت auth شده عوض کن؛ برای هر method/endpoint یک تست 401 بدون توکن اضافه کن (حداقل: list/create/patch/delete برای strategies؛ POST/list/get/DELETE/export برای backtests). فیکسچر overrideها را در `finally` بازگردان؛ module-level override نگذار. تست‌هایی که DB را override می‌کنند باید کلیدهای route مرتبط را هم override کنند.
- **اعتبارسنجی:**
  ```bash
  .venv/Scripts/python.exe -m pytest backend/tests/test_strategy_api.py backend/tests/test_backtest_api.py -q
  .venv/Scripts/python.exe -m pytest backend/tests -m "not integration" -p no:warnings
  ```
  **خروجی مورد انتظار:** هر دو file سبز؛ full suite با تعداد جدید/بدون شکست. اگر read-only list بدون auth 200 بماند، اصلاح کن. اگر full suite قرمز شد، fixture/route را در همان scope اصلاح کن؛ حذف test/gate ممنوع.
- **commit:** `fix: protect strategy/backtest routes with bearer auth` (commit فقط فایلهای همان scope).
- **وضعیت:** انجامشده در `9bb8d88`؛ `/api/meta` و همهٔ methodهای strategies/backtests محافظت شدند. تستهای 401 برای list/create/patch/delete/export اضافه شد؛ full suite: `190 passed, 1 deselected`؛ ruff/compileall سبز.

#### T2.2 — ممیزی و محافظت باقی‌ماندهٔ routeها
- **کار:** routeهای `dashboard.py`، `optimizer.py`، `sync.py`، `backup.py`، `risk.py`، `symbols.py`، `ml.py`، `scoring.py`، `live.py` را بررسی کن. هر route غیرعمومی (به‌جز login/health/ready و تصمیم مشخص برای meta) `current_user` بگیرد؛ هر method/endpoint یک تست 401. `/api/sync/bars` و `/api/optimize` و read-only dashboard هم محافظت شوند مگر دلیل مستند.
- **تست:** فیکسچر مشترک auth/DB برای همهٔ suiteها؛ تست‌های `test_dashboard_api.py`، `test_optimizer_api.py`، `test_sync_api.py`، `test_backup_api.py`، `test_risk_reset.py`، `test_symbol_settings.py`، `test_ml_model_registry.py`، `test_scoring_api.py`، `test_live_admin_api.py` را با login/update کن. برای هر route، 401 بدون token و 200 با token.
- **اعتبارسنجی:** full suite (`-m "not integration"`) سبز؛ `ruff` سبز. اگر route عمومی عمدی است، مستند/تست public را نگه دار؛ ناوردایی نکن.
- **commit:** `fix: require auth for remaining API routes` یا commitهای کوچک‌تر per route group.
- **وضعیت:** انجامشده در `2a2212a`؛ `/api/positions`، `/api/orders`، `/api/equity`، `/api/bars`، `/api/optimize`، `/api/sync/bars` و `/api/data/status` با `current_user` محافظت شدند. تستهای 401 برای هر گروه اضافه شد؛ full suite: `193 passed, 1 deselected`؛ ruff/compileall سبز.

#### T2.3 — احراز هویت فرانت/صفحات
- **کار:** `web/src/api/client.ts` و `web/src/auth/AuthContext.tsx` را بررسی کن: همهٔ callها Bearer دارند، 401 به `/login` می‌رود، logout توکن را باطل/پاک می‌کند، راز در فرانت نیست. اگر صفحات بدون token داده می‌خوانند، اصلاح کن.
- **تست:** build + smoke؛ بدون token route محافظت‌شده redirect/خطای صریح؛ با token همهٔ صفحات key marker دارند. `npm run build --prefix web` و `npm test --prefix web` سبز.
- **commit:** `fix: handle auth/session consistently in frontend`.
- **وضعیت:** انجامشده در `fb3a9c3`؛ logout اکنون `/api/auth/logout` را صدا می‌زند و توکن سمت سرور باطل می‌شود (fail-open محلی)، و ۴۰۱ توکن را پاک می‌کند. `AuthContext.test.tsx` سه تست جدید دارد؛ build و 12 تست فرانت سبز.

### فاز ۳ — PostgreSQL و اتصال واقعی MT5

#### T3.1 — آماده‌سازی DB و `.env`
- **کار:** اگر `ai_smart_trading`/role وجود ندارد، با مدیر DB create کن (یا DB موجود را استفاده کن). `.env` را از `.env.example` بساز؛ `DATABASE_URL`، `MT5_TERMINAL_PATH`، و حالت اجرا با flag صریح: paper پیش‌فرض؛ برای demo-live یک `LIVE_DEMO=true`/معادل جدا اضافه کن اگر `PAPER_ONLY` مانع آن است، همراه `LIVE_APPROVAL_ENABLED` و بررسی **account=demo**. گذرواژه‌ها از vault/مدیریت رمز؛ نه در repo/چت. `.env` در `.gitignore` باشد.
- **راستی‌آزمایی:** با `PGPASSWORD`/`.pgpass` از vault:
  ```bash
  psql "postgresql://user:password@localhost:5432/ai_smart_trading" -c "select current_database(), current_user, version();"
  ```
  (اسم دستور در bash `psql` است؛ اگر alias نداری، از `psql` استفاده کن.) خروجی: نام DB/role و نسخهٔ PostgreSQL.
- **commit:** `.env` commit نشود؛ docs/`.env.example` فقط placeholder.
- **ریسک:** رمز در تاریخچه/لاگ نماند؛ اگر جا افتاد، rotate.

#### T3.2 — migrations و smoke روی PostgreSQL
- **کار:** `alembic upgrade head`؛ `alembic current`؛ یک DB تست جدا (`ai_smart_trading_test`) برای smoke کامل migration/constraints/upsert؛ سپس drop test DB. روی production، قبل از migration بکاپ/راستی‌آزمایی.
- **دستورها:**
  ```bash
  .venv/Scripts/python.exe -m alembic -c alembic.ini upgrade head
  .venv/Scripts/python.exe -m alembic -c alembic.ini current
  ```
  **خروجی مورد انتظار:** `0016_auth (head)`.
- **تست:** یک تست integration جدا با `RUN_POSTGRES_TESTS=1` که `/ready` 200 و جداول/constraintها را چک کند؛ در non-integration skip با دلیل (نه سبز جعلی). full suite همچنان SQLite/FakeMT5 بماند.
- **commit:** `test: add PostgreSQL integration smoke` + docs.

#### T3.3 — وصل‌کردن adapter واقعی (read-only اول)
- **کار:** یک factory/پیکربندی اضافه کن: `MT5Real` وقتی terminal/login آماده است؛ `FakeMT5` فقط با `ALLOW_FAKE_MT5=true` و `environment=dev/test` و در تست. در production بدون terminal، fail-closed (خطا/هشدار، نه Fake). `MT5Real` فعلی read-only است؛ order_send/order_check را این مرحله اضافه/ادعا نکن مگر task جدأ live.
- **فایل‌ها:** `backend/app/adapters/factory.py` (جدید)، `backend/app/core/config.py` (fieldها)، `backend/app/api/deps.py`/worker dependency. `MT5Real` را بدون تغییر رفتار read-only نگه دار.
- **تست:** unit test انتخاب adapter بر اساس flag/environment؛ بدون flag در production Fake رد شود؛ `MT5Real.initialize` fail-closed. تست integration جدا با `RUN_MT5_INTEGRATION=1` (پیش‌فرض skip).
- **راستی‌آزمایی واقعی (فقط خواندنی):** ترمینال MT5 باز/ورودشده، سپس:
  ```bash
  .venv/Scripts/python.exe - <<'PY'
  import MetaTrader5 as mt5
  ok = bool(mt5.initialize())
  print("initialized", ok)
  print("last_error", mt5.last_error())
  info = mt5.account_info()
  print("account", None if info is None else (info.login, info.server, info.balance))
  rates = mt5.copy_rates_from_pos("EURUSD", mt5.TIMEFRAME_H1, 0, 10)
  print("bars", 0 if rates is None else len(rates))
  mt5.shutdown()
  PY
  ```
  **خروجی مورد انتظار:** `initialized True`، account غیر‌پوشالی، `bars=10` (یا تعداد معتبر). اگر False/None/0 بود، متوقف و علت را گزارش کن؛ هیچ سفارشی ارسال نشود. نام نماد/حساب را دقیق کن؛ EURUSD ممکن است در بروکر سپوند داشته باشد.
- **commit:** `feat: add fail-closed MT5 adapter factory` + integration test.

#### T3.4 — دریافت دادهٔ واقعی و تازگی
- **کار:** چهار نماد `XAUUSD`، `XRPUSD`، `BTCUSD`، `ZECUSD` را با `symbol_info`/whitelist اضافه کن (contract_size/volume step/min/max از بروکر)، و M5/H1/H4/W1 را ۹۰ روز backfill کن؛ sync را دو بار اجرا کن تا idempotency/upsert اثبات شود؛ `/api/data/status` و `bars`/watermark را چک کن؛ شکاف/مرز/timezone را بررسی کن. نام دقیق/سپند و `contract_size` را از بروکر بخوان؛ فرض ۰/۱ نکن.
- **فایل/ابزار:** `backend/app/api/routes/sync.py`، `backend/app/services/ingest.py`، `backend/app/core/timeutil.py`؛ نمونهٔ exact:
  ```bash
  curl -X POST http://127.0.0.1:8000/api/sync/bars \
    -H "Authorization: Bearer $TOKEN" \
    -H "Content-Type: application/json" \
    -d '{"symbol":"XAUUSD","timeframe":"M5","start":"2026-09-17T00:00:00Z","end":"2026-12-16T00:00:00Z","offset_seconds":0}'
  curl "http://127.0.0.1:8000/api/data/status?symbol=XAUUSD&timeframe=M5" -H "Authorization: Bearer $TOKEN"
  ```
  (Token را از login در env/فایل محلی بگذار؛ نه در plan/repo.)
- **خروجی مورد انتظار:** POST 200/`status=ok`/bars>0؛ دفعات دوم همان تعداد/بدون ردیف تکراری؛ `last_utc` تازه؛ تعداد ردیفها با انتظار هم‌خوان؛ خطا/شکاف صریح. اگر دادهٔ واقعی ناموفق بود، Fake/seed را به‌عنوان شاهد اتصال واقعی جا نزن.
- **commit:** `fix: verify real MT5 ingest/freshness` (فقط اگر تغییر کد لازم بود).

#### T3.5 — کارگر runtime برای cycleهای paper
- **کار:** `backend/workers/runtime.py` با `--once` و loop؛ قفل advisory/DB با owner/TTL؛ adapter/real؛ برای هر strategy/symbol فعال: آخرین کندل بسته → strategy/ML (در صورت تنظیم و تأیید OOS) → risk → `execute_paper` یا مسیر demo-live gate شده → `check_paper_exits`/close → decision/order/trade/audit/risk peak → log correlation id. حالت پیش‌فرض paper؛ demo-live فقط با account=demo/approval/connection/policy/kill switch/تأیید سفارش (اگر فعال) و decision جدا؛ live واقعی فقط با flag/تأیید جدا و adapter `order_send/order_check`. unknown outcome = reconcile قبل از retry؛ بدون retry کور.
- **تفکیک:**
  - T3.5a: skeleton + FakeMT5 + DB تست؛ `--once` یک cycle؛ `test_runtime_paper.py` (signal → one order/trade، no_signal → بدون سفارش، idempotent/duplicate lock، failure بدون partial).
- T3.5b: real adapter + paper/demo-live cycle با دادهٔ واقعی؛ `--once`/loop؛ لاگ/تست integration؛ بررسی account=demo و ممنوعیت real.
  - T3.5c: auto-start/restart و یک-instance؛ Task Scheduler/NSSM؛ wait for MT5 terminal؛ stop/start؛ duplicate trigger prevention.
- **تست:** unit/service test با FakeMT5/DB؛ integration با real MT5 فقط paper/demo-live gate شده/read-only؛ full suite؛ no real-live. خروجی `--once`: exit 0 و ردیفهای سازگار (order/trade فقط با signal؛ بدون live واقعی).
- **commit:** commitهای کوچک per subtask؛ `feat: add paper runtime worker`، `fix: wire real adapter`، `chore: add Windows auto-start` (در صورت نیاز).
- **وضعیت:** T3.5a/5b/5c و T3.6 انجام شد. `backend/workers/runtime.py` با `--once`/loop، قفل DB با owner/TTL، risk/position/exits، decision/order/trade/audit/risk peak و sync اختیاری دارد؛ `0017_worker_lock` و `test_runtime_paper.py` (5 تست: fill، idempotent/no signal، duplicate lock، failure بدون partial) سبزند. اجرای واقعی `--once --sync --equity 10000` exit 0 و یک paper buy ثبت کرد (order/trade 1؛ دومین cycle با `position_open` skip شد). هشدار sync: شکاف پنجرهٔ ۳ روزهٔ MT5 H1 (first 05:00/last 05:00)؛ worker از دادهٔ ۹۰ روزهٔ DB جلو رفت. `--start/--check/--stop` با `run AI Smart MT5.bat` exit 0 و پورت/فرآیند درست؛ `--install` exit 0 ولی ثبت Task Scheduler با «Access is denied» در شل غیرمجاز شد (نیاز به elevated).

#### T3.6 — راه‌اندازی خودکار/توقف
- **کار:** API/worker با Task Scheduler یا NSSM؛ start on boot/logon، restart on failure، log dir، health check، wait/retry برای MT5 terminal؛ فقط یک worker instance؛ دستور stop/start/verify. برای MT5، منتظر ترمینال/ورود بمان و fail-closed.
- **تست:** stop/start واقعی؛ `/ready`؛ worker status/last_run؛ duplicate trigger؛ پس از restart resume/بدون سفارش تکراری. اگر reboot ممکن نیست، حداقل stop/start و duplicate trigger را تست کن.
- **وضعیت:** `run AI Smart MT5.bat` + `scripts/runtime_control.ps1` پیاده شد: `--start` API/worker/web را با health/port wait بالا می‌آورد، `--check` نسخه/پورت/مigrations/dist/ready را می‌خواند، `--stop` پورت/worker را می‌بندد و exit 4 در ناتمام بودن، `--guide` مسیرها را نشان می‌دهد. تست واقعی: start/check/stop/check همه exit 0؛ worker duplicate با lock DB و پاک‌سازی تکراری در bat مدیریت شد. ثبت Task Scheduler در `--install` بدون elevation «Access is denied» می‌دهد؛ با اجرای elevated یا `schtasks` ممکن است. graceful stop واقعاً force-kill است (cycleها commit‌شده‌اند؛ بدون دستکاری داده).
- **commit:** `chore: add Windows service/startup scripts`.

### فاز ۴ — عملیات: بکاپ PostgreSQL، پایش، امنیت، مستندات

#### T4.1 — بکاپ/restore PostgreSQL
- **کار:** `pg_dump` custom format (or equivalent) + manifest (size/sha256/created_at/scope/retention) + retention helper مشترک؛ restore به staging (`ai_smart_trading_restore`) و validate tables/counts/checksum؛ production restore فقط با تأیید/audit و بعد از staging؛ offsite/رمزنگاری در صورت تصمیم. بکاپ SQLite-only را جایگزین/تکمیل کن؛ non-Postgres 422 بماند.
- **تست:** create/list/staging restore/checksum mismatch/production 403/retention prune/failure بدون backup؛ `test_backup_api.py` update/pass. اگر کد دستی `pg_dump` است، secret/password در command/log نماند.
- **commit:** `feat: add PostgreSQL backup/restore staging`.
- **وضعیت:** انجامشده. `backup.py` حالا `pg_dump` custom + manifest (size/sha256/created_at/scope/retention/table_count/engine/database) + retention helper مشترک؛ restore به staging با validation table count، checksum و drop در خطا؛ route staging-only (production 403، non-Postgres 422، missing/checksum 404/422). `test_backup_postgres.py` 5 تست (backup/list/restore، checksum mismatch، production 403، retention prune، missing file، unsupported engine) + `test_backup_api.py` سبز. `scripts/manual_backup_restore_check.py` روی DB واقعی: 32 table، 105186 bars، worker_runs 2، api_errors 1 (artifact تست قبل از پاکسازی)، staging validate و drop؛ backup در `backups`. Full suite 216 passed/1 deselected؛ ruff/compile سبز. محدودیت: production restore/offsite/encryption خارج از scope؛ production restore 403؛ restore فقط staging.

#### T4.2 — پایش/هشدار
- **کار:** JSON log/rotation؛ worker status/last_run/next_run؛ data freshness SLO؛ disk؛ backup age؛ API errors؛ terminal readiness. حداقل هشدار/alert برای دادهٔ کهنه/دیسک/بکاپ/failure؛ `/health` و `/ready`؛ docs/runbook.
- **تست:** endpoint/status/alert condition اگر کد اضافه شد؛ full suite. اگر فقط docs/log، verify commands.
- **commit:** `feat: add operational health/status`.
- **وضعیت:** انجامشده. `WorkerRun` (0018) و `ApiError` (0019) اضافه شد؛ `run_once` هر cycle را در transaction جدا ثبت و خطا را record/log می‌کند؛ `/api/ops/status` با worker last/next/stale، data freshness SLO، disk، backup age، API errors، terminal readiness و alerts؛ JSON log/rotation (`logs/api.jsonl`/`logs/worker.jsonl`)؛ middleware ApiError request-scoped (override تست به DB تست می‌رود) و رکورد 5xx را در همان DB request می‌نویسد. تست‌ها: `test_ops_status.py` 4 (baseline، data/api/terminal alerts، worker stale/disk high، missing backup/never run)، `test_logging_json.py` 1 (JSON single-line/rotation)، `test_runtime_paper.py` 1 (recording)؛ full suite 216 passed/1 deselected؛ web build + 12/12؛ ruff/compile سبز. اجرای واقعی: worker `--once` exit 0/WorkerRun id 2/JSON log؛ bat `--start` loop id 9؛ real ops: worker/backup/disk/terminal/api_errors ok، 4 M5 stale و XAUUSD_l/H1 data_error alerts (وضعیت داده، نه خطای کد)؛ ردیف تست `/ready` 503 مربوط به middleware پیش از fix پاک شد و api_errors واقعی 0 است. محدودیت: رفع sync داده (M5/H1) عملی/جداست؛ production restore/Task Scheduler elevation.

#### T4.3 — امنیت/راز/تحویل
- **کار:** ACL `.env`؛ secrets در vault؛ rotate اگر لازم؛ TLS/reverse proxy/CORS؛ auth roles/audit؛ no default credentials/no secrets in repo/logs/frontend؛ review diff برای gate bypass/تست حذفشده.
- **تست:** `git grep` برای secret/placeholder بالقوه؛ build/tests؛ security review. `check_hermes_project.py` سبز.
- **commit:** `fix: harden secrets/config` (فقط اگر تغییر).

#### T4.4 — مستندات/نهایی‌سازی plan
- **کار:** README/runbook/architecture/scaling/ADR/Security را با وضعیت واقعی به‌روز کن: commands، env، migrations، backup/restore، auto-start، known limitations (no live order adapter، integration unverified until run، SQLite backup جایگزین)، go-live checklist، current-state block (paper/demo-live، armed/disarmed، enabled strategies، last sync، open positions، backup age، test/build counts). plan status را در جای خود update کن (parallel paragraph نگذار).
- **تست/اعتبارسنجی:** `python scripts/check_hermes_project.py`؛ مسیرها/دستورها resolve شوند؛ ادعای قدیمی/P0 فقط حذف/به‌روز شود.
- **commit:** `docs: record daily-use deployment and operational state`.

### فاز ۵ — E2E مرورگر و تحویل نهایی

#### T5.1 — build/test/route walk
- **کار:** `npm run build --prefix web`، `npm test --prefix web`؛ API واقعی paper + worker `--once`/loop؛ Vite dev/preview؛ با browser همهٔ routeها: `/login`، `/overview`، `/strategies`، `/optimization`، `/models`، `/scoring`، `/risk`، `/live`، `/backups`، `/logs`، `/settings`. برای هر route: انتظار fetch، key marker، خطا/بارگذاری/خالی، full reload بعد از تغییر داده، login/logout/401، filters/forms. **بدون کلیک live order/send/arm live.**
- **خروجی مورد انتظار:** همهٔ routeها key marker دارند؛ بدون blank/500/401 غیرموردی؛ build/test exit 0. اگر Playwright نصب نیست، evidence دستی/ابزار browser ثبت کن؛ در صورت نیاز اضافه کن.
- **commit:** `test: add dashboard E2E/route smoke` (اگر کد/تست اضافه شد).
- **وضعیت:** partial/blocked by credentials. `npm run build` و `npm test` در web سبز (12/12)؛ worker `--once` exit 0/WorkerRun/JSON log و bat `--start` loop؛ Vite preview 4173؛ browser مرور 11 route (`/login`، `/overview`، `/strategies`، `/optimization`، `/models`، `/scoring`، `/risk`، `/live`، `/backups`، `/logs`، `/settings`) همه به `/login` login gate redirect شدند، بدون blank/500؛ submit خالی فرم ورود خطای صریح نداد (فال‌بک/اعتبارسنجی فرم خالی). مسیرهای احراز هویت‌شده، full reload بعد از تغییر داده، فیلتر/فرم احراز هویت‌شده و login/logout در مرورگر واقعی **بسته‌اند** چون vault login ذخیره نیست (`browser_vault list` خالی و `save_login` prompt_unavailable شد)؛ رمز در chat/فرانت تایپ نشد. Web smoke 12/12 مسیر login/overview و API contract/backend تست‌های paper را پوشش می‌دهد؛ live/arm clicked نشد. برای تکمیل: لاگین اپ را در vault اضافه کن (`hermes vault add` یا Desktop → Settings → Passwords & Logins) و مرورگر احراز هویت‌شده/تست full reload را تکرار کن.

#### T5.2 — نهایی‌سازی و گزارش
- **کار:** full backend suite با دستور دقیق؛ integration جدا با real MT5/Postgres فقط اگر configured؛ ruff/compileall/web build/test؛ browser route walk؛ backup/restore staging؛ `/ready`؛ worker `--once`/idle؛ `run AI Smart MT5.bat --check`، `--start`، `--stop` و cycle کامل؛ no real-live orders (فقط demo/paper با gate)؛ `git status`/commit.
- **دستورهای نهایی:**
  ```bash
  .venv/Scripts/python.exe -m pytest backend/tests -m "not integration" -p no:warnings
  .venv/Scripts/python.exe -m ruff check ml backend/app backend/tests backend/migrations scoring.py scoring_separation.py
  .venv/Scripts/python.exe -m compileall -q backend ml
  npm run build --prefix web
  npm test --prefix web
  python scripts/check_hermes_project.py
  ```
  **خروجی مورد انتظار:** exit 0؛ full suite سبز (تعداد >= baseline + تست‌های جدید)؛ build/test سبز؛ checker سبز. integration را جدا با نتیجهٔ واقعی (pass/skip با دلیل/fail) گزارش کن؛ skip بدون دلیل سبز جعلی نیست.
- **گزارش نهایی فارسی:** چه تغییر کرد، شاهد command→output، state (paper/demo-live، armed/disarmed، enabled strategies، last sync، open positions، backup age، test/build counts)، مانع/ناتیفای (live order adapter absent، real integration result، restore production). اگر gate شکست خورد، متوقف و گزینه‌ها را بده؛ test/gate را برای سبز کردن حذف/ضعیف نکن.
- **commit:** code/docs/plan/lesson با commit کوچک و مرحله‌ای؛ بعد از commit `git status --short`؛ push/deploy مگر درخواست صریح.
- **وضعیت:** انجامشده با مستندسازی محدودیت T5.1. full suite 216 passed/1 deselected exit 0؛ ruff/compile سبز؛ web build + 12/12 سبز؛ browser route walk login gate/redirect (مراحل احراز هویت‌شده بسته به credentials)؛ backup/restore staging واقعی (32 table/105186 bars)؛ `/ready` 200؛ worker `--once`/loop؛ bat `--stop/--check/--start/--check/--stop` exit 0 و final state stopped؛ no real-live orders؛ paper position open؛ data alerts واقعی. commit code/docs/plan/lesson؛ `git status`/commit؛ final report T7.

#### T7 — گزارش نهایی/تحویل
- **کار:** گزارش نهایی فارسی: چه تغییر کرد، شاهد command→output، state (paper/demo-live، armed/disarmed، enabled strategies، last sync، open positions، backup age، test/build counts)، مانع/ناتیفای (live order adapter absent، real integration result، restore production، credentials مرورگر). اگر gate شکست خورد، متوقف و گزینه‌ها؛ test/gate حذف/ضعیف نشود.
- **وضعیت:** گزارش نهایی با شواهد/محدودیت‌ها در پاسخ نهایی/این plan تحویل می‌شود؛ commit این changeset (hash در git log/پاسخ نهایی). launcher: install/start/stop/status/open/check تست شد؛ `--install --no-register` 0، default/register بدون elevation 5، final check 0/status 3، final state stopped. مانع‌های باقی‌مانده: مرور احراز هویت‌شده در مرورگر واقعی (نیاز vault login)، production restore، Task Scheduler elevated/reboot/graceful، رفع sync داده M5/H1. هیچ live order/restore production/تغییر دادهٔ غیرمجاز انجام نشده.

### فاز ۶ — فایل اجرایی `run AI Smart MT5.bat` و راهنما

#### T6.1 — مشخصات فایل/منو و matrix
- **کار:** طراحی `run AI Smart MT5.bat` در ریشهٔ مخزن (نام با فاصله؛ در cmd/PowerShell با نقل قول). منوی تعاملی:
  1) نصب/آپدیت پروژه
  2) بررسی/عیب‌یابی
  3) راه‌اندازی همهٔ بخش‌ها
  4) توقف کامل
  5) راهنما
  0) خروج
  و flags غیرتعاملی: `--install`, `--check`, `--start`, `--stop`, `--guide`, `--help`.
- **محتوای گزینه‌ها:**
  - **نصب/آپدیت:** بررسی Windows/Python 3.13/3.14/Node 24/PostgreSQL/MT5؛ ساخت `.venv`؛ `pip install -e ".[dev]"` و extras لازم (`mt5`/`ml` در صورت نیاز)؛ `npm install`؛ اگر `.env` نیست، از `.env.example` کپی و پر کردن مقدارها با prompt/ vault (هرگز overwrite نکردن/رمز در bat)؛ `alembic upgrade head` (قبل از migration بکاپ/تأیید در DB غیرتست)؛ `npm run build`؛ ثبت Task Scheduler برای API/worker/web در boot/logon با restart on failure. همه کارها idempotent؛ اجرای دوم نباید خراب کند.
  - **بررسی/عیب‌یابی:** نسخه‌ها/مسیرها/پورت‌ها/DB `/ready`/migration head/venv/node_modules/dist/disk/لاگ؛ ترمینال MT5، login، account demo/real، دسترسی داده/read-only؛ بررسی فایل/مجوز/رازهای غایب؛ نمایش راه‌حل و exit code. فقط خواندنی/تجدید تلاش بی‌خطر؛ حذف/تغییر داده/بکاپ نکند.
  - **شروع:** بررسی double-start؛ مطمئن شدن build/venv/DB؛ بررسی MT5/account=demo برای demo-live و رد کردن real مگر flag جدا؛ ترتیب منطقی DB/ready → worker/API → web؛ waiting health؛ ثبت PID/Task Scheduler؛ لاگ. اگر MT5 در نبود/لوگین‌نشد، fail-closed با دستور دقیق.
  - **توقف:** graceful؛ توقف worker/API/web؛ غیرفعال/توقف Task Schedulerها؛ در صورت نیاز kill switch/ممنوعیت ورود جدید؛ بدون حذف داده/بکاپ؛ prompt/اختیاری بستن MT5؛ بررسی پورت/فرآیند/exit code.
  - **راهنما:** چاپ/باز کردن `README.md`، `docs/runbook.md` و `docs/RUN_WINDOWS.md` (نصب/شروع/توقف/عیب‌یابی/مسیرها/رازها).
- **قواعد:** رمز در bat/گیت/لاگ نباشد؛ بدون admin مگر ضرر؛ بدون حذف داده؛ بدون real-live؛ double-start/دوباره‌اجرا مسدود یا idempotent؛ graceful stop هدف است (پیاده‌سازی force-kill با cycleهای commit‌شده/بدون حذف داده است؛ محدودیت T6.4)؛ لاگ `logs/bat.log`؛ exit code روشن (۰ موفق، ۲ پیش‌نیاز/check/install/update، ۳ شروع/status/open کامل نیست، ۴ توقف ناقص، ۵ نصب کامل ولی ثبت logon نیاز به elevation/مجوز دارد). `--install --no-register` exit 0 بدون ثبت؛ `--install`/`--register` بدون elevation exit 5؛ `--status` 0 همه در حال اجرا/3 نه.
- **matrix:** نصب تازه/تکرارشونده/`--no-register`؛ check موفق/ناموفق/stopped/running؛ start/stop/status/open؛ guide؛ عدم وجود secret؛ StartAll/Task Scheduler؛ cycle start/stop بدون سفارش تکراری.

#### T6.2 — پیاده‌سازی فایل bat
- **کار:** ساخت `run AI Smart MT5.bat` با منطق بالا؛ اگر Task Scheduler/health/PowerShell پیچیده‌تر بود، helperهای `scripts/*.ps1`/`.cmd` اضافه کن و bat فقط launcher باشد. بدون راز؛ مسیرها از `%~dp0`؛ خطاها/لاگ؛ `setlocal`/error handling.
- **تست/اعتبارسنجی:** `cmd /c "run AI Smart MT5.bat --help"` و `--check`؛ syntax/exit code؛ اجرای menu در حالت test/ته‌ای. اگر تغییر کد لازم بود، full suite/ruff/build.
- **commit:** `feat: add Windows launcher/install/stop script`.
- **وضعیت:** `run AI Smart MT5.bat` menu 1-7/0 + flags `--install/--install --no-register/--register/--check/--start/--status/--open/--stop/--guide/--help` + helper `scripts/runtime_control.ps1` با Check/Start/StartAll/Stop/Install/Guide/StartApi/StartWorker/StartWeb/Status/Open/Register، New-VenvIfMissing (3.14/3.13/python)، Register-Task (StartAll)، Start-Runtime/Status-All/Open-Web، worker verify 8s، check extras (Python version/.env/task/backup)، logs/runtime.log، exit codes 0/2/3/4/5 بدون secret. `--help` 0؛ `--check` 0 stopped/running (WARN services/task)؛ `--status` 3 stopped/0 running؛ `--start`/`--stop` 0؛ `--install --no-register` 0؛ `--install` default/register بدون elevation 5 (Access denied، install موفق)؛ `--open` 0؛ final check 0/status 3؛ final state stopped.

#### T6.3 — تست cycle نصب/شروع/توقف/راهنما
- **کار:** در copy/backup یا با DB تست، `--install` (فقط اگر بی‌خطر/با تأیید)، `--check`، `--start`، بررسی API/worker/web/پورت/لاگ، `--stop`، بررسی بسته‌شدن/پورت/Task Scheduler، cycle تکراری، `--guide`. هرگز live/real order نفرست؛ demo/paper با gate. اگر install روی DB واقعی است، بکاپ/تأیید اول.
- **خروجی مورد انتظار:** `--check` exit 0 و health ready؛ `--start` فرآیند/پورت/لاگ درست؛ `--stop` exit 0 و پورت/فرآیند بسته؛ تکرار start/stop بدون خطا/دوباره‌کاری؛ guide دستورها را نشان می‌دهد. شکست = exit code/لاگ/گزینهٔ اصلاح.
- **commit:** `test: cover Windows launcher install/start/stop` + docs.
- **وضعیت:** cycle واقعی: `--help` 0؛ `--check` 0 stopped/running (Python 3.14; task WARN; backup OK; .env OK; services WARN/OK)؛ `--status` 3 stopped/0 running؛ `--start` 0 (API/worker/web ready، worker verify)؛ `--stop` 0 (پورت/فرآیند بسته؛ exit 4 در ناتمام)؛ `--install --no-register` 0؛ `--install` default/register بدون elevation 5 (install complete، Access denied)؛ `--open` 0 (start if needed + browser)؛ final check 0/status 3؛ final state stopped. install روی DB واقعی: DB head، migration no-op؛ بدون تغییر داده؛ duplicate worker/پورت/StartAll/Status/Open/Register؛ live order نفرستده شد.

#### T6.4 — مستندات/راهنمای نصب و راه‌اندازی
- **کار:** `README.md`، `docs/runbook.md` و `docs/RUN_WINDOWS.md` با نصب/آپدیت/بررسی/شروع/توقف/عیب‌یابی/Task Scheduler/رازها/بکاپ/محدودیت‌های demo-live؛ لینک از bat guide؛ به‌روزرسانی plan/current-state. `python scripts/check_hermes_project.py` سبز.
- **commit:** `docs: add Windows launcher/install/run guide`.
- **وضعیت:** `docs/RUN_WINDOWS.md` با menu 6/7، flags/exit 5، install `--no-register`/`--register`/elevation، check extras، status/open، StartAll/task، launcher test results/limitations به‌روز شد؛ README/runbook با فایل اجرایی/block 216/12 و launcher؛ `check_hermes_project.py` سبز. T4.1/T4.2 انجامشده؛ T5.1 partial/blocked by credentials؛ T5.2 با مستندسازی؛ launcher install/start/stop/status/open/check تست شد؛ Task Scheduler elevated/reboot/graceful ثبت نشده؛ final commit this changeset (hash در git log/پاسخ نهایی).

## ۶. تست/اعتبارسنجی جمع‌بندی

- **TDD:** هر task کد/رفتار: تست شکست اول، اجرا، تغییر کمینه، pass، commit. برای infra/config: baseline + verification.
- **Hermetic:** تست‌های عادی SQLite/FakeMT5؛ integration جدا با marker/شرط؛ هیچ تستی به DB/حساب زنده وصل نشود؛ skip با دلیل، نه سبز جعلی.
- **Full suite:** دستور بالا، بدون pipe، با check exit code. subset شواهد کافی نیست.
- **Auth:** هر route غیرعمومی 401 بدون token و 200 با token؛ fixture per-test و restore؛ full suite.
- **Real:** PostgreSQL `/ready`/migration/backup staging؛ MT5 read-only/ingest idempotent/fresh؛ worker paper/demo-live cycle/no real-live؛ auto-start/stop؛ `run AI Smart MT5.bat --check/--start/--stop/--guide`.
- **Frontend:** build/typecheck/test، route walk، full reload، 401/logout، بدون کلیک live.
- **Security:** no secrets in repo/logs/frontend؛ no gate bypass؛ backup/restore production فقط با تأیید؛ custom Python execution بدون opt-in اجرا نشود.

## ۷. ریسک‌ها، مبادله‌ها و سؤال‌های باز

- **وابستی به ترمینال/ویندوز:** بدون ترمینال/ورود/اتصال، داده/cycle وجود ندارد؛ fail-closed. مقیاس چندترمینال/چندحساب در این پلن نیست.
- **`MT5Real` بدون order_send/order_check:** live اجرا/تأیید ممکن نیست؛ paper-first پیش‌فرض. live-demo فقط با account=demo/approval/kill switch/تأیید؛ live واقعی با adapter سفارش + هم‌ترازی + OOS/task جدا.
- **تغییر auth ممکن است تستهای موجود را بشکند:** full suite و fixtureها را در همان scope اصلاح کن؛ اگر قرمز شد، fix/narrow کن؛ حذف gate/test ممنوع.
- **کنcurrency/قفل:** یک worker instance؛ advisory lock/TTL/resume؛ بدون multi-host/multi-account scale. duplicate cycle/order باید مسدود/هم‌تراز شود.
- **حجم/توزیع داده:** ۴ نماد × 4 TF (به‌ویژه M5) و ۹۰ روز backfill/cycle روزانه باید ظرفیت/retention/دیسک/زمان ترمینال را اندازه‌گیری کند؛ اگر ترمینال/API در شکست، fail-closed.
- **bat/Task Scheduler:** فایل محلی/مجوز/مسیر/پورت/لاگ؛ رمز ننویس؛ start/stop idempotent و بدون double-start؛ اگر Task Scheduler/terminal mismatch، fail-closed.
- **بکاپ/restore جدید:** staging restore اجباری؛ production restore با تأیید/audit؛ offsite/رمزنگاری تصمیم کاربر. بکاپ روی همان دیسک کافی نیست.
- **ML/بهینه‌سازی:** اختیاری؛ فیلتر ML بدون OOS/آستانه فعال نشود؛ daily paper بدون ML هم معنا دارد.
- **تصمیم‌های کاربر:** demo-live، نماد/TF، استراتژی/ریسک/short، deployment/دسترسی، secrets/offsite، عمق E2E. تا تأیید نهایی، live واقعی/restore production شروع نشود.
- **ناتمام/ناتیفای:** E2E مرورگر واقعی، integration واقعی MT5/Postgres، restore production، auth strategies/backtests (در این پلن بسته می‌شود)، adapter سفارش live، bat install/start/stop در محیط واقعی. هر یک با نتیجهٔ واقعی/دلیل ثبت شود، نه ادعا.

## ۸. معیار پایان کار (Definition of Done)

- [ ] همهٔ routeهای غیرعمومی `current_user` + تست 401/200؛ full suite سبز؛ frontend build/test/route walk سبز.
- [ ] PostgreSQL: `.env`/secret محافظت‌شده، migration head، `/ready` 200، backup/restore staging تست‌شده.
- [ ] MT5: ترمینال/ورود/اتصال read-only تأیید شده؛ ingest idempotent/تازه؛ worker paper/demo-live cycle با `--once`/loop و no real-live (فقط demo/paper با gate).
- [ ] Auto-start/restart/stop مستند و تست‌شده؛ one instance؛ fail-closed بدون terminal؛ `run AI Smart MT5.bat --check/--start/--stop/--guide` cycle-safe.
- [ ] پایش/هشدار/لاگ/backup age/disk حداقلی؛ go-live checklist؛ مستندات به‌روز؛ هیچ secret در repo/لاگ/فرانت.
- [ ] گزارش نهایی فارسی با شاهد command→output، وضعیت paper/demo-live، armed/disarmed، enabled strategies، last sync، open positions، backup age، تست/build، و ریسک‌های باقی‌مانده.
- [ ] هیچ ترید واقعی/restore production/حذف gate/test انجام نشده؛ demo/paper فقط با gate/تأیید؛ اگر live واقعی بخواهد، gate/تأیید/آزمون جدا.

## ۹. ترتیب اجرا و commit

1. T0 baseline/audit → T1 (تصمیم‌ها ثبت‌شده) → T2 auth → T3 DB/MT5/worker → T4 backup/ops/docs → T5 E2E → T6 bat/guide → نهایی‌سازی.
2. commit کوچک/منطقی، فقط فایل‌های همان task؛ plan/lesson/docs بعد از کد؛ بعد از commit `git status --short` و commit باقی‌مانده را گزارش/اصلاح کن.
3. push/deploy/restore production/ترید واقعی مگر درخواست/تأیید صریح کاربر.
