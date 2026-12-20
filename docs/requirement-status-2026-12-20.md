# گزارش وضعیت ۲۷ نیازمندی — ۲۰۲۶-۱۲-۲۰

- **ریشه:** `D:/Nojom mali/robat metatreder5/AI Smart Tred MT5`
- **HEAD کد:** `3a5b970` (`i18n: fa/en for dashboard pages and components`)
- **commitهای کد این turn:** `2806674` (viewer لاگ decisions/execution)؛ `d3ae13d` (ML چندمدل/آموزش از تریدها، بکاپ آفلاین/رمزگذاری، تست whitelist DELETE) و `78ca297` (حل پدر staging قبل از decrypt، تستهای route offsite)؛ `3a5b970` (i18n صفحات/کامپوننت + smoke انگلیسی).
- **دامنه:** حسابرسی ۲۷ درخواست + تعیین شکافها؛ رفع فقط شکافهای P1/P2 کمریسک با commit محلی. live/دمو و restore production/offsite/encryption فقط با gate انسانی.
- **تصمیمات کاربر:** ۱-c (حسابرسی + رفع همه با gate)، ۲-A (معیار سخت: کد + تست + اجرا/ران)، ۳-b (یک سفارش دمو دستی با tuple/approval جدا)، ۴-c (شامل offsite/encryption در دامنهٔ گزارش/طرح)، ۵-A (اعمال فقط P1/P2 کمریسک و commit محلی).
- **تفسیر:** همهٔ ۲۷ در ledger و backlog؛ اجرای کد فقط برای P1/P2 کمریسک. سفارش دمو بدون tuple/approval اجرا نمیشود؛ restore production/offsite/encryption بدون ابزار/تأیید/backup اجرا نمیشود.

---

## ۱) baseline (command → output، بدون pipe)

| کنترل | دستور | نتیجه |
|---|---|---|
| backend pytest | `.\\.venv\\Scripts\\python.exe -m pytest backend/tests -m "not integration" -p no:warnings` | `339 passed, 1 deselected in 66.06s`، exit 0 |
| ruff | `.\\.venv\\Scripts\\ruff.exe check ml backend/app backend/tests backend/migrations scoring.py scoring_separation.py` | `All checks passed!`، exit 0 |
| compile | `.\\.venv\\Scripts\\python.exe -m compileall -q backend backend/workers` | exit 0، بدون output |
| checker | `.\\.venv\\Scripts\\python.exe scripts/check_hermes_project.py` | `skills: 8`, `agent cards: 7`, `lessons: 68`, `OK: ... consistent.`، exit 0 |
| web test | `npm test --prefix web -- --reporter=dot` | `Test Files 3 passed (3)`, `Tests 22 passed (22)`، exit 0 |
| web build | `npm run build --prefix web` | `tsc --noEmit && vite build` سبز، `index-DUW0qOvy.js 367.61 kB` |
| alembic | `.\\.venv\\Scripts\\python.exe -m alembic -c alembic.ini current` | `0023_risk_account_scope (head)`، exit 0 |

**نکته:** README عدد ۲۱۶/۱۲ و runbook migration 0022 قدیمی است؛ عددهای بالا از command امروز است.

**وضعیت مخزن:** تغییرات pre-existing `backend/app/services/backtest/engine.py`، `service.py`، `backend/workers/live_runtime.py` و `run AI Smart MT5.bat` و `backend/tests/test_backtest_exits.py`/فایلهای `qa_*` هنوز commit نشدهاند؛ فقط commitهای مربوط به این turn بالا commit شدهاند.

**DB (read-only، count-only):** `live_approvals=0`، `live_orders=0`، `live_trades=0`، `paper_orders=3`، `paper_trades=3`، `decisions=3`، `strategy_execution_logs=0`، `ml_models=0`، `ml_training_runs=0`، `score_snapshots=0`، `risk_state=6`، `backtest_runs=27`، `worker_runs=2809`، `bars=124119`، `data_sync_state=18`؛ ۳۵ جدول.

**API:** `/health` 200، `/ready` 200 روی 127.0.0.1:8000.

---

## ۲) کارهای انجامشده در این turn

