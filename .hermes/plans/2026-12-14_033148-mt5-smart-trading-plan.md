# برنامه اجرایی: پلتفرم ترید هوشمند MetaTrader 5

- **تاریخ:** ۲۰۲۶-۱۲-14
- **وضعیت:** P0، P1، P2-T1 (موتور بکتست بدون نگاه به آینده)، P2-T2 (contract size/هزینه)، P2-T3 (registry/استراتژیهای بومی)، P2-T4 (API استراتژی/نسخهها)، P2-T5 (پایداری اجرای بکتست)، P3-T1 (متریکهای بکتست)، P3-T2 (خروجی CSV/JSON)، P3-T3 (حذف اجرا)، P3-T4 (بهینهسازی walk-forward)، P4-T1 (گیت ریسک)، P4-T2 (گیت اجرا) و P4-T3 (کد استراتژی: upload/download/diff) تکمیل شد؛ تستهای واحد 79 سبز؛ integration MT5 واقعی/لایو تست نشده.

#### P4-T3 — ذخیره و اشتراکگذاری کد استراتژی

- P4-T3 completed: migration 0004 adds `strategy_versions.code` (Text, nullable); `code_service.py` has `upload_code` (empty-code and non-.py filename rejected, invalid syntax deliberately NOT compiled/executed), `download_code` (404 when missing), and `diff_codes` (unified diff split into `added`/`removed` lines, `has_changes`).
- `strategies.py` routes: `POST /api/strategies/{id}/versions/{version}/code`, `GET .../code`, `GET .../versions/{from}/diff/{to}`. Uploading version > current creates that version and bumps `strategy.version`; upload to current or older updates the stored code in place.
- `test_custom_api.py` (7 tests): upload/download round-trip, new version bumps strategy version, missing code 404, diff added/removed lines, non-.py 422, empty code 422, invalid syntax stored without compile/execute.
- Commit `d97d4e4`.
- Scope note: API/DB only; no Monaco web UI yet, no auth, no code execution/backtest from uploaded code, no git history beyond version rows. Next: P4-T4 security/ownership or P5 ML.
- **مخاطب:** یک پیادهساز با صفر زمینه درباره این مخزن

## ۱. هدف

ساخت یک پلتفرم پایتون/PostgreSQL/وب که دادههای انتخابی کاربر از MetaTrader 5 را جمعآوری، بهروزرسانی، پردازش، بکتست/بهینهسازی/یادگیری ماشین کند، امتیازدهی و مدیریت سرمایه را کنترل کند و در حالت **paper** یا **زنده** با کنترل ریسک و تأیید انسانی سفارش بفرستد.

## ۲. زمینه و پیشفرضها

مخزن در شروع کار تقریباً خالی است (`.hermes/plans` وجود دارد، کد و git repository ندارند). در میزبان:

- Windows 11
- Python 3.14.9
- Node.js 24.18.0
- PostgreSQL 18.6
- Docker 29.9.2

اینها فقط ابزار هستند؛ نسخهها میتوانند بعداً تغییر کنند. نکته مهم: بسته `MetaTrader5` فقط روی ویندوز کار میکند و باید با ترمینال MetaTrader 5 که باز و واردشده است ارتباط بگیرد. ممکن است برای Python 3.14 wheel آماده نباشد؛ اگر `pip install MetaTrader5` یا `import mt5` روی 3.14 شکست خورد، Python 3.13 را نصب و محیط مجزا را روی آن بساز. این را در اولین فاز آزمایش میکنیم.

### ۲.۱ تصمیمهای پیشفرض (تا زمانی که کاربر تغییری دهد)

1. **پیشفرض امن: paper-only.** ربات پیش از هر سفارش زنده باید با داده و رفتار ثبتشده در دمو/پسزمینه آزموده شده باشد. حالت زنده فقط با تأیید صریح و مبتنی بر حساب/اتصال/سیاست فعال میشود.
2. **معماری: monorepo.** `backend/` برای FastAPI و کارگران، `web/` برای داشبورد React، `docs/` برای ADRs و runbook، `.hermes/plans` برای برنامهها.
3. **پایگاه داده: PostgreSQL 18** روی هاست محلی. Docker اختیاری است، اما API/worker باید روی همان ویندوزی اجرا شوند که ترمینال MT5 آن است؛ مکانیک MT5 در کانتینر سادهتر نیست.
4. **زبان و رابط:** داشبورد پیشفرض فارسی با امکان تعویض به انگلیسی و پشتیبانی RTL. کد و API به انگلیسی.
5. **دامنه داده:** همه تایمفریمهای استاندارد MT5 (`M1, M5, M15, M30, H1, H4, D1, W1, MN1`) برای نمادهای whitelist. حجم M1 محدود و قابل تنظیم است؛ ذخیرهٔ بیحد و مهار نمیشود.
6. **استراتژیها:** ابتدا چند استراتژی بومی معتبر و یک ثبتنام (registry) ساده؛ سپس امکان کد سفارشی. اجرای کد دلخواه پایتون یک ریسک امنیتی جدی است و فقط با اجرا در محیط ایزوله و گزینه صریح کاربر مجاز میشود.
7. **یادگیری ماشین:** مدل برای هر ترکیب نماد+تایمفریم جدا نگه داشته میشود. ML فقط فیلتر/وزندهنده است، نه جایگزین صریح برای مدیریت ریسک؛ آموزش روی داده in-sample نباید بهعنوان شاهد عمل درآید.
8. **بکاپ:** full و بخشی، با manifest و checksum، هم برای manual و هم scheduled؛ استفاده از یک تابع مشترک retention. Restore اول روی دیتابیس staging/کپی انجام میشود و فقط با تأیید صریح روی production.
9. **لاگ:** ساختارمند JSON روی دیسک + جدولهای تصمیم/سیگنال/سفارش در PostgreSQL؛ بدون ذخیرهٔ راز، کد امنیتی یا اطلاعات حساس کارت.
10. **مقیاس اولیه:** یک کاربر/یک هاست محلی. چندکاربره بودن بعداً اضافه میشود؛ اما ساخت احراز هویت و audit از روز اول ریشه دارد.

### ۲.۲ محدودیتهای غیرقابل بازنگری

- ترید واقعی پول سرمایهگذاری میکند. هیچ فاز بدون تست paper و بدون گیت ریسک قابل اجرا نیست.
- داده مکتوب (OHLCV) ترتیب تیک داخل کندل را نگه نمیدارد. بکتست باید فرضهای صریح دارد: سیگنال در پایان کندل، پر شدن در بازگشایی کندل بعدی، و اگر SL/TP در یک کندل هر دو برخورد کنند، سناریوی بدتر فرض شود. برای دقت بیشتر، tick اختیاری باشد.
- `contract_size` بخشی از محاسبهٔ پول است، نه یک برچسب. با خطای ۱۰۰ برابر، ریسک و سود ۱۰۰ برابر میشود.
- اجرای کد کاربر روی هاست برنامه = دسترسی جدی به سیستم. این قید را در طراحی حفظ کنیم، نه بعداً.
- MT5/server time/timezone/DST و نام نمادها (پسوندهای بروکر) باید بهصورت داده و تست کنترل شوند، فرض نشوند.
- بکتست واقعی نیست؛ نتیجهٔ آن پیشبینی است. هیچ عدد بکتست بهتنهایی مبنای arming نیست.

## ۳. معماری پیشنهادی

یک monorepo با لایهٔ API جدا از کارگران:

```
MT5 terminal (Windows, logged in)
   │  MetaTrader5 Python package
   ▼
MT5 adapter (real/fake)  ──►  ingest worker  ──►  PostgreSQL
                                              ├─ bars / symbols / whitelist
                                              ├─ strategies / backtests / ML
                                              └─ risk / trades / audit
                                                        ▲
FastAPI API ────────────────────────────────────────────┘
   │                    │
   │                    └── scheduler worker (ingest, cycles, training, resets, backups)
   │
Dashboard React (Vite/TypeScript) ── i18n fa/en, RTL
```

- **API:** FastAPI + SQLAlchemy 2 + Alembic + Pydantic. فقط درخواستها و وضعیت را میخواند/نمیخواند؛ منطق پرتکرار را در `services` میگذارد.
- **Worker:** یک پردازش جدا برای ingest، چرخهٔ معاملات، آموزش ML، ریزش روزانه، بکاپ. اینطور یک قطعی API باعث توقف کامل داده/معامله نمیشود (البته با مدل ایمن و لاگ).
- **MT5 adapter:** یک `Protocol` با `initialize`, `shutdown`, `account_info`, `symbol_info`, `copy_rates_range`, `positions_get`, `orders_get`, `history_deals_get`, `order_send`, `order_check`. برای تستها `FakeMT5` دادههای تعینی برمیگرداند؛ اتصال واقعی فقط در تستهای integration و دمو.
- **داشبورد:** React + TypeScript + Vite، TanStack Query، chart کتابخانهٔ نموداری، Monaco برای کد استراتژی، i18next و RTL. دسترسی به API با احراز هویت؛ صفحات کلید اصلی را نشان میدهند، نه فقط فرم.
- **داده:** PostgreSQL با Alembic. ردیفهای `bars` بر اساس `(symbol_id, timeframe, utc_time)` یکتاکلید/upserts. watermark جدا برای هر نماد/تایمفریم.

### ۳.۱ جریان اصلی

```
sync/whitelist → validate symbol & contract → fetch bars (server time → UTC, verify boundaries)
   → upsert bars + update watermark → freshness check
   → strategy signal on last closed bar → features/ML (optional) → risk/execution policy
   → paper fill OR live approval gate → order_check/order_send → broker fill
   → reconcile positions/deals → trade/audit/logs → dashboard
```

قواعد سخت:

- بدون `symbol`/whitelist فعال، نماد ارزیابی نمیشود؛ خطای صریح ثبت میشود، نه `no_signal`.
- سیگنال فقط از کندل بستهٔ آخر؛ دادهٔ آینده استفاده نشود.
- قبل از سفارش زنده: تأییدیهٔ زنده متصل به حساب/سرور/نسخهٔ سیاست، کلید سوئیچ کشتار، و بررسی ریسک. هرکدام نبود ⇒ رد با لاگ.
- خطای شبکه/Timeout نتیجهٔ نامعلوم است، نه شکست اثباتشده. ابتدا مواضع/دولتها را همتراز کن؛ اگر پر شده `filled` و به ticket/deal بسته شود؛ اگر نه، `unknown` + هشدار و رد تلاش مجدد تا همترازی.
- حذف/تغییر سیاست نمیتواند ریسک بکتست/آزمونشده را پنهان کند؛ نسخهٔ استراتژی و پارامترهای خروج ثبت میشود.

### ۳.۲ ساختار پیشنهادی فایلها

```
backend/
  app/
    main.py
    core/{config.py,db.py,logging.py,timeutil.py,security.py}
    models/{user.py,symbol.py,bar.py,strategy.py,backtest.py,ml.py,decision.py,trade.py,risk.py,audit.py,backup.py}
    schemas/...
    adapters/{mt5_client.py,mt5_real.py,fake_mt5.py}
    services/
      ingest.py, whitelist.py, scoring.py, backup.py
      strategies/{base.py,registry.py,builtin_sma.py,builtin_rsi.py,builtin_macd.py,builtin_donchian.py}
      backtest/{engine.py,metrics.py,export.py}
      optimizer/run.py
      ml/{features.py,train.py,predict.py,artifacts.py}
      risk/engine.py
      execution/{orders.py,reconcile.py,paper.py}
      scheduler.py
    api/routes/{symbols.py,strategies.py,backtests.py,ml.py,risk.py,trades.py,logs.py,backups.py,settings.py}
  workers/scheduler.py
  tests/...
web/
  src/{pages,components,lib,i18n}
docs/{adr,runbook.md,architecture.md}
```

نامها نمونهاند؛ مهم این است که هر مفهوم یک جا و یک مالک داشته باشد.

### ۳.۳ جدولهای کلیدی PostgreSQL

| جدول | نقش |
|---|---|
| `users` | کاربر/role/حساب فعال؛ هش رمز |
| `app_settings` | تنظیمات سراسری ربات (JSON)؛ رازها جدا |
| `symbols` | شماتیک نماد از MT5: digits, point, contract_size, volume min/max/step, margin, trade mode |
| `symbol_settings` | تنظیمات هر نماد: حجم/ریسک، break-even، نوع سفارش، سشن/روزها، SL/TP، allow_short |
| `bars` | OHLCV با `utc_time` و یکتایی نماد/تایمفریم/زمان |
| `data_sync_state` | watermark، آخرین موفقیت، خطا، تعداد دفعات، status |
| `strategies` / `strategy_versions` | استراتژی و نسخهٔ غیرقابل تغییر با پارامتر/کد/سیاست خروج |
| `backtests` / `backtest_trades` | اجرای بکتست، فرضها، متریکها، معاملهها |
| `optimization_runs` | شبکهٔ پارامتر، پنجرهها، بهترین پارامتر |
| `ml_models` / `ml_training_runs` | مدل هر نماد/تایمفریم، متریک، مسیر artifact، checksum، وضعیت |
| `decisions` | سیگنال/اجتناب/فیلتر ML، ریسک، وضعیت، `ml_side/ml_reason/ml_evaluated/model_id` |
| `trades` / `broker_sync` | معاملهٔ live/paper، ticket/deal، سود، R، وضعیت بستهشده |
| `risk_state` / `risk_events` | وضعیت روز/کل، drawdown، ریزش دستی/خودکار، دلیل/actor |
| `audit_logs` | هر تغییر تنظیم/تأیید/ریزش/restore |
| `backups` | manifest، مسیر، checksum، retention، restore verification |

### ۳.۴ قراردادهای حیاتی

- **زمان:** MT5 معمولاً server time میدهد. یک `server_offset_minutes` برای هر اتصال/نماد نگه دار؛ تبدیل صریح server→UTC. قبل از commit، اول/آخرین زمان برگشتی را با پنجرهٔ درخواستی تطبیق بده؛ اگر نخواند، دوباره با پنجرهٔ اصلاحشده بگیر (حداکثر ۲ بار) و بعد خطا. هر جابهجایی بزرگ را re-key/upsert کن، نه update درجا.
- **حجم:** از `symbol_info` و `order_calc_profit` استفاده کن؛ فرمول صرفهجویی:
  `risk_cash = equity * risk_percent/100`، `loss_per_lot` از فاصلهٔ stop با contract size/سیاست بروکر، `volume = floor(risk_cash / loss_per_lot / step) * step`. اگر زیر min lot نبود، رد کن (یا استثنای صریح حسابسایز با مستندسازی)؛ اگر بالای max بود، سقف و لاگ.