### `d3ae13d` — ML چندمدل/آموزش از تریدها، بکاپ آفلاین/رمزگذاری، viewer لاگ، تست whitelist
- `backend/app/services/ml/train.py`: `MODEL_TYPES` شامل `logistic_regression/random_forest/gradient_boosting`؛ `_fit_model` با dispatch مدل؛ `build_trade_training_set` از تریدهای بسته با فیچر ورودی و label net PnL؛ `load_bars`/`load_closed_trades`؛ `train_and_persist_from_trades`؛ `_persist_run`؛ `ml/train.py` re-exportها.
- `backend/app/api/routes/ml.py`: endpoint `POST /api/ml/training/runs/from-trades` با `symbol/timeframe/model_type/max_model_bytes`.
- `backend/app/services/ml/scheduler.py`: پاس `model_type` و ذخیره `model_type` در `MlTrainingRun`.
- `web/src/pages/Models.tsx`: کارت «آموزش از تریدهای تکمیلشده» با symbol/timeframe/model_type و submit.
- `backend/tests/test_ml_train.py`: پارامتریک ۳ مدل، رد مدل نامعتبر، تست `from-trades` با دادهٔ paper، تست model type/sample kind.
- `backend/tests/test_ml_scheduler.py`: scheduler مدل `gradient_boosting` و active model type.
- `backend/app/services/backup.py` + `backend/app/api/routes/backup.py`: `BackupManifest.encrypted/offsite/plaintext_sha256`، AES-GCM (`encrypt_bytes/decrypt_bytes/encrypt_file/decrypt_file`)، `create_offsite_backup`، `list_offsite_backups`، `restore_offsite_backup`، routeها `POST /api/backup/offsite`، `GET /api/backups/offsite`، `POST /api/restore/offsite` (staging-only و production 403).
- `backend/app/core/config.py`: `backup_offsite_dir` و `backup_encryption_key_env`.
- `web/src/pages/Backups.tsx`: کارت «بکاپ آفلاین/رمزگذاری» با ساخت/فهرست/بازیابی در staging.
- `web/src/pages/Models.tsx`: کارت آموزش از تریدها.
- `backend/tests/test_backup_offsite.py`: ۵ تست AES-GCM/roundtrip/tamper/offsite restore/production target/checksum/کلید.
- `backend/app/api/routes/logs.py` (commit قبلی `2806674`): read-only `/api/logs/decisions` و `/api/logs/execution`؛ `web/src/pages/Logs.tsx` تبها و ستون `logs.net_profit`؛ `web/src/smoke.test.tsx` mock اینها.
- `web/src/pages/Settings.tsx`: aria-label برای ویرایش/حذف هر نماد؛ `web/src/smoke.test.tsx`: افزودن/حذف ویدشوت با mock و تأیید DELETE.

### `78ca297` — حل باگ offsite restore و تست routeها
- `restore_offsite_backup` قبل از decrypt پدر مقصد را میسازد؛ بدون این، restore به مسیر staging که وجود نداشته بود 500 میداد.
- `backend/tests/test_backup_api.py`: fixture کلید/دایرکتوری offsite؛ تست `create→list→restore staging`، `restore/offsite` در production 403، unknown 404، 401، و تستهای قدیمی. ۱۳ تست backend/archive/route سبز.

**شواهد اجرا:** backend `339 passed, 1 deselected`؛ web `22 passed`؛ build/ruff/compile/checker/alembic 0023 سبز. اینها شمارهٔ تستها را بعد از `d3ae13d` و `78ca297` تکرار کردهاند.