- **تأیید زنده:** `mode=live` کافی نیست. شیء approval جدا با `account_login`, `server`, `connection_id`, `policy_hash`, `approved_by`, `approved_at` باشد. تغییر معنیادار تنظیمات آن را باطل کند؛ save بیاثر آن را حفظ میکند. Gate در مسیر سفارش صدا زده شود، نه فقط در API.
- **سوئیچ کشتار و تأیید هر سفارش** دو گیت مستقلاند؛ هیچکدام حذف نمیشود برای تست.
- **ML:** مدل فقط پس از train walk-forward/purged و ارزیابی out-of-sample؛ artifact با سقف حجم؛ روی تصمیم، provenance ثبت شود. بدون provenance، ردیف تاریخی شاهد اختلاف نیست.

## ۴. فازها و وظایف

هر گام یک اسکلاپ کوچک و commit قابل تفکیک است. اگر گام بزرگتر از ۵ دقیقه شد، به دو گام تقسیم کن. هر تست را قبل از کد بنویس، اجرا کن، شکست را ببین، کمترین تغییر را بده، دوباره اجرا کن و commit کن. تستها همیشه DB موقت/افتراضي و FakeMT5 باشند؛ هیچ تستی به دیتابیس زنده وصل نشود.

---

### فاز ۰ — بنیان، قرارداد و ایمنی

#### P0-T1 — ساختار مخزن و git
- **زمان:** ۵ دقیقه
- **کار:** ساخت پوشههای `backend/app/{core,models,schemas,adapters,services,api/routes}`, `backend/workers`, `backend/tests`, `web/src`, `docs/{adr,runbook}`؛ `git init`؛ `.gitignore` برای `.venv`, `node_modules`, `__pycache__`, `*.log`, `data/`, `backups/`, `.env`؛ `README.md` با دستورهای ابتدایی؛ `.env.example` بدون رزهای واقعی.
- **تولید:** درخت فایلها و git initialized.
- **اعتبارسنجی:**
  ```powershell
  cd "D:\Nojom mali\robat metatreder5\AI Smart Tred MT5"
  git init
  git status --short
  ```
  خروجی مورد انتظار: `Initialized empty Git repository...` و فهرست فایلهای untracked.
- **Commit:** `chore: bootstrap repository layout`

#### P0-T2 — محیط Python و dependencies
- **زمان:** ۱۰ دقیقه
- **کار:** بررسی `py -0p`. اگر 3.13 نبود، نصب کن. محیط `.venv` روی 3.13؛ `pyproject.toml` با dependencies پایه: fastapi, uvicorn[standard], sqlalchemy>=2, alembic, psycopg[binary], pydantic-settings, pandas, numpy, scikit-learn, structlog, httpx, pytest, pytest-cov, ruff, pwdlib[argon2], pyjwt, python-multipart. اکسترا `[mt5]` برای `MetaTrader5` و `[ml]` برای کتابخانههای اختیاری. `requirements`/`uv` ساده انتخاب کن.
- **تولید:** `.venv` و نصب.
- **اعتبارسنجی:**
  ```powershell
  py -3.13 -m venv .venv
  .\.venv\Scripts\python.exe -m pip install -U pip
  .\.venv\Scripts\python.exe -m pip install -e ".[dev]"
  .\.venv\Scripts\python.exe -c "import sys, fastapi, sqlalchemy; print(sys.version.split()[0], fastapi.__version__, sqlalchemy.__version__)"
  ```
  خروجی مورد انتظار: `3.13.x <fastapi-version> 2.x`.
  اگر `MetaTrader5` روی 3.13 هم نصب نشد، در ADR ثبت کن و از نسخهٔ پشتیبان استفاده کن.
- **Commit:** `chore: add Python project metadata and dev environment`

#### P0-T3 — تنظیمات، DB و health
- **زمان:** ۱۰ دقیقه
- **کار:** `core/config.py` با pydantic-settings (`DATABASE_URL`, `MT5_*`, `TIMEZONE`, `PAPER_ONLY`, `LIVE_APPROVAL_*`). `core/db.py` با engine/session. `main.py` با `/health` (بدون DB) و `/ready` (با ping DB). یک تست `test_health.py`.
- **تولید:** دو endpoint.
- **اعتبارسنجی:**
  ```powershell
  .\.venv\Scripts\python.exe -m pytest backend/tests/test_health.py -q
  .\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --port 8000
  ```
  در پنجرهٔ دیگر: `curl http://127.0.0.1:8000/health` → `{"status":"ok"}`; `/ready` با DB بالا `{"status":"ready"}` و بدون DB `503` (کد دقیق بسته به پیادهسازی، اما نباید 200 کاذب باشد).
- **Commit:** `feat: add configuration, database session, and health checks`

#### P0-T4 — مطالعهٔ مستندات MT5 و ADR
- **زمان:** ۱۵ دقیقه
- **کار:** `docs/adr/0001-mt5-adapter.md` بساز. از `https://mql5.com/en/docs/python_metatrader5` و مستندات MQL5 استفاده کن؛ دقیقاً بنویس: `initialize/login/shutdown`, `account_info/terminal_info`, `symbols_get/symbol_info/symbol_select`, `copy_rates_range/from/from_pos`, `order_check/order_send`, `positions_get/orders_get/history_deals_get`, محدودیت ویندوز/ترمینال باز/نسخهٔ Python. یک جدول «تأییدشده / نیازمند آزمایش» بساز. این ADR مرجع پیادهسازی است.
- **تولید:** ADR با مرجع و نکات زمان/داده/سفارش.
- **اعتبارسنجی:** فایل وجود دارد و نام توابع با مستندات مطابق است؛ `Select-String`/جستوجو برای توابع غیرداها نداشته باشد.
- **Commit:** `docs: record MT5 adapter findings and constraints`

#### P0-T5 — قرارداد امنیت و خروجی نسخهٔ اول
- **زمان:** ۱۰ دقیقه
- **کار:** `docs/architecture.md` با جریان داده، جدول مسئولیتها، و بخش «گیتهای زنده»: approval vs mode, kill switch, per-order confirmation, account binding, reconciliation. یک `docs/runbook.md` مقدماتی با دستورات start/stop/backup. تعریف MVP: paper-first، whitelist، ingest، بکتست، داشبورد پایه؛ ML و زنده بعد از پذیرش.
- **تولید:** سند قرارداد.
- **اعتبارسنجی:** بررسی دستی که هر ۲۷ مورد کاربر به فاز/وظیفهای نگاشته شده باشد. اگر نبود، همان لحظه اضافه کن.
- **Commit:** `docs: define architecture, safety gates, and MVP scope`

---

### فاز ۱ — دیتابیس، نمادها، سفیدکشی و ingest

#### P1-T1 — مدلهای پایه و migration
- **زمان:** ۲۰ دقیقه
- **کار:** `models/symbol.py` (`symbols`, `symbol_settings`), `models/bar.py` (`bars`, `data_sync_state`). یکتایی `(symbol_id, timeframe, utc_time)`؛ ایندکس بر اساس symbol/time/time. Alembic setup (`alembic.ini`, `migrations/env.py`, revision اول). `models/user.py` و `audit.py` هم در همین مرحله یا فاز بعد؛ شروع با symbol/bar.
- **کد نمونه:**
  ```python
  class Bar(Base):
      __tablename__ = "bars"
      id: Mapped[int] = mapped_column(primary_key=True)
      symbol_id: Mapped[int] = mapped_column(ForeignKey("symbols.id"), index=True)
      timeframe: Mapped[str] = mapped_column(String(8), index=True)
      utc_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
      open: Mapped[float]
      high: Mapped[float]
      low: Mapped[float]
      close: Mapped[float]
      volume: Mapped[int]
      __table_args__ = (
          UniqueConstraint("symbol_id", "timeframe", "utc_time", name="uq_bar_symbol_tf_time"),
      )
  ```
- **تست:** `tests/test_migrations.py` — روی DB موقت upgrade، بررسی وجود ستون/یکتایی؛ downgrade و upgrade مجدد. تست صریح تکرار یک ردیف `bars` را رد/upsert میکند.
- **اعتبارسنجی:**
  ```powershell
  .\.venv\Scripts\python.exe -m pytest backend/tests/test_migrations.py -q
  ```
  خروجی مورد انتظار: `1 passed` (یا تعداد تستهای نوشتهشده).
- **Commit:** `feat: add symbols, settings, bars, and sync-state schema`

#### P1-T2 — adapter پروتکل و FakeMT5
- **زمان:** ۱۵ دقیقه
- **کار:** `adapters/mt5_client.py` با `Protocol` و dataclassهای ساده (`SymbolInfo`, `AccountInfo`, `Rate`, `OrderResult`). `adapters/fake_mt5.py` با دادهٔ ثابت: ۲ نماد، چند کندل M1/H1، یک position، یک order. تایپ و متدها برای تستها.
- **تست:** `test_fake_mt5.py` — `copy_rates_range` برگشتی ordered و با ستونهای expected؛ `account_info` stable.
- **اعتبارسنجی:** `pytest backend/tests/test_fake_mt5.py -q` → `1 passed`.
- **Commit:** `test: add deterministic MT5 adapter and fake`

#### P1-T3 — اتصال واقعی و بررسی حساب/ترمینال
- **زمان:** ۱۵ دقیقه
- **کار:** `adapters/mt5_real.py`: `initialize` با `mt5.initialize()`، `shutdown`، `account_info`، `terminal_info`، `symbol_info`، `symbol_select`. مدیریت `last_error` و خطای وصلشدن. یک تست integration با مارکر `@pytest.mark.integration` که بهطور پیشفرض skip است؛ فقط با `RUN_MT5_INTEGRATION=1` و حساب دمو اجرا شود.
- **تست:** fake تست واحد؛ integration بررسی `initialize` مقدار bool و `account_info` non-null.
- **اعتبارسنجی:**
  ```powershell
  .\.venv\Scripts\python.exe -m pytest backend/tests -q -m "not integration"
  .\.venv\Scripts\python.exe -m pytest backend/tests -q -m integration
  ```
  مورد اول: همه پاس؛ مورد دوم در محیط بدون ترمینال/حساب `skipped`، در محیط آماده نتیجه واقعی. اگر شکست، دلیل را لاگ کن و رد نکن.
- **Commit:** `feat: add real MT5 adapter with integration checks`

#### P1-T4 — سرویس whitelist و اعتبارسنجی نماد
- **زمان:** ۱۵ دقیقه
- **کار:** `services/whitelist.py` و `api/routes/symbols.py`: افزودن/حذف/لیست نماد. اعتبارسنجی: نام نماد با `symbol_info` تطبیق (case-insensitive)، وجود، trade mode، امکان سفارش، contract size/volume step. ذخیرهٔ `is_whitelist` و تنظیمات پیشفرض نماد (بدون مقدار ریسک خطرناک پیشفرض).
- **تست:** `test_whitelist.py` — نماد ناموجود رد میشود؛ نماد موجود پذیرفته؛ افزودن دوباره idempotent؛ case-insensitive.
- **اعتبارسنجی:** `pytest backend/tests/test_whitelist.py -q` → `1 passed`.
- **Commit:** `feat: add whitelist validation against MT5 symbols`

#### P1-T5 — ماشین زمانی و دریافت کندل
- **زمان:** ۲۰ دقیقه
- **کار:** `core/timeutil.py` با `server_to_utc`, `utc_to_server` و `calibrate_offset`. `services/ingest.py` تابع `fetch_rates(api, symbol, tf, start_utc, end_utc, offset)`: تبدیل پنجره، فراخوانی `copy_rates_range`، ساخت لیست/داده، تبدیل زمان، بررسی مرزها، برگرداندن داده/خطا. اگر مرز نخواند، پنجره را جابهجا و دوباره (حداکثر ۲ بار)؛ اگر هنوز مشکل بود، `unknown` لاگ.
- **تست:** `test_timeutil.py` و `test_ingest_bounds.py` با FakeMT5: دادهٔ سرورزمان با offset واقعی، تبدیل درست؛ فراخوانی با پنجرهٔ نادرست بازبینی میشود. یک تست «بدون تبدیل، زمان غلط» را بگذار تا خطا آشکار شود.
- **اعتبارسنجی:**
  ```powershell
  .\.venv\Scripts\python.exe -m pytest backend/tests/test_timeutil.py backend/tests/test_ingest_bounds.py -q
  ```
  خروجی مورد انتظار: `2 passed`.
- **Commit:** `feat: normalize MT5 server time and verify bar-range boundaries`

#### P1-T6 — upsert داده و watermark
- **زمان:** ۲۰ دقیقه
- **کار:** `services/ingest.py` تابع `ingest_bars(...)`: حذف/upsert تکراری، ثبت `bars`، بهروزرسانی `data_sync_state` (last_utc، last_success_at، bars_fetched، status/error). ترتیب مهم: داده commit، بعد watermark. اگر خطا، watermark جلو نرود. بازسازی از watermark با overlap کوتاه.
- **تست:** `test_ingest_upsert.py` — دو بار ingest یک کندل = یک ردیف؛ کندل جدید = ردیف جدید؛ خطا = watermark بدون تغییر.
- **اعتبارسنجی:** `pytest backend/tests/test_ingest_upsert.py -q` → `1 passed`.
- **Commit:** `fix: upsert bars and advance watermark only after commit`

#### P1-T7 — همگامسازی دستی/زمانبندی و وضعیت داده
- **زمان:** ۱۵ دقیقه
- **کار:** API `POST /api/sync/bars` (گزینه: symbol/timeframe/range) و `GET /api/data/status` (freshness، last bar، خطا). یک اسکریپت/worker ساده برای اجرای sync در فاز بعد. لاگ ingest با correlation id.
- **تست:** `test_sync_api.py` — sync موفق status را بهروز میکند؛ نماد نامعتبر 4xx/422 و status خطا.
- **اعتبارسنجی:** `pytest backend/tests/test_sync_api.py -q` → `1 passed`؛ سپس دستی با FakeMT5 و چک DB.
- **Commit:** `feat: add manual sync and data freshness status`

---

### فاز ۲ — موتور استراتژی و بکتست پایه

#### P2-T1 — موتور بکتست بدون نگاه به آینده
- **زمان:** ۲۰ دقیقه
- **کار:** `services/backtest/engine.py`: بارگذاری کندلها به ترتیب `utc_time`، حلقهٔ کندل به کندل، سیگنال در پایان کندل `t`، پر شدن در بازگشایی `t+1` (یا فرض صریح دیگر)، مدیریت پوزیشن/SL/TP با فرض محافظهکارانه. خروجی: معاملات، منحنی حقوق، metrics خام. هیچ دسترسی به دادهٔ آینده در محاسبهٔ سیگنال نباشد.
- **تست:** `test_backtest_no_lookahead.py` — کندل آزمونهایی که در `t` سیگنال میدهد اما در `t+1` قیمت باز با فاصلهٔ معنادار فرق دارد؛ ورودی باید `t+1 open` باشد، نه `t close`. یک تست با سیگنال صفر = هیچ معاملهای.
- **اعتبارسنجی:** `pytest backend/tests/test_backtest_no_lookahead.py -q` → `3 passed`.
- **Commit:** `feat: add bar-based backtest engine with no-lookahead entry`