### i18n fa/en — صفحات/کامپوننتها (۲۰۲۶-۱۲-۲۰ ۰۷:۴۵)
- `web/src/i18n.tsx`: provider با `locale`/`dir`، `t` و `tx`؛ `document.documentElement.lang/dir` بر اساس زبان.
- صفحات `Scoring`، `Backups`، `LiveGate`، `LiveDashboard`، `Models`، `Strategies`، `Optimization`، `Risk`، `Placeholder` و کامپوننتهای `ui.tsx`/`Charts.tsx` با `tx`/کلیدهای `t` ترجمه شدهاند؛ `Logs.tsx` از قبل کلیددار بود.
- تستهای جدید `smoke.test.tsx`: تبزیکی به انگلیسی و LTR برای Overview، Models و Strategies؛ RTL/LTR و `lang` بررسی میشود.
- اجرا: `npm test` `22/22` سبز؛ `npm run build` سبز. این پیادهسازی `tx` جفتی است (نه یک کاتالوگ کامل متمرکز)؛ برای P2 میتوان همهٔ جفتها را به catalog متمرکز کرد. هیچ متن فارسی سختکدشدهٔ Visible در این صفحات/کامپوننتها باقی نمانده است.

---

## ۳) ماتریس ۲۷ نیازمندی

وضعیتها: `implemented` = کد+تست+اجرا/ران (یا اجرا غیرقابلتعمیم/غیرمرتبط با شواهد کافی)، `partial` = کد+تست ولی فاصله/اجرا ناقص، `blocked` = وابستگی خارجی/تأیید انسانی، `not_started` = بدون کد/تست معتبر، `unverified` = دسترسی/زمان.