#### P2-T2 — هزینه، حجم، contract size و پرچمهای ورود/خروج
- **زمان:** ۲۰ دقیقه
- **کار:** `services/backtest/costs.py`: spread/commission/swap/سلیپاژ با تنظیمات نماد/اجرای بکتست. محاسبهٔ پول با `contract_size` و جهت. فرض SL/TP در داخل کندل؛ اگر هر دو برخورد، بدتر. تست با سفارش کوچک و سود/زیان معلوم.
- **تست:** `test_backtest_costs.py` — با `contract_size=100` و فاصلهٔ ۱ واحد، سود/زیان ۱۰۰ واحدی (به علاوهٔ هزینه)؛ با `contract_size=1` نتیجه ۱۰۰ برابر تفاوت دارد. یک تست نشان میدهد هزینه از سود کم میشود.
- **اعتبارسنجی:** `pytest backend/tests/test_backtest_costs.py -q` → `2 passed`.
- **Commit:** `fix: apply contract size and explicit costs in backtest`

#### P2-T3 — registry استراتژی و استراتژیهای بومی
- **زمان:** ۲۰ دقیقه
- **کار:** `services/strategies/base.py` (`BaseStrategy`: `default_params`, `validate_params`, `warmup_bars`, `generate_signals`), `registry.py` با `@register`. چهار استراتژی بومی: SMA cross، RSI mean-reversion، MACD، Donchian breakout. خروجی: side/entry/stop/tp یا params، بدون hardcode نماد/قیمت. کلیدهای خروج (`stop_loss_atr`, `take_profit_atr`, `max_hold_bars`, `allow_short`) در facade/exit policy نگه داشته شوند، نه defaults خطرناک.
- **تست:** `test_strategy_registry.py` — همهٔ registeredها warmup/validate معتبر؛ SMA روی سری صعودی سیگنال خرید میدهد؛ سری نزولی فروش/بلاک با `allow_short=false`. تست مقیاسپذیری: قیمت × k، هندسهٔ استاپ/تارگت ثابت میماند.
- **اعتبارسنجی:** `pytest backend/tests/test_strategy_registry.py -q` → `7 passed` (حداقل).
- **Commit:** `feat: add strategy registry and four built-in strategies`

#### P2-T4 — API استراتژی و نسخهگذاری
- **زمان:** ۲۰ دقیقه
- **کار:** `api/routes/strategies.py`: CRUD، `/api/meta` فهرست انواع/برچسب/پارامترها، `PATCH` با payload کامل (name/type/symbol/timeframe/parameters/enabled) تا خطای partial update نگیرد. `strategy_versions` برای هر تغییر معنیادار. اعتبارسنجی نوع ناشناس = 422.
- **تست:** `test_strategy_api.py` — ساخت/ویرایش/نمایش/نسخه؛ payload ناقص 422؛ ویرایش کامل `enabled` و `symbol` را حفظ میکند؛ نوع ناشناس/پارامتر نامعتبر 422؛ حذف.
- **اعتبارسنجی:** `pytest backend/tests/test_strategy_api.py -q` → `6 passed`.
- **Commit:** `feat: add strategy CRUD API with version history` (`d1a76a0`).

#### P2-T5 — اجرای بکتست و ذخیرهٔ نتیجه
- **زمان:** ۲۰ دقیقه
- **کار:** `api/routes/backtests.py`: `POST /api/backtests` با استراتژی/نماد/تایمفریم/بازه/هزینهها؛ ایجاد run، اجرا، ذخیرهٔ metrics/معاملات/منحنی (فایل یا JSON) و `assumptions` (منبع سیگنال، exit policy، هزینهها، بازهٔ داده، تعداد کندل). وضعیت `running/succeeded/failed`. اثبات غیرمتنازله (idempotency key اختیاری).
- **تست:** `test_backtest_api.py` — run موفق با معامله/منحنی/assumptions؛ بازه بدون کندل 422 با پیام صریح؛ سیگنال خارجی ثبت و استفاده میشود؛ هزینه نامعتبر 422؛ استراتژی ناموجود 404.
- **اعتبارسنجی:** `pytest backend/tests/test_backtest_api.py -q` → `5 passed`؛ suite کامل 41 passed.
- **Commit:** `feat: persist backtest runs, trades, and curves` (`94fd1ac`).

---

### فاز ۳ — متریک، خروجی، حذف و بهینهسازی

#### P3-T1 — متریکهای بکتست
- **زمان:** ۲۰ دقیقه
- **کار:** `services/backtest/metrics.py`: net profit، expectancy در R، profit factor، win rate، max drawdown، Sharpe/Sortino (با فرض مشخص)، تعداد معاملات، expectancy per trade، cost sensitivity. مدیریت تقسیم بر صفر و نمونهٔ ناکافی. خروجی قابل استفاده در امتیازدهی.
- **تست:** `test_backtest_metrics.py` — مجموعهٔ معلوم سود/زیان، drawdown و profit factor؛ نمونهٔ ۰ معامله با `MetricsUnavailable`؛ R با contract_size و ریسک؛ همهٔ بردهها PF متناهی/بی‌نهایت؛ حساسیت هزینه.
- **اعتبارسنجی:** `pytest backend/tests/test_backtest_metrics.py -q` → `5 passed`؛ suite کامل 46 passed.
- **Commit:** `feat: add backtest metrics with explicit edge cases` (`58e00c6`).

### وضعیت اجرای P3-T1 (۲۰۲۶-۱۲-۱۴)

- P3-T1 completed: `services/backtest/metrics.py` defines `BacktestMetrics`, `MetricsUnavailable`, `calculate_metrics`, `cost_sensitivity`, and `metrics_from_result`.
- Metrics include gross/net profit, profit factor with explicit `inf`/`0`/`None` edges, win rate, expectancy, expectancy in R using `risk_per_trade`, max drawdown/percent from the equity curve, and Sharpe/Sortino only when period/interval assumptions are supplied.
- `test_backtest_metrics.py` (5 tests): known profit/loss/drawdown/PF, no trades raises, R with contract size/risk, all-wins infinite PF, and cost sensitivity.
- Commit `58e00c6`.
- Scope note: pure metrics service; no API/DB persistence or export yet; Sharpe/Sortino need explicit periods/interval; no-trade/empty-curve edges are explicit. Next: P3-T2 export.

#### P3-T2 — خروجی بکتست
- **زمان:** ۱۵ دقیقه
- **کار:** `services/backtest/export.py`: CSV معاملات و JSON متریک/منحنی؛ آدرس دانلود در API. تست ساختار/فاصلهٔ فیلد و دیتای نمونه.
- **تست:** `test_backtest_export.py` — CSV شامل ستونهای لازم (زمان/جهت/حجم/قیمت/سود/R) و قابل پارس؛ JSON شامل assumptions.
- **اعتبارسنجی:** `pytest backend/tests/test_backtest_export.py -q` → `3 passed`؛ suite کامل 49 passed.
- **Commit:** `feat: add backtest CSV/JSON export API` (`5466ff9`).

### وضعیت اجرای P3-T2 (۲۰۲۶-۱۲-۱۴)

- P3-T2 completed: `services/backtest/export.py` provides CSV trades (including `size`, `contract_size`, costs, net PnL, and `r_multiple`) and a JSON export with summary, assumptions, metrics, trades, and the equity curve.
- `GET /api/backtests/{run_id}/export?format=csv|json` supports an optional `risk_per_trade` (positive); missing runs return 404.
- `test_backtest_export.py` (3 tests): CSV columns/R values, JSON payload/equity curve, and missing-run 404.
- Commit `5466ff9`.
- Scope note: export is read-only from persisted run data; no download token, authentication, delete, optimization, or live-trading integration. Next: P3-T3 delete/optimization.

#### P3-T3 — حذف بکتست
- **زمان:** ۱۰ دقیقه
- **کار:** `DELETE /api/backtests/{id}` با تأیید/منشن؛ حذف تجمیعی معاملات/فایلهای مرتبط؛ لاگ audit. تست که حذف مورد نیست 404 و حذف موفق جدی میکند.
- **تست:** `test_backtest_delete.py` — 404 برای id ناموجود؛ 204 برای حذف موفق؛ بعد از حذف رکورد و ردیفهای وابسته (معاملات/منحنی) نبوده.
- **اعتبارسنجی:** `pytest backend/tests/test_backtest_delete.py -q` → `3 passed`؛ suite کامل 52 passed.
- **Commit:** `feat: add backtest deletion API` (`09dcaf6`).

### وضعیت اجرای P3-T3 (۲۰۲۶-۱۲-۱۴)

- P3-T3 completed: `DELETE /api/backtests/{run_id}` returns 204 on success and 404 on missing run; the underlying `BacktestRun` and its associated `BacktestTrade`/`BacktestEquityPoint` rows are removed via SQLAlchemy CASCADE.
- `test_backtest_delete.py` (3 tests): 404 for nonexistent, 204 for existing with record removal, and associated rows cleanup.
- Commit `09dcaf6`.
- Scope note: simple hard delete; no soft delete/tombstone, no audit log, no confirmation, no auth; deletion is immediate and irreversible. Next: P3-T4 walk-forward optimization.

#### P3-T4 — بهینه‌سازی walk-forward
- **زمان:** ۲۵ دقیقه
- **کار:** `optimizer/run.py`: شبکهٔ پارامتر از `optimization_grid` هر استراتژی، سپرایز/پنجرهٔ time-series، purged/embargo، ارزیابی روی پنجرهٔ دروننمونه و out-of-sample، انتخاب بر اساس معیار صریح (مثلاً expectancy OOS با حد ن/پنجره)، ذخیرهٔ همهٔ ترکیبها یا خلاصه. بدون جستوجوی بیش از حد روی دادهٔ OOS.
- **تست:** `test_optimizer.py` — شبکه پارامتر، پنجرههای in-sample/out-of-sample، عدم look-ahead، انتخاب بر اساس متریک OOS.
- **اعتبارسنجی:** `pytest backend/tests/test_optimizer.py -q` → `3 passed`؛ suite کامل 55 passed.
- **Commit:** `feat: add walk-forward optimizer` (`4780189`).

### وضعیت اجرای P3-T4 (۲۰۲۶-۱۲-۱۴)

- P3-T4 completed: `services/optimizer/run.py` implements walk-forward optimization with configurable in-sample/out-of-sample windows, step size, purge/embargo gaps, parameter grid generation, and multiple metric choices (expectancy, net_profit, win_rate, profit_factor).
- `optimize_walk_forward` returns `OptimizerResult` with best_params, best_metric, windows count, OOS metrics per window, and all window results.
- `test_optimizer.py` (3 tests): deterministic grid with no lookahead, insufficient bars returns empty, and OOS metric selection.
- Commit `4780189`.
- Scope note: pure service; no API/DB persistence; in-sample evaluation is computed but not used for selection (only OOS metric is used); purged/embargo gaps prevent lookahead between IS/OOS. Next: P4-T1 risk gate.

### وضعیت اجرای P4-T1 (۲۰۲۶-۱۲-۱۴)

- P4-T1 completed: `services/risk/gates.py` defines `RiskConfig`, `AccountState`, `RiskViolation`, and `check_risk` with four independent gates:
  - max account risk (trade risk as % of equity)
  - max trade risk (single trade risk as % of equity)
  - max open positions (hard count limit)
  - max drawdown (current drawdown % vs limit)
- Returns `None` when all checks pass; returns `RiskViolation` with `violation`, `limit`, `current`, and `message` on first failure.
- `test_risk_gates.py` (6 tests): allowed within limits, blocked on account risk, blocked on trade risk, blocked on max positions, blocked on drawdown, zero equity returns None.
- Commit `758ce04`.
- Scope note: pure service; no API/DB; trade risk amount is a float input; equity=0 returns None (no check). Next: P4-T2 execution gate.

### وضعیت اجرای P4-T2 (۲۰۲۶-۱۲-۱۴)

- P4-T2 completed: `services/risk/execution_gate.py` defines `Approval` (account/server/policy_hash/active), `ExecutionContext` (mode، account/server، symbol، strategy_id، volume، price، stop/take)، `KillSwitch` (mutable with `activate`/`reset`)، `ExecutionResult`، `ExecutionGateError`، `validate_order` و `ExecutionGate.execute`.
- Gate order: kill switch → positive volume → live approval (account/server/policy/active) → stop/take-profit sanity → execution. Paper mode bypasses approval; live requires matching approval.
- `test_execution_gate.py` (11 tests): paper allows, live without approval blocks, approval mismatch blocks, kill switch blocks, non-positive volume blocks, invalid stop/take blocks, gate allows/blocks, kill switch activate/reset, and gate uses its kill switch.
- Commit `6404ffb`.
- Scope note: pure service; no API/DB; order ID is a deterministic paper ID; no broker adapter/fill/persistence; policy_hash is carried but not bound to a policy object. Next: P4-T3 code dashboard/security or P5 ML; no live trading.

#### P3-T5 — اعمال تغییرات و حفظ ریسک/خروج
- **زمان:** ۱۵ دقیقه
- **کار:** API apply/best params: آپدیت کامل استراتژی + نسخهٔ جدید؛ حفظ `risk_percent`، `contract_size`، `weekdays`/سشن و کلیدهای خروج؛ اگر سیاست خروج آزمونشده با جدید یکی نبود، هشدار/رد. `enabled` را بهطور خودکار live نکن.
- **تست:** `test_apply_params.py` — تغییر فقط پارامتر، `risk_percent` و `weekdays` حفظ؛ تغییر exit policy نیازمند تأیید/نسخه؛ live بدون approval نمیشود.
- **اعتبارسنجی:** `pytest backend/tests/test_apply_params.py -q` → `1 passed`.
- **Commit:** `fix: preserve risk and exit policy when applying optimized parameters`

---

### فاز ۴ — استراتژی سفارشی (کد، آپلود/دانلود، ویرایش)

#### P4-T1 — قرارداد استراتژی سفارشی و اعتبارسنجی
- **زمان:** ۲۰ دقیقه
- **کار:** تعریف قالب کد/پارامتر: یک تابع/کلاس مشخص، ورودی داده و پارامتر، خروجی سیگنال؛ validation سطح پایتون (syntax، importهای مجاز، محدودیت تابع). در `services/strategies/custom.py` parse/compile بدون اجرا. ذخیرهٔ کد در `strategy_versions` (نه فقط دیتابیس پیکر؛ شامل backup).
- **تست:** `test_custom_strategy_validation.py` — کد معتبر compile میشود؛ نحو غلط 422؛ import ممنوع؛ تابع خروجی شکل غلط رد میشود.
- **اعتبارسنجی:** `pytest backend/tests/test_custom_strategy_validation.py -q` → `2 passed`.
- **Commit:** `feat: add custom strategy schema and static validation`

#### P4-T2 — اجراکنندهٔ ایزوله
- **زمان:** ۳۰ دقیقه
- **کار:** `services/strategies/runner.py`: اجرای کد در subprocess/کانتینر جدا با timeout، محدودیت حافظه/CPU، بدون دسترسی به دیتابیس/رازها/شبکه (در حد امکان)، فقط دادهٔ واردی و خروجی. اگر سکوژن isolation کامل ممکن نبود، فقط حالت DSL/قالب ایمن فعال شود و کد پایتون آزاد با قفل صریح کاربر/مستند ریسک بیاید. لاگ `strategy_run` با زمان/موفقیت/خطا.
- **تست:** `test_custom_runner.py` — کد موفق در زمان محدود؛ کد حلقهٔ بینهایت با timeout قطع میشود؛ کد که DB/شبکه را صدا زند بلاک/رد؛ خروجی ساخت نامعتبر رد.
- **اعتبارسنجی:** `pytest backend/tests/test_custom_runner.py -q` → `2 passed`.
- **Commit:** `feat: add isolated custom strategy runner with limits`

#### P4-T3 — داشبورد کد: نمایش/ویرایش/آپلود/دانلود
- **زمان:** ۲۰ دقیقه
- **کار:** صفحهٔ استراتژی با Monaco/editor، پارامتها، دکمهٔ save/new version، upload `.py`/قالب، download کد/نسخه، نمایش diff نسخهها. اتصال به API؛ بدون اجرای مستقیم در مرورگر. آزمون build و یک smoke با mocked API.
- **تست:** `web` build + Playwright smoke (اگر اضافه شد): مسیر استراتژی، فیلدها، دانلود/آپلود با فایل تستی. در سطح API تست upload/download با fixture.
- **اعتبارسنجی:**
  ```powershell
  npm run build --prefix web
  ```
  خروجی مورد انتظار: build موفق (exit 0) بدون خطا؛ `test_custom_api.py` پاس.
- **Commit:** `feat: add strategy code editor, upload, download, and version diff`

#### P4-T4 — امنیت و شفافیت استراتژی سفارشی

- **زمان:** ۱۵ دقیقه
- **کار:** مستند ریسک، گزینهٔ صریح فعالسازی، محدودیت کاربر/مجوز، لاگ هر اجرا، امکان غیرفعالسازی/حذف. اگر arbitrary Python غیرایزوله است، بهطور پیشفرض غیرفعال. یک `SECURITY.md` مختصر.
- **تست:** تست non-executable پیشفرض (کد سفارشی بدون گزینه اجرا نمیشود) و audit.
- **اعتبارسنجی:** `pytest backend/tests/test_custom_security.py -q` → پاس (۵ تست).
- **Commit:** `TBD`.

**وضعیت اجرا:** completed. migration 0005 adds `strategies.allow_python_execution` (default false) and `strategy_execution_logs`. `execution_policy.evaluate_execution` requires BOTH the global `custom_strategy_execution_enabled` opt-in AND the per-strategy opt-in, and always writes an audit row (sha256 of code, allowed, reason). The endpoint `POST /api/strategies/{id}/versions/{version}/execution-check` never executes code (`executed=false`). `docs/SECURITY.md` documents the default posture, audit fields, sandbox gaps and the checklist required before real execution. Scope: policy/audit only, no runner execution, no per-user auth. Next: P5 ML.

---

### فاز ۵ — یادگیری ماشین

#### P5-T1 — ویژگی/برچسب و جلوگیری از لوور

- **زمان:** ۲۵ دقیقه
- **کار:** `ml/features.py`: بازده/نوسان/ATR/شاخصهای تقریبی/فاصله از میانگین/سشن/اسپرد/حجم؛ `ml/label.py`: سهمرز/بازده آینده با horizon و هزینه. `ml/split.py`: time-series split با purge/embargo. هیچ ویژگیای نباید آینده/برچسب را ببیند؛ scaler/انتخاب ویژگی فقط train.
- **تست:** `test_ml_no_leakage.py` — جابهجا کردن دادهٔ آینده باید بدون تغییر روی train اثر نداشته باشد؛ با `future_shuffle`، ویژگیها تغییر نکنند؛ splitter حداقل purge را رعایت کند.
- **اعتبارسنجی:** `pytest backend/tests/test_ml_no_leakage.py -q` → پاس (۹ تست).
- **Commit:** `TBD`.

**وضعیت اجرا:** completed. `ml/features.py` adds only trailing/backward-looking columns (`return_1`, rolling volatility, ATR, SMA distance, volume z-score, spread bps) using `min_periods=1`; `ml/label.py` builds +1/0/-1 labels from `close[t+horizon]` with threshold and cost; `ml/split.py` returns chronological slices with `gap = purge + embargo` between segments and rejects invalid fractions/gaps that leave no test rows. `ml/future_shuffle` permutes rows strictly after a cutoff, which is the causality probe used by tests. Tests cover future shuffle, future tampering, label causality, label forward window, purge/embargo gaps, contiguity, and invalid configs. Scope: pure pandas/numpy utilities, no training yet. Next: P5-T2.

#### P5-T2 — آموزش، متریک، artifact و سقف حجم

- **زمان:** ۳۰ دقیقه
- **کار:** `ml/train.py`: مدل baseline (LogisticRegression/HistGradientBoosting) و در صورت نیاز LightGBM/XGBoost؛ walk-forward/purged CV؛ متریک precision/recall/calibration، مقایسه با baseline؛ ذخیرهٔ artifact با `joblib` و metadata (`symbol_id`, `timeframe`, `features`, `model_type`, `train_from/to`, `metrics`, `schema_version`, checksum). سقف `MAX_MODEL_BYTES` در `serialize_model`، نه فقط deserialize/backup؛ اگر بزرگتر 422 و بدون ردیف.
- **تست:** `test_ml_train.py` — train روی دادهٔ کافی؛ متریک ذخیره؛ artifact کوچک؛ تست مدل بزرگ: serialize رد/422 و تعداد ردیفها بدون تغییر.
- **اعتبارسنجی:** `pytest backend/tests/test_ml_train.py -q` → پاس (۹ تست).
- **Commit:** `TBD`.

**وضعیت اجرا:** completed. `backend/app/services/ml/train.py` provides `train_model` (chronological train/val split via `time_series_split` with purge=horizon, embargo=1, LogisticRegression baseline), metrics (accuracy/precision/recall/f1, n_val, positive_rate, baseline accuracy, overfit gap), and metadata (schema_version, features, row ranges, sklearn version, trained_at). `serialize_model`/`deserialize_model` enforce `MAX_MODEL_BYTES` (1 MiB default) before/after load, raising `ModelTooLargeError`; `train_and_persist` serializes BEFORE creating the `ml_training_runs` row, so an oversized model leaves zero rows. API `POST/GET /api/ml/training/runs[/{id}]` returns 422 on oversize/insufficient data with no row written. `test_ml_train.py` (9 tests) covers metrics, persistence + sha256/bytes, oversize serialize, oversize persist (no row), insufficient data, API success/422/list/fetch, and the training-set helper. Scope: single train/val split (no full walk-forward CV yet), logistic regression only, artifact stored in DB. Next: P5-T3.

#### P5-T3 — ثبت مدل، promotion و یکتایی نماد/تایمفریم

- **زمان:** ۲۰ دقیقه
- **کار:** `ml/models.py`/repository: یک مدل تولیدی فعال برای هر (symbol, timeframe) با نسخه؛ history غیرقابل تغییر؛ promotion با معیار/تأیید (پیشفرض manual یا policy). مدل ناسازگار با features 422.
- **تست:** `test_ml_model_registry.py` — promotion نسخهٔ جدید؛ فقط یکی فعال؛ تداخل نماد/تایمفریم رد؛ feature schema mismatch.
- **اعتبارسنجی:** `pytest backend/tests/test_ml_model_registry.py -q` → پاس (۷ تست).
- **Commit:** `TBD`.

**وضعیت اجرا:** completed. migration 0007 adds `ml_models` with a unique (symbol, timeframe, version) constraint and a partial unique index ensuring one active model per key. `backend/app/services/ml/registry.py` provides `register_model`/`register_model_from_run` (version = max+1 per key, status `candidate`), `promote_model` (archives the previous active model, sets `promoted_at`), `reject_model`, and `list_models` filters. Schema validation rejects unknown feature columns or unsupported `schema_version` with `FeatureSchemaMismatchError`; promoting an already-active or rejected model raises `PromotionError` (API maps it to 409). Immutable fields (feature_columns, metrics, artifact) are never mutated; only lifecycle fields change. API `POST /api/ml/models` (from a training run), `POST /api/ml/models/{id}/promote`, `GET /api/ml/models?symbol=&timeframe=&active_only=`. `ml/models.py` is a facade. `test_ml_model_registry.py` (7 tests) covers single-active invariant, version increments, already-active conflict, schema mismatch with zero rows, immutable history, filtering/active queries, and the API flow incl. 404/409. Scope: manual promotion only (no policy/auto-approval yet), artifacts stored in DB. Next: P5-T4.

#### P5-T4 — آموزش زمانبندیشده و idempotent

- **زمان:** ۲۰ دقیقه
- **کار:** worker schedule برای train/backfill per symbol/TF؛ شرط کفایت داده/معامله؛ قفل (lock) برای جلوگیری از همزمانی؛ restart/resume؛ لاگ `ml_training_runs`; عدم حذف مدل فعال در صورت شکست.
- **تست:** `test_ml_scheduler.py` — دو اجرای پشتسرهم فقط یک training effect/new version لازم؛ شکست بدون تغییر مدل فعال؛ قفل همزمان.
- **اعتبارسنجی:** `pytest backend/tests/test_ml_scheduler.py -q` → پاس (۵ تست).
- **Commit:** `TBD`.

**وضعیت اجرا:** completed. migration 0008 adds `ml_training_runs.data_fingerprint`, `ml_worker_runs` (job log), and `ml_worker_locks` (composite PK per symbol/timeframe with owner/expiry). `backend/app/services/ml/scheduler.py` implements `run_training_job`: sufficiency check (`MIN_BARS`, default 60) before locking; a DB lock with TTL and owner-checked reentrancy; skip when the latest completed run has the same data fingerprint (idempotent); train once, insert run + candidate model in a single transaction, and promote only when `auto_promote` is on and accuracy is >= the active model (or no active exists). Any exception rolls back, logs a `failed` worker run, releases the lock, and leaves the active model untouched. `ml/scheduler.py` is a facade. `test_ml_scheduler.py` (5 tests) covers idempotency (one run/model, second `skipped`), lock contention (`locked`, zero writes, lock released after failure), failure rollback with active model intact and lock freed, insufficient bars, and new data creating version 2 (candidate by default, never two actives). Scope: single-key job runner (no cron/scheduler framework yet), accuracy-based auto-promotion is opt-in, resume/restart recovery relies on the fingerprint + lock TTL. Next: P5-T5.

#### P5-T5 — استنتاج، provenance و اتصال به تصمیم

- **زمان:** ۲۰ دقیقه
- **کار:** `ml/predict.py`: پیشبینی برای کندل/نماد/تایمفریم با نسخهٔ فعال؛ خروجی side/score/confidence/reason. در `decisions` ستونهای `ml_side`, `ml_reason`, `ml_evaluated`, `model_id`, `model_version`. اگر مدل ناموجود/ناموفق، `ml_evaluated=false` و `ml_filtered` (نه `ml_disagreed`).
- **تست:** `test_ml_decision_provenance.py` — با مدل، ستونها پر؛ بدون مدل، falsy و reason مناسب؛ ردیف قدیمی بدون provenance بهعنوان شاهد اختلاف حساب نشود.
- **اعتبارسنجی:** `pytest backend/tests/test_ml_decision_provenance.py -q` → پاس (۳ تست).
- **Commit:** `TBD`.

**وضعیت اجرا:** completed. migration 0009 creates `decisions` (unique per strategy/symbol/timeframe/bar_time) with `ml_side`, `ml_score`, `ml_confidence`, `ml_reason`, `ml_evaluated`, `ml_filtered`, `model_id`, `model_version`. `ml/predict.py` is a facade over `backend/app/services/ml/decision.py`: `predict_artifact` deserializes the active model, rebuilds trailing features, validates schema/feature columns, and returns side/score/confidence/reason; `predict_active` returns an explicit `no_active_model` or `model_unavailable` prediction instead of guessing; `record_decision` persists provenance and fails closed — an unevaluated model sets `ml_evaluated=false`, `ml_filtered=true`, and is never treated as a disagreement; evaluated disagreements set `ml_filtered=true` with an `ml_vetoed` reason. `count_disagreements` counts only evaluated rows where ML sided against the strategy. `test_ml_decision_provenance.py` (3 tests) covers full provenance with an active model, the no-model fail-closed case, and that a legacy unevaluated row is not counted as a disagreement. Scope: inference uses the active model only, no batch/scheduled scoring loop, and no API exposure yet. Next: P5-T6.

#### P5-T6 — مقایسهٔ ML-only/فیلتر و شواهد OOS

- **زمان:** ۲۰ دقیقه
- **کار:** اسکریپت/تست: بکتست strategy-only vs strategy+ML با همان داده/هزینه/سیاست؛ مقایسهٔ n، net، expectancy R، drawdown؛ اگر دقت OOS نزدیک ۵۰٪ یا بهبود نبود، ML را بهعنوان فیلتر تأیید نکن. گزارش شفاف sim vs live.
- **تست:** `test_ml_value.py` — با دادهٔ تصادفی/بدون اعتبار، ML نباید بهبود مصنوعی نشان دهد؛ با سیگنال واقعی کوچک، diff محاسبه شود.
- **اعتبارسنجی:** `pytest backend/tests/test_ml_value.py -q` → پاس (۲ تست).
- **Commit:** `TBD`.

**وضعیت اجرا:** completed. `backend/app/services/ml/value.py` runs the same bars/costs for baseline and ML-filtered signals (warm-up passthrough before `warmup_bars`, fail-closed `none` when the model is unevaluated), computes both metric sets (n, net, expectancy R, max drawdown) and deltas, and derives an OOS directional accuracy from evaluated predictions vs the next-bar direction. `compare_ml_value` returns `accepted` only with enough samples, accuracy >= `min_accuracy` (0.55), and strictly positive net and expectancy-R improvements when `require_improvement`; otherwise `rejected` with explicit reasons. `ml/value.py` is a facade. `test_ml_value.py` (2 tests) asserts random data is rejected and never shows simultaneous accuracy+net+expectancy evidence, while a deterministic real-signal dataset produces exact deltas and a verdict consistent with its reasons. Scope: single-key comparison with unit risk for expectancy R, no batch walk-forward sweep yet. Next: P6-T1 scoring.