| # | نیازمندی | وضعیت | شواهد (کد/تست/اجرا) | اطمینان | severity/effort | acceptance |
|---|---|---|---|---|---|---|
| ۱ | اتصال MT5 با پایتون + مستندات | partial | `adapters/mt5_{client,real,fake}.py`، ADR 0001؛ `test_mt5_factory.py`/`test_mt5_real.py` سبز؛ integration real با ترمینال/حساب اجرا نشده | متوسط | P2/S | تست + read-only `account_info/terminal_info`/sync واقعی با ترمینال |
| ۲ | لیست whitelist انتخابی کاربر | implemented | `services/whitelist.py`، `routes/symbols.py`، `test_whitelist.py`؛ UI Settings add/remove + aria-label؛ smoke تست POST/DELETE | بالا | P2/S | backend + UI test add/delete + mock (انجامشده) |
| ۳ | دریافت نمادهای whitelist از MT5 | partial | `whitelist.add_symbol` با `symbol_info/select`؛ تست؛ بدون اتصال واقعی ترمینال | متوسط | P2/S | integration read-only با ترمینال/حساب دمو |
| ۴ | تمام دادهٔ تایمفریمها | implemented | `services/ingest.py`، `routes/sync.py`، `test_sync_api/ingest_bounds/sync_window_recovery`؛ DB `bars=124119`، `data_sync_state=18` | بالا | P2/S | تستها + یک sync واقعی/مock کامل؛ رفع data errors جدا |
| ۵ | بهروزرسانی داده در دیتابیس | implemented | `ingest._upsert_batch`/watermark، `test_ingest_upsert`؛ Alembic 0023؛ DB counts | بالا | P2/S | تست upsert/watermark + `alembic current` |
| ۶ | پردازش داده با پایتون | implemented | `ml/features.py`، `ml/label.py`، `services/ml/decision.py`؛ `test_ml_no_leakage` سبز | بالا | P2/S | تست no-leakage + یک run نمونه |
| ۷ | انتخاب/سفارشیسازی استراتژی برای نماد | implemented | `strategies/registry.py`، `service.py`، `symbol_settings.py`؛ `test_strategy_registry/api` + `test_symbol_settings` | بالا | P2/S | تست registry/symbol settings |
| ۸ | create/edit/upload/download/show/execution-check کد | partial | `strategies/code_service.py`، routes، `Strategies.tsx`؛ `test_custom_api/security`؛ کد ذخیره/دانلود/diff/check است، **اجرا کد آزاد/ایزوله نیست** و execution پیشفرض خاموش | متوسط | P1/M | isolated runner + امنیت/الگو/تست اجرا (فقط بعد از تصمیم امنیتی) |
| ۹ | بکتست با دادهٔ واقعی | implemented | `backtest/{engine,service,costs,metrics}`، `test_backtest_*`؛ ۲۷ run؛ ۱۲۴۱۱۹ bar؛ تغییرات exit-policy در working tree commit نشده | متوسط | P1/S | تست + اجرای بکتست با دادهٔ واقعی/هزینه؛ commit تغییرات engine |
| ۱۰ | بهینهسازی و اعمال تغییرات | implemented | `optimizer/run.py`، `routes/optimizer.py`، `Optimization.tsx`؛ `test_optimizer/api` | بالا | P2/S | تست optimize/apply + یک اجرا |
| ۱۱ | حذف بکتستها | implemented | `DELETE /api/backtests/{id}`، `test_backtest_delete` (cascade/404) | بالا | P2/S | تست 204/404/cascade |
| ۱۲ | خروجی بکتست برای تحلیل | implemented | `backtest/export.py`، route، `downloadCsv`؛ `test_backtest_export` (CSV/JSON/R) | بالا | P2/S | تست export + دانلود |
| ۱۳ | ایجاد یادگیری ماشین مختلف | partial | `ml/train.py`/services: ۳ مدل؛ `test_model_variants_train_and_serialize`؛ `test_api_creates_run...`؛ UI Models با OOS/پروونانس؛ ۳ run/model واقعی از ۱۲۹۶ ترید XRPUSD_l/M15 + 1 job M5؛ promotion/active و پوشش بیشتر ناقص | متوسط | P1/M | OOS/leakage/provenance + run واقعی/acceptance (اجرا local انجام شد؛ promotion/active و پوشش کامل باقی) |
| ۱۴ | چرخهٔ زمانبندیشده/سفارشی ML | partial | `ml/scheduler.py`، services، `test_ml_scheduler` (model_type/metadata)؛ یک job واقعی M5 (run 4/model 4) ثبت شد؛ auto-promote/پوشش بیشتر ناقص | متوسط | P1/M | تست scheduler + job واقعی/lock/failure (اجرا local انجام شد؛ promotion/active باقی) |
| ۱۵ | ML از بکتستها/تریدهای تکمیلشده | partial | `build_trade_training_set`/loadها/route/UI؛ `test_api_trains_from_closed_trades` سبز؛ ۱۲۹۶ ترید بستهٔ XRPUSD_l/M15 -> ۳ run/model (gradient/RF/logistic) با OOS/leakage/provenance؛ dataset فقط این کلید + M5 bars | متوسط | P1/L | dataset کامل + label/provenance/OOS + run واقعی (local انجام شد؛ پوشش/acceptance باقی) |
| ۱۶ | ML مخصوص هر نماد/TF و ذخیره | partial | `ml/registry.py`، scheduler `_active_model`؛ `test_ml_model_registry`؛ ۴ candidate (۳ M15 trades + 1 M5 bars) در DB local؛ هیچ مدلی active/promoted نیست؛ پوشش نماد/TF ناقص | متوسط | P1/M | train/promote/active per symbol+TF + تست (endpoint/UI/tests سبز؛ promotion/active و پوشش کامل باقی) |
| ۱۷ | امتیازدهی سفارشی استراتژی/ML | implemented | `services/scoring*.py`، routes، `test_scoring/persistence/separation`؛ `score_snapshots=0` (قابلیت/تست است) | بالا | P2/S | تست scoring + یک snapshot |
| ۱۸ | مدیریت سرمایه/دراودان روزانه/کل/ریزش | implemented | `risk/{engine,reset}.py`، `routes/risk.py`؛ `test_risk_reset/sizing`؛ `risk_state=6`؛ live فقط با gate | بالا | P2/S | تست reset daily/total/manual/auto + live gate |
| ۱۹ | تنظیمات جداگانهٔ هر نماد | implemented | schema `symbol_settings.py` (همهٔ فیلدها) + `Settings.tsx` (full fields/whitelist) + `test_symbol_settings` + UI test save/add/delete | بالا | P2/S | تست schema↔UI + save/delete whitelist (انجامشده) |
| ۲۰ | ذخیرهسازی با PostgreSQL | implemented | migrations 0023، DB ۳۵ جدول، `test_backup_postgres`؛ production backup/restore جدا | بالا | P2/S | Alembic current + backup/restore staging |
| ۲۱ | بکاپ/رستور از بخشهای مختلف | partial | `services/backup.py`، routes (production 403/staging-only)، `test_backup_api/postgres`، `test_backup_offsite`؛ AES-GCM/offsite manifests/routes؛ restore staging سابقه دارد؛ production/offsite/encryption اجرا نشده | متوسط | P0/L (prod/offsite) / P1 (staging) | staging restore validate + production gate با approval/offsite/encryption |
| ۲۲ | لاگ هوشمند/جامع | partial | `core/logging.py` (Rotating)، `services/ops.py`، `routes/ops.py`، `test_logging_json/ops`؛ viewer decision/execution وجود دارد ولی retention/redaction/گسترهٔ کامل لاگ | متوسط | P2/M | retention/redaction + viewer کامل/فیلتر/pagination |
| ۲۳ | لاگ جامع سیگنال/ترید | partial | `models/decision.py`/execution_log.py؛ `/api/logs/decisions`/execution + تبهای Logs + `net_profit`؛ pagination با `X-Total-Count`/offset/limit، فیلتر symbol/timeframe/strategy/ml_evaluated و strategy_id/allowed، retention/redaction meta، redaction متن و تست؛ UI pagination/filters/retention + smoke؛ `decisions=3`، `strategy_execution_logs=0` در DB local؛ enforcement/purge فعال نیست | متوسط | P1/M | API read-only + صفحهٔ Logs با filter/pagination (انجامشده؛ retention/purge enforcement باقی) |
| ۲۴ | خودکارسازی/ترید هوشمند | partial/blocked | `workers/live_runtime.py`، runtime/gates/approvals؛ `test_runtime_live/live_gate/execution_gate`؛ `live_approvals/orders/trades=0`؛ live/auto بدون tuple/approval اجرا نشده | بالا (کد) / P0 (live) | P0/L | gate read-only + shadow/24h + یک سفارش دمو با tuple/approval + acceptance |
| ۲۵ | داشبورد وب مدرن/پویا | implemented | ۱۱ صفحه، charts، `npm test` 22/22؛ build/tsc جدا؛ i18n صفحات/کامپوننت translate شده؛ centralization P2 | بالا | P2/S | build/smoke/هر route |
| ۲۶ | کنترل/مدیریت همهٔ تنظیمات از داشبورد | partial | `Settings.tsx` کامل نماد/whitelist + test add/delete؛ صفحات Optimization/Risk/Scoring/Models/Backups/LiveGate کنترلهای خود را دارند؛ ولی «همهٔ تنظیمات»/ثبت audit ناقص | متوسط | P1/M | inventory کامل settings + UI/API/test هر دسته |
| ۲۷ | پشتیبانی فارسی/انگلیسی | implemented | `i18n.tsx` + provider (`locale`/`dir`/`t`/`tx`)؛ صفحات Scoring/Backups/LiveGate/LiveDashboard/Models/Strategies/Optimization/Risk/Placeholder و کامپوننتهای `ui.tsx`/`Charts.tsx` با `tx`/`t`؛ `Logs.tsx` از قبل کلیددار؛ smoke انگلیسی برای Overview/Models/Strategies؛ build/test سبز | بالا | P2/L | centralization catalog متمرکز + snapshot هر صفحه/کلید (P2) |