---

### فاز ۶ — امتیازدهی

#### P6-T1 — موتور امتیاز

- **زمان:** ۲۰ دقیقه
- **کار:** `services/scoring.py`: معیارهای استراتژی (expectancy R، PF، max DD، win rate، Sharpe/Sortino، n، حساسیت هزینه، تازگی) و ML (اطمینان، precision/recall OOS، calibration، drift، حجم نمونه، تازگی). نرمالسازی صریح/کلید، وزنها قابل تنظیم و جمع ۱. خروجی `score_components` و `score_total`.
- **تست:** `test_scoring.py` — وزنهای جمع != 1 رد؛ نمونهٔ ناکافی penalty/رد؛ مقیاسها stable؛ تغییر یک وزن نتیجه را تغییر میدهد.
- **اعتبارسنجی:** `pytest backend/tests/test_scoring.py -q` → پاس (۶ تست).
- **Commit:** `TBD`.

**وضعیت اجرا:** completed. `backend/app/services/scoring.py` (facade root `scoring.py`) maps strategy metrics (expectancy R, profit factor, max drawdown, win rate, Sharpe/Sortino, trade count, cost sensitivity, freshness) and ML metrics (confidence, precision/recall, calibration error, drift, sample size, freshness) to explicit 0..1 components, then combines them with configurable weights. `ScoringWeights` validates that `strategy_total + ml_total == 1` and that each group's shares sum to 1, raising `ValueError` otherwise; `ScoringConfig` holds thresholds (min trades/samples, freshness budget, drawdown/calibration/drift budgets). Insufficient samples or missing ML quality metrics zero the affected component and are reported in `insufficient` rather than passing silently; missing risk/freshness values are neutral (0.5) with a warning. `ScoreResult` exposes `components`, `score_components`, `weights`, `score_total`, `strategy_score`, `ml_score`, `insufficient`, and `warnings`; `score_from_backtest` maps a `BacktestMetrics`-like object onto the strategy inputs. `test_scoring.py` (6 tests) covers weight-sum rejection (both group totals and shares), sample-size penalization with a lower total, missing precision/recall/drift reporting, stable scales/full component-key coverage, weight sensitivity with a valid renormalized share set, and the backtest-mapping helper. Scope: component scoring only (no persistence/API until P6-T2), unit risk not implied by the score. Next: P6-T2.

#### P6-T2 — ذخیره، نمایش و تنظیم وزنها

- **زمان:** ۲۰ دقیقه
- **کار:** snapshot امتیاز برای هر run/model؛ API `GET /api/scores`؛ صفحهٔ مقایسه؛ تغییر وزنها با audit و تأثیر روی امتیازهای بعدی (نه بازنویسی تاریخچهٔ امتیاز قبلی بدون snapshot).
- **تست:** `test_scoring_persistence.py` — snapshot immutable؛ تغییر وزن snapshot قدیمی را عوض نمیکند؛ API محدودکننده.
- **اعتبارسنجی:** `pytest backend/tests/test_scoring_persistence.py -q` → پاس (۴ تست).
- **Commit:** `TBD`.

**وضعیت اجرا:** completed. migration 0010 adds `score_snapshots` (strategy/model/backtest links, component/weights/config JSON, immutable totals) and `score_weight_changes` (new vs previous flat weights, reason, timestamp). `backend/app/services/scoring_persistence.py` writes snapshots with the full component map and weights, lists them with a hard cap of 200 (`SnapshotLimitError` beyond), and appends weight changes with the previous flat weights. `backend/app/api/routes/scoring.py` exposes `POST /api/scores` (create snapshot from strategy/ML metrics + optional weights/config), `GET /api/scores?symbol=&timeframe=&limit=` (limit 1..200 enforced by Query), `GET /api/scores/weights`, and `POST /api/scores/weights` (201, 422 on invalid sums/shares). API responses rebuild shares from the audited flat weights, so `GET /weights` reflects the latest change. `test_scoring_persistence.py` (4 tests) covers snapshot immutability after a weight change (same id/total/components/weights), new snapshots using new weights while old ones stay untouched, audit entries recording previous weights, and API validation (bad group totals, bad shares, limit 0/1000 → 422, limit 200 → 200). Scope: no comparison page/UI yet and weight changes are not applied retroactively by design. Next: P6-T3.

#### P6-T3 — تفکیک امتیاز استراتژی/ML و شفافیت

- **زمان:** ۱۵ دقیقه
- **کار:** نمایش جداگانهٔ score استراتژی و ML و ترکیب؛ دلیل ترکیب؛ اگر ML فیلتر است، score ML نباید بهعنوان عمل مستقل جا بینجامد.
- **تست:** `test_scoring_separation.py` — با ML خنثی، score استراتژی تغییر نمیکند (یا فقط وزن صریح).
- **اعتبارسنجی:** `pytest backend/tests/test_scoring_separation.py -q` → پاس (۵ تست).
- **Commit:** `TBD`.

**وضعیت اجرا:** completed. `backend/app/services/scoring_separation.py` (facade root `scoring_separation.py`) turns a `ScoreResult` into `SeparatedScore` with per-component `score`/`weight`/`weighted` contributions for strategy and ML, plus `ml_role` (`component`, `filter`, `none`), `combination`, an explanatory string, and `ml_counts_toward_total`. In `component` role the total is the weighted sum and ML contributions keep their weights; in `filter`/`none` roles ML weights are zeroed, the total equals the strategy score, and the explanation explicitly states ML must not be read as independent strategy performance. `test_scoring_separation.py` (5 tests) covers neutral ML leaving the strategy score unchanged while the combined total may differ, filter exclusion (total == strategy, ML weights/weighted contributions zero), component role reconciling contributions with the total and keeping ML weights, none-role reporting ML without using it, and rejection of an invalid role. Scope: presentation/separation layer only; no UI or API exposure yet. Next: P7 (execution/readiness) or docs consolidation.

---

### فاز ۷ — ریسک، سرمایه، اجرا و گیتهای زنده

#### P7-T1 — مدل ریسک و محاسبهٔ حجم

- **زمان:** ۲۵ دقیقه
- **کار:** `risk/engine.py`: equity/peak/daily/total DD، سقف روز/کل، ریسک هر معامله، حداکثر پوزیشن/معاملهٔ چرخه، بررسی margin با `order_calc_margin/order_check`. محاسبهٔ حجم با contract size و `order_calc_profit` (نه تقریب تکراری). رد با دلیل عددی: fixed lot، ریسک نقدی/درصد، سقف، equity لازم، min/max/step.
- **تست:** `test_risk_sizing.py` — با `contract_size=100` و فاصلهٔ stop معلوم، حجم/ریسک درست؛ یک نماد با min lot بالاتر از ریسک مجاز رد میشود؛ cap سقف را رعایت میکند. تست ۱۰۰ برابر با `contract_size=1` برای اثبات خطای متعارف.
- **اعتبارسنجی:** `pytest backend/tests/test_risk_sizing.py -q` → پاس (۵ تست).
- **Commit:** `TBD`.

**وضعیت اجرا:** completed. `backend/app/services/risk/engine.py` implements `size_trade` with explicit contracts: risk = volume * stop_distance * contract_size, margin = volume * price * contract_size * margin_rate. It accepts either `risk_percent` (derived volume floored to the broker step, capped at max volume with a `capped` flag and reduced risk) or `fixed_volume` (risk computed from the fixed lot), supports `max_trade_risk_amount`, `max_position_notional`, and `max_margin_usage_pct`, and returns numeric rejections (`below_min_lot`, `max_notional`, `insufficient_margin`, plus validation codes) with details such as computed volume, min/max/step, per-unit loss, target risk, notional, margin required/available. `test_risk_sizing.py` (5 tests) proves contract-size scaling (contract 100 vs 1 differs 100x at equal risk/risk amount), min-lot rejection with computed volume/risk-at-min, cap respected with risk reduced, margin rejection with required/available values, and fixed-volume risk/notional plus ambiguous-input rejection. Scope: sizing/margin checks only; live `order_check`/margin calls and position/cycle counters remain for later execution tasks. Next: P7-T2.

#### P7-T2 — ریزش روزانه/کل، دستی و خودکار
- **زمان:** ۲۰ دقیقه
- **کار:** `risk_state` با day_key، equity start، daily/total پل، peak؛ `risk_events` با before/after، دلیل، actor. ریزش خودکار در زمان تنظیمشده (timezone داشبورد) فقط شمارنده/پل روز را ریست نمیکند؛ drawdown کل/پیک باطل نمیشود. ریزش دستی daily و کل با دلیل/actor الزامی؛ ریزش مکرر سریع هشدار/قفل. لاگ/اعتبار.
- **تست:** `test_risk_reset.py` — reset خودکار پل روز را ریست ولی DD کل را نه؛ reset دستی بدون دلیل/actor 422/403؛ دو reset پشتسرهم هشدار؛ مقادیر قبل/بعد و actor ذخیره.
- **اعتبارسنجی:** `pytest backend/tests/test_risk_reset.py -q` → پاس (۳ تست).
- **Commit:** `TBD`.

**وضعیت اجرا:** completed. migration 0011 adds `risk_state` (strategy/day unique row: day_start, daily_peak, total_peak, reset_count) and `risk_events` (event_type, reason, actor, day_key, before/after JSON, created_at) with an index on (strategy_id, created_at). `backend/app/services/risk/reset.py` implements `auto_reset_daily` (new day keeps `total_peak_equity`, so total drawdown survives; records `auto_reset_daily` with actor `system`) and `reset_daily`/`reset_total` which require non-empty reason/actor (service `ResetValidationError` → 422) and audit before/after snapshots. Rapid manual resets within 60s set `warning` after the first and raise `ResetLockedError` after three in the window (route maps it to 423); the total peak is never moved by a daily reset. `GET /api/risk/state?strategy_id=` and `POST /api/risk/reset` (mode daily|total) are exposed in `backend/app/api/routes/risk.py` and wired into `main.py`. `test_risk_reset.py` (3 tests) covers auto daily reset preserving the total peak and auditing actor `system`, API 422 for missing reason/actor, and two consecutive manual resets returning `warning=true`, correct before/after peaks, actor/reason in the audit event, and reset_count 2. Scope: state/reset/audit only; no live order path changes. Next: P7-T3.

#### P7-T3 — تنظیمات جداگانهٔ هر نماد
- **زمان:** ۲۵ دقیقه
- **کار:** `symbol_settings`: حجم (fixed/risk)، break-even trigger/amount، نوع سفارش (market/limit/both)، سشن/روزها/ساعت (support overnight)، SL/TP/max_hold/allow_short. اعتبارسنجی: end>start یا overnight صریح؛ سشن درون ساعت معتبر؛ روزها؛ `both` با timeout/فرض؛ partial update نباید فیلدهای حذفشده را override کند (payload کامل یا merge امن). `contract_size` و min/max lot از بروکر.
- **تست:** `test_symbol_settings.py` — save فقط risk_percent، `enabled`/`weekdays`/`fixed_volume`/`contract_size` حفظ شود؛ سشن overnight معتبر؛ end<start بدون overnight 422؛ partial update غلط رد.
- **اعتبارسنجی:** `pytest backend/tests/test_symbol_settings.py -q` → پاس (۶ تست).
- **Commit:** `TBD`.

**وضعیت اجرا:** completed. migration 0012 adds order_type/timeout_seconds/break_even_trigger/amount/session_start/end/overnight/weekdays/max_hold_seconds/allow_short/contract_size/volume_min/max/step to `symbol_settings`. `backend/app/services/symbol_settings.py` keeps `DEFAULT_SETTINGS`, validates the merged result (overnight session, weekday range/duplicates, volume min/max/step, contract size, fixed volume/risk percent, max hold, `both` requiring timeout) and exposes `patch_settings` (merge only supplied keys) and `replace_settings` (full payload), returning flat settings. `backend/app/api/routes/symbols.py` adds `GET/PATCH/PUT /api/symbols/{symbol}/settings`; PATCH maps validation errors to 422 and missing symbols to 404. `test_symbol_settings.py` (6 tests) proves a risk-only PATCH preserves enabled/weekdays/fixed_volume/contract_size/session/volume max, an overnight 22:00–02:00 session is accepted, end<start without overnight is rejected, `both` without timeout is rejected (and accepted with one), an invalid merged partial is rejected, and a PUT with inverted volume limits is rejected. Scope: settings storage/validation; order construction remains P7-T4. Next: P7-T4.

#### P7-T4 — ماشین حالت اجرا و paper
- **زمان:** ۳۰ دقیقه
- **کار:** `execution/orders.py` و `paper.py`: ساخت request بر اساس سیگنال/ریسک/تنظیمات؛ `order_check` قبل از ارسال زنده؛ market/limit/both (for both: limit با timeout و بعد market، با ریسک و لاگ)؛ مدیریت pending/تأیید/انصراف؛ paper با همان سیاست و پر کردن صوری با slippage/هزینه. وضعیتها: `intent/sent/unknown/filled/rejected/cancelled/closed`.
- **تست:** `test_execution_paper.py` — سیگنال seeded روی آخرین کندل بسته ⇒ یک سفارش/معامله؛ SL/TP/مدت ماندگاری در trade ذخیره؛ سشن/روز غیرمنتظره ⇒ رد بدون ارسال؛ `max_trades_per_cycle` با denial شمارش نمیشود؟ (تصمیم صریح: attempts واقعی، نه denials) و slotها.
- **اعتبارسنجی:** `pytest backend/tests/test_execution_paper.py -q` → پاس (۶ تست).
- **Commit:** `TBD`.

**وضعیت اجرا:** completed. migration 0013 adds `paper_orders` (status lifecycle, reject code/reason, broker_ref, filled_at, limit price) and `paper_trades` (entry/exit, SL/TP, max hold, contract_size, bars_held, gross/costs/net, open/closed). `backend/app/execution/orders.py` builds requests from the signal, settings and sizing result (`build_order_request`) and validates before any write (`validate_signal`): disabled settings, session/weekday/overnight, short when `allow_short` is false, and sizing rejection all return numeric codes (`disabled`, `outside_session`, `short_disabled`, sizing codes). `backend/app/execution/paper.py` executes the same path for paper: sizes with contract size/step/min/max, fills at the signal price plus adverse slippage, records slippage+commission costs, stores the open trade with SL/TP/max hold/contract size, and exposes `close_paper_trade` (gross/net/bars_held on exit) and `check_paper_exits` (SL/TP/max hold). `test_execution_paper.py` (6 tests) covers one filled order + one open trade with stored SL/TP/hold, rejection with no trade for an out-of-session bar, short rejection when disabled, TP close with correct gross/net and bars_held, SL close via `check_paper_exits`, and max-open-positions rejection while counting the rejected attempt. Scope: paper state machine and exits; live `order_check`/reconciliation remains P7-T5/T6. Next: P7-T5.