> این جدول وضعیت نهایی با شواهد امروز است؛ `partial` یعنی کد/تست هست ولی acceptance کامل/اجرا واقعی باقی است.

---

## ۴) register شکافها (خلاصه)

**P0 / human-gated**
- `۲۴` live/auto: بدون tuple/approval/terminal/owner/limits اجرا نمیشود؛ `live_approvals=0`. نیاز: gate read-only، shadow، یک سفارش دمو با tuple کامل، close/flat/reconcile، acceptance.
- `۲۱` production restore/offsite/encryption: API production restore 403؛ staging-only. نیاز: backup، validate staging، ابزار/تصمیم offsite/encryption، تأیید انسانی.
- `۰۸` اجرای کد آزاد: فعلاً غیرفعال/ایزوله نیست؛ فعالکردن نیازمند runner جدا، limits، approval، checksum، rollback. (gap امنیتی، نه کار روزمره.)

**P1**
- `۱۳/۱۵/۱۶` ML: OOS/leakage/provenance و runهای local واقعی انجام شد (M15 gradient 0.9023/پروونانس pass؛ M5 scheduler candidate 0.5338)؛ باقی: promotion/active با معیار، پوشش بیشتر نماد/TF، و acceptance نسبت به strategy-only؛ `ml_models` حالا ۴ candidate (بدون active) است.
- `۲۳` لاگ سیگنال/ترید: API/UI تبها/ستونها هست؛ pagination/filter/retention/بدون راز کامل است.