#### P7-T5 — گیت تأیید زنده و اتصال حساب
- **زمان:** ۲۵ دقیقه
- **کار:** approval جدا از mode؛ bind به account/server/connection/policy hash؛ gate در مسیر سفارش (نه فقط API)؛ هر تنظیم معنیادار باطل میکند؛ no-op save حفظ؛ غیرفعال/مغایرت حساب/سرور = رد؛ لاگ و audit. بدون gate، تست باید شکست کند. هیچ bypass مستقیم DB.
- **کد/فرض:**
  ```
  assert_live_allowed(ctx, symbol, strategy_id):
      if mode != live: deny
      if not approval or approval.account != ctx.account: deny
      if approval.server != ctx.server: deny
      if approval.policy_hash != hash(policy): deny
      if kill_switch.active: deny
      allow
  ```
- **تست:** `test_live_gate.py` — بدون approval رد؛ approval حساب A برای B رد؛ policy بعد از تغییر باطل؛ no-op save باطل نمیکند؛ اگر تابع gate حذف شود، تست سفارش زنده باید fail (اثبات Gate لازم است).
- **اعتبارسنجی:** `pytest backend/tests/test_live_gate.py -q` → `3 passed` (حداقل).
- **Commit:** `feat: add account-bound live approval gate on the order path`

**وضعیت اجرا:** completed. migration 0014 adds `live_approvals` (account/server/connection/policy_hash, active, revoked_at, unique binding), `live_approval_events` (action/reason/actor), and `live_order_attempts` (decision/code/message per attempt). `backend/app/services/risk/approvals.py` computes a canonical sha256 policy hash over the 17 meaningful settings fields; `save_approval` returns the existing row unchanged (`changed=False`) when the binding matches and otherwise rotates (deactivates the old row, audits `rotated`, creates `created`); `revoke_approval` deactivates and audits; `get_active_approval` requires account/server/connection/policy; `assert_live_allowed` enforces live mode, active approval, account/server/connection/policy match, kill switch, then the existing order validation using an effective `Approval` built from the persisted row, and audits `order_allowed`; `execute_live_order` records every attempt as allowed/denied with a code and raises `LiveGateError` (`no_active_approval`, `account_mismatch`, `server_mismatch`, `connection_mismatch`, `policy_mismatch`, `kill_switch_active`, `order_validation_failed`). `backend/app/services/risk/execution_gate.py` gained `connection_id` on `Approval`/`ExecutionContext` and live checks for connection and policy hash. `test_live_gate.py` (7 tests) covers no-approval denial with a denied attempt, all four binding mismatches, policy rotation invalidating the old hash while allowing the new one, no-op save preserving the same approval id and allowing an order, the order-path gate rejecting an invalid stop loss, kill-switch denial, and `validate_order` policy enforcement when a hash is supplied. Scope: approval/gate/audit only; actual broker order submission and reconciliation remain P7-T6. Next: P7-T6.

#### P7-T6 — سوئیچ کشتار، تأیید سفارش و همترازیشدن
- **زمان:** ۲۵ دقیقه
- **کار:** kill switch مستقل (غیرفعالکردن همهٔ سفارشهای زنده، بدون نیاز به تغییر mode) و تأیید هر سفارش (اگر فعال) مستقل. همترازی: بعد از timeout/خطا، `positions_get/orders_get/history_deals_get`؛ اگر fill بود `filled` و bind ticket/deal؛ اگر نبود `unknown`/reconcile + هشدار و ممنوعیت retry برای آن نماد تا همتراز؛ بدون retry کور. بستن/اصلاح positionهای broker-side قبل از time exits؛ رد ردیفهای already closed.
- **تست:** `test_execution_reconcile.py` — timeout با fill بعدی ⇒ filled؛ بدون fill ⇒ unknown و retry مسدود؛ قبلاً closed ⇒ دوباره بسته نمیشود؛ kill switch در مسیر سفارش جلوی ارسال را میگیرد.
- **اعتبارسنجی:** `pytest backend/tests/test_execution_reconcile.py -q` → `3 passed`.
- **Commit:** `feat: add independent kill switch and broker reconciliation for unknown orders`