**P2**
- `۲۷` i18n: صفحات/کامپوننتها ترجمه و smoke انگلیسی سبز شد؛ باقی P2 centralization کاتالوگ متمرکز و audit کلید/تست هر صفحه.
- `۱/۳/۴/۵/۶/۷/۹/۱۰/۱۱/۱۲/۱۷/۱۸/۲۰/۲۵` قابلیت/تست/داده دارند؛ شکافها mostly docs/ران واقعی/کیفیت داده/ارجاعهای قدیمی.
- اسناد: README ۳۳۹/۲۲ بهروز شد؛ runbook 0022 تاریخچه است؛ traceability «۲۷/۲۷» معنی نگاشت فاز نه وضعیت.
- data sync: `data_sync_state=18` شامل خطاهای داده (coverage/gap)؛ این موضوع داده است، نه شکاف کد.

---

## ۵) ریسکهای باقیمانده

- tree dirty: تغییرات backtest/live/launcher تأییدنشده؛ commit نکن/قاطع نکن؛ کد i18n `3a5b970` commit شده، دوتا commit قبلی هم commit شده.
- live/دمو: دمو ≠ لایو؛ netting/hedging/requote/commission/swap/contract size؛ بدون tuple/approval سفارش نفرست.
- production restore/offsite/encryption: ریسک داده/سرور؛ اول staging/backup/انسان؛ production 403.
- ML: leakage/OOS/حجم نمونه/سازگاری schema؛ بدون acceptance نارسی/حیّت.
- i18n: صفحات/کامپوننت ترجمه و smoke انگلیسی سبز؛ centralization/key audit/complete snapshot P2.
- logs: حجم/retention/بدون راز؛ viewer فقط read-only.
- data sync: خطاهای coverage/gap در `data_sync_state=18`؛ نیاز بررسی داده، نه کد.

---

## ۶) قدمهای بعدی (اولویت)

1. **سفارش دمو با tuple کامل:** از کاربر/ops symbol/side/volume/SL/TP/strategy/magic/request-id + account/server/connection fingerprint + approval. سپس dry-run → send با `--send-one --confirm DEMO-LIVE` → record ticket/deal/position/SL/TP/DB → manual close/flat → verify. بدون tuple/approval هیچ ارسالی.
2. **restore production/offsite/encryption:** gate انسانی + backup/validate staging + ابزار/تصمیم؛ production 403 باقی بماند.
3. **i18n:** صفحات/کامپوننتها ترجمه و smoke انگلیسی شدند؛ P2 centralization کاتالوگ متمرکز و audit کلید/تست هر صفحه.
4. **ML acceptance:** OOS/leakage/provenance، dataset کامل backtest+paper، run واقعی و promotion/active per symbol/TF؛ `ml_models=4` candidate (بدون active) را مستند/پر کن.
5. **لاگ کامل:** pagination/filter/retention/redaction و یک viewer یکپارچه؛ `strategy_execution_logs`/decisions را ردیابی کن.
6. **اسناد/commit:** README/runbook را با 339/22/0023 بهروز کن؛ dirty pre-existing را جدا نگه دار؛ checker/full gate سبز.
7. **حسابرسی نهایی:** اگر tuple/approval داده شد، evidence سفارش/close/flat/revoke/kill را ثبت کن؛ در غیر این صورت `blocked/unverified` باقی است و هیچ ادعای live نباشد.

**بدون tuple/approval/تأیید:** هیچ سفارش live/دمو، restore production/offsite/encryption، commit تغییرات dirty/غيرمرتبط، و هیچ حذف gate/test انجام نمیشود.