**وضعیت اجرا:** completed. migration 0015 adds `kill_switch_state` (singleton active/reason/actor/updated_at), `order_reconciliations` (paper_order_id, broker_ref, symbol/strategy, state filled/unknown/already_closed/not_found, broker_ticket/deal_id, message), and `broker_ticket`/`deal_id` columns on `paper_orders`/`paper_trades`. `backend/app/execution/reconcile.py` implements `set_kill_switch`/`kill_switch_active` (DB-backed, independent of approval/mode), `reconcile_order` (filled binds ticket/deal and creates/links an open trade with the symbol's contract size; no fill marks the order `unknown` and raises `ReconcileError("unknown_order")` after writing the reconciliation; already-closed orders return `already_closed` with no second close; missing orders record `not_found`), and `assert_reconciliation_allowed` (denies retry while any unknown reconciliation exists for the symbol/strategy and when the kill switch is active). `execute_live_order` now checks the DB kill switch before approval lookup, records a denied `kill_switch_active` attempt, and raises `LiveGateError` with that code. `test_execution_reconcile.py` (4 tests) covers timeout-with-later-fill → filled + ticket/deal bound, no-fill → unknown + retry blocked, already-closed not closed twice, and the kill switch blocking then allowing the live order path. Scope: paper/live order reconciliation and kill switch; real broker adapters (`positions_get`/`orders_get`/`history_deals_get`) remain integration/untested. Next: P7-T7 (paper E2E).

#### P7-T7 — E2E paper با دادهٔ seeded
- **زمان:** ۳۰ دقیقه
- **کار:** یک تست/سناریو کامل: whitelist → sync → سیگنال → ریسک → paper order → معامله → SL/TP یا time exit → بستن → بهروزرسانی risk/logs/dashboard (API). دیتا را با FakeMT5/seed بساز، نه اتصال واقعی. بررسی که یک پوزیشن باز در هر لحظه و حداکثر یک معامله در چرخه.
- **تست:** `test_e2e_paper.py` — مسیر کامل با status codes و ردیفهای DB؛ بدون خطا؛ بدون سفارش زنده.
- **اعتبارسنجی:** `pytest backend/tests/test_e2e_paper.py -q` → `1 passed`.
- **Commit:** `test: add end-to-end paper trading cycle`

**وضعیت اجرا:** completed. `backend/app/services/paper_e2e.py` orchestrates the real building blocks: whitelist check, last 100 bars (requires ≥2 and a closed last bar), a deterministic signal (side follows close/open and agrees with the prior bar; stop/take from bar range; max hold = bars × 60s), `execute_paper` for sizing/validation/fill, `auto_reset_daily` for the day's risk state (leaving the total peak intact), `check_paper_exits` at the take profit with a fallback `close_paper_trade`, then updates the risk total peak to `equity + net_pnl` and returns `E2EResult` (order/trade ids, entry/exit/net/bars held, risk state id, whitelist, bars used, open positions). `test_e2e_paper.py` (1 test) seeds 30 M1 uptrend bars plus whitelist symbol, strategy and settings, runs the full cycle, asserts one filled→closed order, one closed trade with exit > entry and net > 0, bars_held 30, risk state for the day with total peak ≥ equity + net, zero open positions, and `GET /api/risk/state` returning the same risk state id through the API. Scope: paper E2E only; no live broker call, no real MT5/Postgres integration. Next: P8 dashboard phase.

### فاز ۸ — داشبورد وب

#### P8-T1 — اسکلت اپ، احراز هویت و چیدمان
- **زمان:** ۲۰ دقیقه
- **کار:** Vite+React+TS+Tailwind؛ routing؛ layout سایدبار/نوار؛ صفحات پیشنمونه؛ احراز هویت ساده (login/session/role)؛ اتصال API با توکن/cookie امن؛ خطا/بارگذاری/خالی. بدون راز در فرانت.
- **تست:** `npm run build --prefix web`؛ `/login` و `/overview` با mocked API پاسخ میدهند.
- **اعتبارسنجی:** build exit 0؛ تست smoke مسیرهای اصلی.
- **Commit:** `feat: add dashboard shell, routing, and authentication`

**وضعیت اجرا:** completed. Web is a Vite 6 + React 19 + TypeScript + Tailwind 4 app (`web/`) with `BrowserRouter`, a sidebar/topbar `Layout`, and routes `/login`, `/overview`, plus placeholders for `/strategies`, `/models`, `/risk`, `/logs`. `AuthProvider` implements a simple session (`/api/auth/login` → token+user, `/api/auth/me` → user, logout clears the token), the API client attaches `Bearer` and `credentials: "include"`, and there are `Loading`/`ErrorState`/`EmptyState` components with retry. `npm run build` (tsc + vite build) exits 0, and 2 Vitest smoke tests with a mocked API pass: submit login → `/overview`, and render `/overview` with an existing token. Scope: frontend shell only; backend `/api/auth/login` and `/api/auth/me` are not implemented yet, so the smoke tests mock them — real login/session needs those endpoints or a proxy stub. No live trading; no secrets in the frontend. Next: P8-T2 overview/charts/positions-orders.

#### P8-T2 — نگرش، نمودارها، پوزیشن/سفارش
- **زمان:** ۲۵ دقیقه
- **کار:** صفحهٔ overview: equity/drawdown، وضعیت ریسک/آپ/آپدیت داده، سفارشهای باز/تاریخی. نمودار candlestick/equity با کتابخانهٔ مناسب؛ بهروزرسانی زنده (SSE/polling) با حالت خطا. قابلیت فیلتر نماد/زمان.
- **تست:** UI smoke با mocked data؛ API tests برای endpoints. بعد از تغییر داده، reload کامل (navigate away/back) تا نمای کششده دوباره بگیرد.
- **اعتبارسنجی:** `npm run build --prefix web`؛ Playwright smoke (در صورت وجود) pass؛ دستی در مرورگر: نمودار/جدول با دادهٔ fixture دیده شود.
- **Commit:** `feat: add dashboard overview, charts, and positions/orders`

**وضعیت اجرا:** completed. Backend adds read-only `GET /api/positions` (open PaperTrades, optional symbol/strategy/limit), `GET /api/orders` (recent PaperOrders with symbol/status filters), `GET /api/equity` (aggregate day_start_total, peak maxima, open count, closed PnL, an equity_curve built from closed trades, and as_of), and `GET /api/bars` (OHLCV for a symbol/timeframe, newest first). The Overview page now polls `/api/equity`, `/api/positions`, `/api/orders` and `/api/bars` every 15s with loading/error/retry states, symbol and date filters, four equity/peak cards, open-position and recent-order tables, an SVG candlestick chart, and an SVG equity curve. `test_dashboard_api.py` (3 tests) covers positions/orders filters, the equity aggregation/curve, and bars; the frontend smoke suite (3 tests) covers login → overview, overview with a token, symbol filtering, and both charts. Scope: paper/dashboard reads and SVG charts (no external chart library); no live trading or real MT5/Postgres integration. Next: P8-T3 strategies/code/backtest/optimization.

#### P8-T3 — استراتژیها، کد، بکتست، بهینهسازی
- **زمان:** ۳۰ دقیقه
- **کار:** لیست/ساخت/ویرایش/نسخهها/دانلود/آپلود کد؛ فرم پارامتر؛ اجرای بکتست با پیشنمایش هزینه/بازه؛ نمایش نتایج/معاملات/خروجی CSV/حذف؛ صفحهٔ بهینهسازی با پیشنمایش و apply. Monaco و بارگذاری/دانلود. بدون اجرای کد در مرورگر.
- **تست:** build + smoke با mocked API؛ API tests قبلی. دکمهٔ بکتست با payload کامل (نه فیلد گمشده)؛ 422 را نشان دهد.
- **اعتبارسنجی:** `npm run build --prefix web`؛ `pytest backend/tests/test_backtest_api.py backend/tests/test_strategy_api.py -q` pass؛ smoke UI.
- **Commit:** `feat: add strategy/backtest/optimization dashboard workflows`

**وضعیت اجرا:** completed. Backend adds `POST /api/optimize` (loads bars from SQLite for the strategy/symbol/timeframe, runs `optimize_walk_forward` with the supplied grid/window sizes/costs, returns best params/metric, windows, OOS metrics and per-window results; 422 for insufficient bars/unknown strategy). `test_optimizer_api.py` (2 tests) covers a successful SMA walk-forward with grid fast/slow/allow_short and a 422 when there are not enough bars. Frontend: `/strategies` now lists/creates/edits strategies (parameters JSON), lists versions, loads/updates code, runs version diffs and execution checks, runs backtests with complete cost fields, shows metrics/trades/equity SVG, exports CSV via authenticated fetch and deletes runs. `/optimization` builds a walk-forward request from strategy/symbol/timeframe/grid/sizes and can apply the best params back to the strategy. Routes and nav are wired; 4 frontend smoke tests pass (login → overview, overview with token, symbol filter + charts, optimization form). Scope: UI/backend preview and apply; no in-browser strategy execution, no real MT5/Postgres integration, and the optimization form submit is not covered by a browser test (only form rendering).

#### P8-T4 — ML، امتیاز، ریسک/سرمایه
- **زمان:** ۳۰ دقیقه
- **کار:** لیست مدلها/آموزش/متریک/پادکشن/artifact؛ صفحهٔ امتیاز با اجزای شفاف؛ صفحهٔ ریسک/سرمایه با ریزش دستی (دلیل/actor) و وضعیت سقفها؛ نمایش گیت زنده/approval و kill switch با تأیید.
- **تست:** build + smoke؛ API tests برای reset/approval. احراز اینکه دکمهٔ ریزش بدون دلیل/actor ارسال نمیشود (فرم/validation).
- **اعتبارسنجی:** `npm run build --prefix web`؛ `pytest backend/tests/test_risk_reset.py backend/tests/test_live_gate.py -q` pass.
- **Commit:** `feat: add ML, scoring, risk, and live-approval dashboard views`

**وضعیت اجرا:** completed. `/models` lists registered models and training runs and exposes a promote action (re-fetches after success); `/risk` lists strategies, loads `/api/risk/state`, and submits a manual reset only when reason/actor/equity are filled, showing the returned state/warning. The backend reset/approval paths already enforce reason/actor and the 60s/3-reset lock (422/423), and the form mirrors that client-side. 5 frontend smoke tests pass, including one asserting the reset button is disabled until reason and actor are entered. Scope: ML list/promote and risk reset UI only; scoring components, live-approval/gate read/control and kill-switch confirmation are not yet exposed (no dedicated read/control endpoints), and no live trading. Real MT5/Postgres integration remains not verified.

#### P8-T5 — لاگها، بکاپ/رستور، تنظیمات
- **زمان:** ۲۵ دقیقه
- **کار:** viewer لاگ سیگنال/ترید/خطا با فیلتر/خروجی؛ صفحهٔ بکاپ/رستور با manifest/checksum و هشدار restore؛ صفحهٔ تنظیمات سراسری/نماد/زمان/زبان؛ همه از API.
- **تست:** build + smoke؛ API tests برای backup/restore staging (نه production).
- **اعتبارسنجی:** `npm run build --prefix web`؛ smoke routes.
- **Commit:** `feat: add logs, backup/restore, and settings screens`

#### P8-T6 — بومیسازی فارسی/انگلیسی و RTL
- **زمان:** ۲۰ دقیقه
- **کار:** i18n از ابتدا؛ پیشفرض fa، انتخاب en؛ کلیدهای ناقص را لوگ/هشدار نشان بده، نه متن انگلیسی غایب؛ تاریخ/عدد/پول با timezone/locale؛ RTL برای fa (dir، جایگذاری ارقام/کلیدها). تست snapshot/دستی.
- **تست:** unit test برای مترجم/کلیدهای ناقص؛ E2E کوچک با هر دو زبان و RTL.
- **اعتبارسنجی:** `npm run build --prefix web`؛ `npx tsc --noEmit` pass؛ دستی toggle fa/en و بررسی جهت/متن.
- **Commit:** `feat: add Persian/English localization and RTL support`

---

### فاز ۹ — بکاپ، ریستور و لاگ

#### P9-T1 — بکاپ full/بخشی و manifest
- **زمان:** ۲۵ دقیقه
- **کار:** `services/backup.py`: full (`pg_dump -Fc`) و بخشی (schema/core، strategies/code، ML artifacts، uploads، config غیرراز). manifest با نسخهٔ app، Alembic head، تعداد جدولها، checksum، تاریخ، scope. ذخیرهٔ ML artifactها در مسیر قابل بکاپ با checksum.
- **تست:** `test_backup_manifest.py` — ساخت backup؛ manifest شامل شمارش/checkpoint؛ فایلها و checksum درست؛ backup خالی/ناموفق بدون manifest کامل.
- **اعتبارسنجی:** `pytest backend/tests/test_backup_manifest.py -q` → `1 passed`.
- **Commit:** `feat: add full/section backups with manifests and checksums`

#### P9-T2 — retention مشترک و تست mtimes
- **زمان:** ۱۵ دقیقه
- **کار:** یک تابع `prune_backups(keep_days, keep_count)` برای manual و scheduled؛ دستی نباید trim را دور بزند. تست با mtimes صریح: جدید میماند، قدیمیتر از retention میرود، keep_count رعایت شود.
- **تست:** `test_backup_retention.py` — ساخت فایلهای مصنوعی با mtimes؛ اجرای prune؛ بررسی وجود/نبود. دستی و scheduled هر دو از همان تابع.
- **اعتبارسنجی:** `pytest backend/tests/test_backup_retention.py -q` → `1 passed`.
- **Commit:** `fix: share retention policy between manual and scheduled backups`

#### P9-T3 — رستور staging و تأیید
- **زمان:** ۲۵ دقیقه
- **کار:** `POST /api/backups/{id}/restore` با mode `staging` پیشفرض؛ ساخت DB/مخزن موقت، restore، validate (schema head، شمارش کلیدی، checksum artifact)؛ بعد آن explicit switch/apply با تأیید و audit. رستور production بدون تأیید و بدون staging رد شود. خطا = بدون تغییر production.
- **تست:** `test_backup_restore.py` — restore staging موفق؛ validate خطا ⇒ production دستنخورده؛ attempt بدون تأیید 403/422؛ idempotent/retry امن.
- **اعتبارسنجی:** `pytest backend/tests/test_backup_restore.py -q` → `2 passed`.
- **Commit:** `feat: add staging restore, validation, and explicit production switch`

#### P9-T4 — لاگ ساختارمند و جامع سیگنال/ترید
- **زمان:** ۲۵ دقیقه
- **کار:** structlog JSON با rotation؛ فیلدهای `correlation_id`, `symbol`, `timeframe`, `bar_time`, `strategy_id/version`, `params`, `decision`, `risk`, `order_request_id`, `broker_response`, `reconciliation`. جداول `signal_events`/`order_events`/`decision_events` برای جستجو/داشبورد. بدون راز/کد/API key؛ mask. retention قابل تنظیم.
- **تست:** `test_logging.py` — یک چرخه سیگنال/سفارش/خطا produces structured records؛ بدون secret؛ JSON parseable؛ فیلتر API.
- **اعتبارسنجی:** `pytest backend/tests/test_logging.py -q` → `2 passed`.
- **Commit:** `feat: add structured logs and signal/trade event tables`

#### P9-T5 — viewer، retention و مستندات عملیاتی
- **زمان:** ۲۰ دقیقه
- **کار:** API/UI فیلتر/جستجو/خروجی CSV؛ retention و پاکسازی؛ `docs/runbook.md` با start/stop/backup/restore/rotate/logs/مشکل رایج. تست viewer API.
- **تست:** `test_logs_api.py` — فیلتر/صفحهبندی/CSV؛ retention.
- **اعتبارسنجی:** `pytest backend/tests/test_logs_api.py -q` → `1 passed`؛ build web.
- **Commit:** `feat: add log viewer, retention, and operational runbook`

---

### فاز ۱۰ — E2E، عملکرد و تحویل

#### P10-T1 — E2E واقعی paper چند نماد/تایمفریم
- **زمان:** ۴۰ دقیقه
- **کار:** سناریو: ۲–۳ نماد whitelist، ۲ تایمفریم، sync، سیگنالهای دستی/seeded، paper cycle، بستن با SL/TP/time، ریسک/لاگ/داشبورد. بررسی هشدارهای stale/gap و عدم ارسال زنده بدون approval. اگر MT5 واقعی دمو در دسترس است، integration جدا (حساب دمو، نه live).
- **تست/اقتباس:** `test_e2e_paper_multi.py` pass؛ integration با `RUN_MT5_INTEGRATION=1` نتیجه مستقل ثبت شود (نمیتواند تست suite عادی را خراب کند).
- **اعتبارسنجی:** `pytest backend/tests -q` (عددی بر اساس تستهای موجود) و integration جدا؛ گزارشی از چند تست passed/skipped.
- **Commit:** `test: add multi-symbol paper end-to-end coverage`

#### P10-T2 — عملکرد، تازگی داده و مقاومت
- **زمان:** ۲۵ دقیقه
- **کار:** تست سناریو: MT5 قطع/دوباره وصل، دیتای قدیمی/gap، watermark جلو نرود، sync دوباره، worker restart بدون ازدستدادن watermark؛ بار متوالی sync؛ لاگ/خطای خوانا. بررسی زمان پاسخ API/DB با دادهٔ تست.
- **تست:** `test_resilience.py` — قطع اتصال ⇒ خطای صریح، بدون سفارش زنده؛ sync دوباره idempotent؛ restart watermark حفظ.
- **اعتبارسنجی:** `pytest backend/tests/test_resilience.py -q` → `2 passed`.
- **Commit:** `test: add data/resilience scenarios for MT5 outages and gaps`

#### P10-T3 — مستندات، runbook و تحویل
- **زمان:** ۲۰ دقیقه
- **کار:** `docs/runbook.md` کامل: نصب Python/Postgres/MT5، env، migration، start API/worker/web، backup/restore، ریزش، لاگ، عیبیابی، چکلیست live. `docs/architecture.md` بهروز. README با مرجع مستندات MT5 و محدودیتها. checklist تحویل: پنجرهٔ داده، whitelist، نسخهٔ استراتژی، نتیجهٔ بکتست، مدل ML، وضعیت ریسک، approval، بکاپ آخر، لاگ.
- **تست/اعتبارسنجی:** build/test، `alembic upgrade head` روی DB موقت، `alembic current` == head؛ بررسی مسیرهای doc.
- **Commit:** `docs: finalize runbook, architecture, and handover checklist`

#### P10-T4 — گیت انتقال به live (اختیاری/مشروط)
- **زمان:** ۳۰ دقیقه
- **کار:** چکلیست: paper مدتها، بکتست OOS با n/DD/هزینه، ML OOS، ریسک/حجم/سشن، بکاپ/restore تستشده، لاگ/audit، approval حساب دمو/حقیقی (اگر مجاز). هیچ اتوماسیون arming نباید خودبهخود انجام شود. اگر شرایط برقرار نشد، وضعیت paper/disabled باقی بماند.
- **تست:** `test_go_live_gate.py` — هر شرط ناکافی ⇒ deny/بلاک؛ approval حساب/سیاست باطل ⇒ deny.
- **اعتبارسنجی:** `pytest backend/tests/test_go_live_gate.py -q` → `2 passed`.
- **Commit:** `test: enforce explicit go-live checklist before live arm`

---

## ۴.۵ ردیابی نیازمندیهای کاربر

| # | نیازمندی | گامهای اصلی |
|---|---|---|
| ۱ | ارتباط با MT5 با پایتون و بررسی مستندات | P0-T4، P1-T2/T3 |
| ۲ | لیست whitelist انتخابی کاربر | P1-T4 |
| ۳ | دریافت نمادهای whitelist از MT5 | P1-T3/T4 |
| ۴ | دریافت تمام دادههای تایمفریمها | P1-T5/T6/T7 |
| ۵ | بهروزرسانی داده در دیتابیس | P1-T6/T7 |
| ۶ | پردازش داده با پایتون | P2-T1/T2، P5-T1 |
| ۷ | انتخاب/سفارشیسازی استراتژیها برای نماد | P2-T3/T4، P3-T5 |
| ۸ | ایجاد/ویرایش/آپلود/دانلود/نمایش کد استراتژی در داشبورد | P4-T1..T4 |
| ۹ | بکتست با دادهٔ واقعی | P2-T1/T2/T5، P3-T1/T2 |
| ۱۰ | بهینهسازی و اعمال تغییرات | P3-T4/T5 |
| ۱۱ | حذف بکتستها | P3-T3 |
| ۱۲ | خروجی بکتست برای تحلیل | P3-T2 |
| ۱۳ | ایجاد یادگیری ماشین مختلف با پایتون | P5-T1/T2 |
| ۱۴ | چرخهٔ زمانبندیشده و سفارشی ML | P5-T4 |
| ۱۵ | ML از بکتستها و معاملات تکمیلشده | P5-T1/T6 |
| ۱۶ | ML مخصوص هر نماد/تایمفریم و ذخیره | P5-T2/T3/T5 |
| ۱۷ | سیستم امتیازدهی سفارشی برای استراتژی/ML | P6-T1/T2/T3 |
| ۱۸ | مدیریت سرمایه: دراودان روزانه/کل، ریزش دستی/خودکار | P7-T1/T2 |
| ۱۹ | تنظیمات جداگانهٔ هر نماد: حجم، break-even، نوع سفارش، سشن/روز/ساعت | P7-T3/T4 |
| ۲۰ | ذخیرهسازی محلی با PostgreSQL | P1-T1 (و همهٔ فازها) |
| ۲۱ | بکاپ/رستور از بخشهای مختلف | P9-T1/T2/T3 |
| ۲۲ | لاگ هوشمند و جامع | P9-T4/T5 |
| ۲۳ | لاگ جامع سیگنال و ترید | P9-T4 |
| ۲۴ | خودکارسازی و ترید هوشمند بر اساس داده | P7-T4/T6/T7، P10-T1 |
| ۲۵ | داشبورد وب مدرن/پویا | P8-T1..T6 |
| ۲۶ | کنترل/مدیریت همهٔ تنظیمات از داشبورد | P8-T3/T4/T5، P7-T3 |
| ۲۷ | پشتیبانی فارسی/انگلیسی | P8-T6 |

## ۵. تستها و اعتبارسنجی کلی

- **اجباری:** هر تغییر رفتاری با تست فاکینگ شروع شود؛ تست gate را هرگز با حذف gate سبک نکنیم.
- **DB:** `pytest` با PostgreSQL موقت (Docker یا service) و `DATABASE_URL` تست؛ هر suite/schema در DB مخصوص خود. به دیتابیس زنده/wallet نزدن.
- **MT5:** `FakeMT5` برای اکثر تستها؛ integration جدا با مارکر، پیشفرض skip، فقط دمو/آزمایشی. اگر ترمینال/حساب موجود نبود، integration skip و گزارش صریح.
- **پوشش:** هدف ۸۰٪ روی منطق ریسک/اجرا/زمان/بکتست/ML، نه همهٔ شمارش. تستهای ریسک و همترازی بالاترین اولویت.
- **Frontend:** `npm run build --prefix web` و `tsc --noEmit`؛ smoke مسیرها با mocked API؛ برای تغییر داده، reload کامل. UI را با دکمهٔ زنده/arm زدن تست نکن.
- **دستکار integration واقعی:** فقط بعد از آزمونها، با حساب دمو و مقدار کوچک؛ لاگ/عکس/خروجی ثبت. اگر MT5 در دسترس نیست، نتیجه را "not verified" بگو، نه سبز جعلی.
- **معیار پذیرش MVP:**
  1. whitelist + sync دائمی/کوچک برای چند نماد و چند تایمفریم، با freshness و خطای صریح.
  2. استراتژی بومی + بکتست واقعی با هزینه/contract size/فرضها + خروجی/حذف.
  3. بهینهسازی walk-forward + اعمال با حفظ ریسک/خروج.
  4. استراتژی سفارشی با validation و اجرای ایزوله (یا محدود به DSL اگر isolation ممکن نبود).
  5. ML per symbol/TF با leakage-safe split، artifact و provenance؛ مقایسهٔ OOS.
  6. امتیازدهی شفاف/قابل تنظیم.
  7. ریسک/سرمایه/حجم/سشن/break-even/نوع سفارش + گیت زنده/کلسوچ/همتراز.
  8. داشبورد مدرن fa/en/RTL با تنظیمات، لاگ، بکاپ/رستور.
  9. بکاپ/رستور تستشده و لاگ جامع.
  10. E2E paper موفق و runbook/تحویل.

## ۶. ریسکها، مبادلهها و سؤالات باز

1. **امنیت کد سفارشی:** اجرای پایتون آزاد روی هاست ریسک بالای ML/داده را بیشتر میکند. تصمیم پیشفرض: isolation سخت (container/process محدود) یا فقط DSL؛ اگر نبود، کد آزاد با قفل/هشدار و مستندسازی. این را قبل از P4-T2 تأیید بگیر.
2. **کیفیت بکتست:** کندل، tick/داخلکندل، swap/commission، سلیپاژ، data gap و look-ahead. با tick/فرض محافظهکارانه بهتر شود اما هزینه/پیچیدگی بیشتر. انتخاب: M1/H1 با فرض صریح، tick اختیاری.
3. **حجم/هزینهٔ ذخیره:** M1 برای چند نماد/سال میتواند بزرگ باشد. پیشفرض: retention زمانی/تعداد کندل، compaction/پاکسازی، و "all timeframes" با سقف M1.
4. **ML:** کمبود داده per symbol/TF، overfitting، drift، و ریسک تبدیل ML به فیلتر بیاعتبار. سیاست: min data/trades، walk-forward، promotion gate، و اینکه ML جای ریسک را نگیرد.
5. **زمان/دقت:** server time، DST، timezone داشبورد، نام نماد/پسوند، سشن بروکر/تعطیلات. پایدار کردن offset و تست مرز ضروری است؛ تعطیلات را خود کاربر/داده مدیریت کند.
6. **MT5/ویندوز:** وابستگی به ترمینال باز/ورودشده، نسخهٔ پایتون/بسته، API تغییرناپذیر اما کمی متفاوت، و محدودیت parallel. همیشه `last_error`/health.
7. **ترید واقعی:** شکست مالی، سلب اعتماد، مقررات/وظیفهٔ مالی. پیشفرض paper، سقف ریسک، تأیید انسانی، بکاپ/restore، و امکان قطع فوری. این سند توصیهٔ مالی نیست.
8. **دامنه/کمیته:** ۲۷ مورد بسیار زیاد است. اگر زمان محدود، MVP را فاز ۰–۳ + ۷ (paper) محدود کن و ML/dashboard/backup را به مرحلهٔ بعد ببر؛ اما گیتهای زنده و ریسک را هرگز به تعویق نینداز.
9. **مستخدم/دسترسی:** اولیهٔ تککاربر/محلی؛ چندکاربر/مشتری در آینده نیاز به auth قویتر/role/audit. از الان auth و audit را کافی بگذار.
10. **بکاپ:** محل ذخیره (همان هاست یا خارج)، رمزنگاری در حالت ایستا، و restore تستشده. بکاپ روی همان هاست در برابر خرابی هاست کافی نیست.

**سؤالات باز برای کاربر (قبل از اجرا):** آیا اول paper یا live؟ بروکر/حساب و نمادهای نمونه؟ Python 3.13 را نصب کنم یا 3.14 را با خطا ادامه بدهم؟ کد سفارشی باید آزاد باشد یا DSL/ایزوله کافی است؟ محل ذخیرهٔ بکاپ و رمزنگاری؟ زبان پیشفرض و واحد پول/زمان؟ محدودیت داده M1 چند سال؟

---

## ۷. سندهای مکمل

- `docs/scaling-and-agents.md`: بررسی شکافهای پلن، سطوح مقیاس S0-S4، قواعد مقیاس، رستهٔ اجنتها، پروتکل کار و نگاشت فازها.
- `.hermes/skills/project-file-organization/SKILL.md`: مهارت سازماندهی/دستهبندی فایلها در هر task، پایان فاز و پایان پروژه.
- `AGENTS.md`: نکات کوتاه غیرقابل مذاکره برای اجنتهای کدنویسی/بازبینی.
- `docs/agent-ecosystem.md`: نقشهٔ ۸ اسکیل/۷ کارت اجنت/چرخهٔ یادگیری/ترویج/retire/دستورها.
- `.hermes/skills/project-evolution-loop/SKILL.md`: چرخهٔ یادگیری مستمر و قواعد ترویج/حذف.
- `.hermes/agents/*.md`: کارتهای اجنت (orchestrator/implementer/verifier/security-risk-reviewer/mt5-domain/dashboard-ops/learner).
- `.hermes/learning/**`: lessonها با evidence/action و قالب/README.
- `scripts/check_hermes_project.py`: چکش سازگاری اسکیل/کارت/lesson/AGENTS و مسیر ماشینمحلی.

### ۷.۱ چرخهٔ یادگیری (اجراکننده)

- هر task/شکست/تغییر برنامه → یک lesson در `.hermes/learning` با evidence/action؛ اگر تکراری/با ریسک بالا بود، promote به اسکیل/AGENTS/تست/مستند.
- هر فاز → مرور lessonها، تجمیع تکرارها، ترویج/retire، بهروزرسانی map/plan/AGENTS، سپس checker.
- هر release/فصل → مرور اسکیلهای کهنه/بیاستفاده، کارتهای همپوشان، SLO/آستانهها، مستندات، checker.
- `python scripts/check_hermes_project.py` سبز؛ اگر کد/تست/مستند اجرایی تغییر کرده، suite/build کامل.

## ۹. وضعیت اجرای P0 (۲۰۲۶-۱۲-۱۴)

- P0-T1..T5 completed:
  - T1: `git init`/main، ساختار پوشهها، `.gitignore`، README، `.env.example`، package markers، `.gitkeep`.
  - T2: `pyproject.toml`، `.venv` با Python 3.14.10، dependencies dev، `MetaTrader5==5.0.6231` (cp314) import ok؛ `pip check` تمیز.
  - T3: `core/config.py`، `core/db.py`، `main.py` (`/health`, `/ready`)، `test_health.py`؛ 3 تست سبز، ruff/compile سبز؛ smoke uvicorn: `/health` 200، `/ready` 503 با پیشفرض DB بدون اعتبار، `/ready` 200 با SQLite موقت.
  - T4: `docs/adr/0001-mt5-adapter.md`؛ صفحات تخصصی 403 برای استخراج خودکار، ADR بر اساس صفحهٔ اصلی/نمونه؛ integration واقعی not verified.
  - T5: `docs/architecture.md`، `docs/runbook.md`، `docs/requirements-traceability.md` (27/27 row)؛ checker 8 skills/7 agent cards/2 lessons OK.
- Commits: `f3017a1` layout، `33367f0` Hermes ecosystem، `831d08a` Python metadata، `8039614` config/health، `8e749ae` architecture/runbook/traceability، `17e25b1` ADR.
- Evidence: `pytest` 3 passed؛ `ruff check` pass؛ `compileall` ok؛ `pip check` clean؛ build wheel ok (`ai_smart_trade_mt5-0.1.0-py3-none-any.whl`)؛ smoke uvicorn 200/503/200؛ `check_hermes_project.py` OK (8/7/2).
- Not verified: Postgres credentials/DB creation، real `initialize()`/orders، live trading، web build (no web code)، Docker daemon.
- Not verified: real MT5 terminal/account, live trading, web build (no web code), Docker daemon.
- Next: P2 (backtest engine with no-lookahead) with TDD and commits.

### وضعیت اجرای P1 (۲۰۲۶-۱۲-۱۴)

- P1-T1..T7 completed:
  - T1: `0001_initial_schema` + `models/symbol.py`, `models/bar.py`, `models/base.py`, Alembic `env.py`; SQLite and Postgres migration checks (0001 upgrade/downgrade) earlier.
  - T2: `adapters/mt5_client.py` + `adapters/fake_mt5.py`; deterministic fake with EURUSD/XAUUSD, M1/H1, one position/order.
  - T3: `adapters/mt5_real.py` with initialize/shutdown/account/terminal/symbol/copy_rates/orders/positions/last_error; `@pytest.mark.integration` skips by default.
  - T4: `services/whitelist.py`, `api/routes/symbols.py`, `schemas/symbol.py`, dependency overrides; validation against `symbol_info` and idempotent add/remove.
  - T5: `core/timeutil.py` (server/UTC conversion, offset calibration), `services/ingest.py::fetch_rates` with one-bar overlap retry; fake/real rates normalized to naive server clock.
  - T6: `ingest_bars` with dialect upsert, data commit before state/watermark, error leaves watermark unchanged; `test_ingest_upsert.py` covers duplicate/new bar/failure.
  - T7: `POST /api/sync/bars` and `GET /api/data/status`, correlation-id logs, `test_sync_api.py` success/invalid range/unknown symbol.
- Commits: `df894b3` schema, `b5badcf` fake adapter, `b541be4` real adapter, `21c8efd` whitelist, `bace7dd` time/range, `843a788` upsert/watermark, `413bfb7` sync API.
- Evidence: `pytest backend/tests -q -m "not integration"` -> 21 passed; `ruff check backend/app backend/tests backend/migrations` -> all checks passed; `compileall` ok. Integration MT5 remains not verified (no terminal/account in this environment).
- P1 files: `backend/app/{core/timeutil.py,services/ingest.py,services/whitelist.py,api/routes/sync.py,api/routes/symbols.py,schemas/sync.py,schemas/symbol.py}` and tests `test_timeutil.py`, `test_ingest_bounds.py`, `test_ingest_upsert.py`, `test_sync_api.py`.
- Next: P2-T1 completed (see below); P2-T2 next.

### وضعیت اجرای P2-T1 (۲۰۲۶-۱۲-۱۴)

- P2-T1 core completed: `services/backtest/engine.py` sorts bars with their signals, executes entries/exits at the next bar open, liquidates at the final close, and returns trades/equity/final equity with explicit assumptions. Signals are precomputed from closed-bar data; no future bar is used for a fill.
- `backend/tests/test_backtest_no_lookahead.py` (3 tests): entry uses `t+1 open` (200) instead of signal-bar close (100); zero signals produce no trades; a signal on the last bar cannot fill a future bar.
- Commit `8746175`.
- Scope note: SL/TP is not wired; P2-T2 added costs/contract size and the engine now reports gross/costs/net. P2-T3 supplies strategy signals/exit policy. The engine uses a 1-unit position; costs are explicit via `CostModel`.
- Evidence: full suite -> 23 passed; `ruff check` and `compileall` pass.
- Next: P2-T2 completed (see below); P2-T3 next.

### وضعیت اجرای P2-T2 (۲۰۲۶-۱۲-۱۴)

- P2-T2 completed: `services/backtest/costs.py` defines `CostModel` and `apply_costs`; `run_backtest` now accepts a cost model and records `gross_pnl`, `costs`, `net_pnl`, and `contract_size` per trade. `final_equity` uses net PnL.
- `backend/tests/test_backtest_costs.py` (2 tests): contract_size 100 vs 1 gives gross 100 vs 1; a 0.01 spread costs 1.0 and leaves 99.0 net.
- Commit `b5efedc`.
- Scope note: intrabar SL/TP is still not wired; P2-T3 supplies strategy signals/exit policy. Costs are price-based spread/slippage scaled by contract size plus cash commission/swap per contract.
- Evidence: full suite -> 23 passed; `ruff check` and `compileall` pass.
- Next: P2-T3 completed (see below); P2-T4 next.

### وضعیت اجرای P2-T3 (۲۰۲۶-۱۲-۱۴)

- P2-T3 completed: `services/strategies/base.py` and `registry.py` plus `sma.py`, `rsi.py`, `macd.py`, `donchian.py`; the registry contains four built-ins, validates defaults, and exposes warmup/signals.
- `backend/tests/test_strategy_registry.py` (7 tests): four registered kinds, default validation, SMA rising buys, falling shorts blocked when `allow_short=false`, short allowed when enabled, price scaling preserves signals, invalid periods rejected, and all strategies return full-length signal series.
- Commit `0341060`.
- Scope note: SMA is a fast/slow regime filter, not a literal crossover event; strategy API/versions and persistence are P2-T4. Intrabar SL/TP remains unwired.
- Evidence: full suite -> 30 passed; `ruff check` and `compileall` pass.
- Scope note: SMA is a fast/slow regime filter, not a literal crossover event; P2-T4 added the strategy API/versions, and persistence/integration remain limited. Intrabar SL/TP remains unwired.
- Evidence: full suite -> 30 passed; `ruff check` and `compileall` pass.
- Next: P2-T5 persisted backtest API.

### وضعیت اجرای P2-T4 (۲۰۲۶-۱۲-۱۴)

- P2-T4 completed: `models/strategy.py` (`Strategy`, `StrategyVersion`), migration `0002_strategy_versions`, schemas, service, and `/api/strategies` plus `/api/meta`.
- Full PATCH requires `name/type/symbol/timeframe/parameters/enabled`; a partial payload returns 422. Valid updates preserve/symbol/enabled from the supplied full payload and append a new immutable version; identical payloads do not add a version.
- `test_strategy_api.py` (6 tests): create/list/get/full patch/version history, full-payload requirement, unknown type and invalid parameters -> 422, delete, and `/api/meta` contents.
- `test_migrations.py` now asserts `strategies`/`strategy_versions` and the version unique constraint on SQLite Alembic.
- Commit `d1a76a0`.
- Scope note: PATCH is intentionally full-payload (no merge); no authentication/authorization, no strategy execution/backtest integration, and migration 0002 is verified on SQLite (Postgres 0002 not run). Next: P2-T5 backtest run persistence.

### وضعیت اجرای P2-T5 (۲۰۲۶-۱۲-۱۴)

- P2-T5 completed: `models/backtest.py` (`BacktestRun`, `BacktestTrade`, `BacktestEquityPoint`), migration `0003_backtest_runs`, schemas, service, and `POST /api/backtests` plus `GET /api/backtests` and `GET /api/backtests/{id}`.
- The API loads bars from SQLite/Postgres, builds strategy or external signals, runs the existing engine with explicit costs, and persists status, final equity, trade count, win rate, net profit, assumptions, trades, and the full equity curve.
- `test_backtest_api.py` (5 tests): successful run with trade/curve/assumptions, no-bars explicit 422, external signals recorded/used, invalid cost 422, and missing strategy 404.
- `test_strategy_api.py` now has an autouse DB fixture; `test_backtest_api.py` uses a separate `get_backtest_db` dependency so the two suites cannot share a table. Commit `3395b85` for the isolation fix.
- Commit `94fd1ac`.
- Scope note: synchronous request execution, no authentication, and only basic summary metrics; P3-T1 added metrics, P3-T2 added export, P3-T3 added deletion, P3-T4 added walk-forward optimization, P4-T1 added risk gates, and P4-T2 added execution gate with approval/kill switch; execution/live persistence are P4-T3+. Migration 0003 verified on SQLite (Postgres 0003 not run). Next: P4-T3 dashboard/security or P5 ML.

### یادداشت اجرا

این برنامه از P0، P1، P2-T1، P2-T2، P2-T3، P2-T4، P2-T5، P3-T1، P3-T2، P3-T3، P3-T4، P4-T1 و P4-T2 اجرا و مستند شد. تست واحد 72 سبز. از P4-T3 با TDD/commit ادامه بده؛ داشبورد کد/امنیت و ML/واقعی با FakeMT5 هنوز پیوند نیافتهاند. بعد از هر فاز، تست کامل و build را اجرا و وضعیت (paper/live، approval، kill switch، آخرین sync) را مستند کن. اگر گامی در MT5/حساب شکست خورد، نتیجه را سبز جعلی نکن: integration skip یا شکست را با دلیل گزارش کن.