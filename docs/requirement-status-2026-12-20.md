# گزارش وضعیت ۲۷ نیازمندی — ۲۰۲۶-۱۲-۲۰

- **ریشه:** `D:/Nojom mali/robat metatreder5/AI Smart Tred MT5`
- **HEAD:** `e454d8a` (`feat(web): add fa/en i18n and complete symbol settings UI`)
- **دامنه:** حسابرسی ۲۷ درخواست + تعیین شکافها؛ رفع فقط شکافهای P1/P2 کمریسک با commit محلی. live/دمو و restore production/offsite/encryption فقط با gate انسانی.
- **تصمیمات کاربر:** ۱-c (حسابرسی + رفع همه با gate)، ۲-A (معیار سخت: کد + تست + اجرا/ران)، ۳-b (یک سفارش دمو دستی با tuple/approval جدا)، ۴-c (شامل offsite/encryption در دامنهٔ گزارش/طرح)، ۵-A (اعمال فقط P1/P2 کمریسک و commit محلی).
- **تفسیر:** همهٔ ۲۷ در ledger و backlog؛ اجرای کد فقط برای P1/P2 کمریسک. سفارش دمو بدون tuple/approval اجرا نمیشود؛ restore production/offsite/encryption بدون ابزار/تأیید/backup اجرا نمیشود.

---

## ۱) baseline (command → output، بدون pipe)

| کنترل | دستور | نتیجه |
|---|---|---|
| backend pytest | `.\.venv\Scripts\python.exe -m pytest backend/tests -m "not integration" -p no:warnings` | `306 passed, 1 deselected in 53.01s`، exit 0 |
| ruff | `.\.venv\Scripts\ruff.exe check ml backend/app backend/tests backend/migrations scoring.py scoring_separation.py` | `All checks passed!`، exit 0 |
| compile | `.\.venv\Scripts\python.exe -m compileall -q backend backend/workers` | exit 0، بدون output |
| checker | `.\.venv\Scripts\python.exe scripts/check_hermes_project.py` | `skills: 8`, `agent cards: 7`, `lessons: 68`, `OK: ... consistent.`، exit 0 |
| web test | `npm test --prefix web -- --reporter=dot` | `Test Files 3 passed (3)`, `Tests 18 passed (18)`، exit 0 |
| alembic | `.\.venv\Scripts\python.exe -m alembic -c alembic.ini current` | `0023_risk_account_scope (head)`، exit 0 |

**نکته:** README عدد ۲۱۶/۱۲ و runbook migration 0022 قدیمی است؛ عددهای بالا از command امروز است.

**وضعیت مخزن:** ۴ فایل modified (backtest engine/service، live_runtime، launcher) و untracked (`test_backtest_exits.py`، plan، qa_choice/qa_launcher/qa_menu). اینها commit نشده و جدا از این گزارشاند.

**DB (read-only، count-only):** `live_approvals=0`، `live_orders=0`، `live_trades=0`، `paper_orders=3`، `paper_trades=3`، `decisions=3`، `strategy_execution_logs=0`، `ml_models=0`، `ml_training_runs=0`، `score_snapshots=0`، `risk_state=6`، `backtest_runs=27`، `worker_runs=2809`، `bars=124119`، `data_sync_state=18`؛ ۳۵ جدول.

**API:** `/health` 200، `/ready` 200 روی 127.0.0.1:8000.

---

## ۲) ماتریس ۲۷ نیازمندی

وضعیتها: `implemented` = کد+تست+اجرا/ران (یا اجرا غیرقابلتعمیم/غیرمرتبط با شواهد کافی)، `partial` = کد+تست ولی فاصله/اجرا ناقص، `blocked` = وابستگی خارجی/تأیید انسانی، `not_started` = بدون کد/تست معتبر، `unverified` = دسترسی/زمان.

| # | نیازمندی | وضعیت | شواهد (کد/تست/اجرا) | اطمینان | severity/effort | acceptance |
|---|---|---|---|---|---|---|
| ۱ | اتصال MT5 با پایتون + مستندات | partial | `adapters/mt5_{client,real,fake}.py`، `docs/adr/0001-mt5-adapter.md`؛ `pytest test_mt5_factory.py test_mt5_real.py` سبز؛ integration real با ترمینال/حساب اجرا نشده | متوسط | P2/S | تست + read-only `account_info/terminal_info`/sync واقعی با ترمینال |
| ۲ | لیست whitelist انتخابی کاربر | partial | `services/whitelist.py`، `routes/symbols.py`، `test_whitelist.py`؛ UI Settings add/remove وجود دارد ولی تست UI برای DELETE نیست | متوسط | P1/S | backend test + UI test add/delete + یک نسخهٔ واقعی/مock |
| ۳ | دریافت نمادهای whitelist از MT5 | partial | `whitelist.add_symbol` با `symbol_info/select`؛ تست؛ بدون اتصال واقعی ترمینال در این audit | متوسط | P2/S | integration read-only با ترمینال/حساب دمو |
| ۴ | تمام دادهٔ تایمفریمها | implemented | `services/ingest.py`، `routes/sync.py`، `test_sync_api/ingest_bounds/sync_window_recovery`؛ DB `bars=124119`، `data_sync_state=18` | بالا | P2/S | تستها + یک sync واقعی/مock کامل؛ رفع data errors جدا |
| ۵ | بهروزرسانی داده در دیتابیس | implemented | `ingest._upsert_batch`/watermark، `test_ingest_upsert`؛ Alembic 0023؛ DB counts | بالا | P2/S | تست upsert/watermark + `alembic current` |
| ۶ | پردازش داده با پایتون | implemented | `ml/features.py`، `ml/label.py`، `services/ml/decision.py`؛ `test_ml_no_leakage` سبز | بالا | P2/S | تست no-leakage + یک run نمونه |
| ۷ | انتخاب/سفارشیسازی استراتژی برای نماد | implemented | `strategies/registry.py`، `service.py`، `symbol_settings.py`؛ `test_strategy_registry/api` + `test_symbol_settings` | بالا | P2/S | تست registry/symbol settings |
| ۸ | create/edit/upload/download/show/execution-check کد | partial | `strategies/code_service.py`، routes، `Strategies.tsx`؛ `test_custom_api/security`؛ کد ذخیره/دانلود/diff/check است، **اجرا کد آزاد/ایزوله نیست** و execution پیشفرض خاموش است | متوسط | P1/M | isolated runner + امنیت/الگو/تست اجرا (فقط بعد از تصمیم امنیتی) |
| ۹ | بکتست با دادهٔ واقعی | implemented | `backtest/{engine,service,costs,metrics}`، `test_backtest_*`؛ ۲۷ run؛ ۱۲۴۱۱۹ bar؛ تغییرات exit-policy در working tree commit نشده | متوسط | P1/S | تست + اجرای بکتست با دادهٔ واقعی/هزینه؛ commit تغییرات engine |
| ۱۰ | بهینهسازی و اعمال تغییرات | implemented | `optimizer/run.py`، `routes/optimizer.py`، `Optimization.tsx`؛ `test_optimizer/api` | بالا | P2/S | تست optimize/apply + یک اجرا |
| ۱۱ | حذف بکتستها | implemented | `DELETE /api/backtests/{id}`، `test_backtest_delete` (cascade/404) | بالا | P2/S | تست 204/404/cascade |
| ۱۲ | خروجی بکتست برای تحلیل | implemented | `backtest/export.py`، route، `downloadCsv`؛ `test_backtest_export` (CSV/JSON/R) | بالا | P2/S | تست export + دانلود |
| ۱۳ | ایجاد یادگیری ماشین مختلف | partial | `ml/train.py` و `services/ml/train.py` فقط `LogisticRegression`؛ `model_type` غیرپشتیبانی رد میشود؛ `test_ml_train` سبز | متوسط | P1/M | registry مدل + تست مدل دوم/دیتاست/ضد leakage |
| ۱۴ | چرخهٔ زمانبندیشده/سفارشی ML | partial | `ml/scheduler.py`، `services/ml/scheduler.py`، `test_ml_scheduler`؛ `ml_training_runs=0` (اجرا واقعی در این audit ثبت نشده) | متوسط | P1/M | تست scheduler + یک job واقعی/lock/failure |
| ۱۵ | ML از بکتستها/تریدهای تکمیلشده | not_started | `build_training_set` فقط bars است؛ مسیر trades/backtests نیست | بالا | P1/L | dataset از closed trades/backtests + label/provenance/OOS |
| ۱۶ | ML مخصوص هر نماد/TF و ذخیره | partial | `ml/registry.py`، scheduler `_active_model`؛ `test_ml_model_registry`؛ `ml_models=0` (مدل آموزشدیده در DB نیست) | متوسط | P1/M | train/promote/active per symbol+TF + تست |
| ۱۷ | امتیازدهی سفارشی استراتژی/ML | implemented | `services/scoring*.py`، routes، `test_scoring/persistence/separation`؛ `score_snapshots=0` (قابلیت/تست است، snapshot ثبتنشده) | بالا | P2/S | تست scoring + یک snapshot |
| ۱۸ | مدیریت سرمایه/دراودان روزانه/کل/ریزش | implemented | `risk/{engine,reset}.py`، `routes/risk.py`؛ `test_risk_reset/sizing`؛ `risk_state=6`؛ live فقط با gate | بالا | P2/S | تست reset daily/total/manual/auto + live gate |
| ۱۹ | تنظیمات جداگانهٔ هر نماد | implemented | schema `symbol_settings.py` (همهٔ فیلدها) + `Settings.tsx` (full fields/whitelist) + `test_symbol_settings` + UI test save/add | بالا | P2/S | تست schema↔UI + save/delete whitelist |
| ۲۰ | ذخیرهسازی با PostgreSQL | implemented | migrations 0023، DB ۳۵ جدول، `test_backup_postgres`؛ production backup/restore جدا | بالا | P2/S | Alembic current + backup/restore staging |
| ۲۱ | بکاپ/رستور از بخشهای مختلف | partial | `services/backup.py`، routes (production 403/staging-only)، `test_backup_api/postgres`؛ restore staging سابقه دارد؛ production/offsite/encryption انجام نشده | متوسط | P0/L (prod/offsite) / P1 (staging) | staging restore validate + production gate با approval/offsite/encryption |
| ۲۲ | لاگ هوشمند/جامع | partial | `core/logging.py` (Rotating)، `services/ops.py`، `routes/ops.py`، `test_logging_json/ops`؛ viewer decision/execution نیست | متوسط | P2/M | retention/redaction + viewer/API |
| ۲۳ | لاگ جامع سیگنال/ترید | partial | `models/decision.py`/execution_log.py؛ `decisions=3`، `strategy_execution_logs=0`؛ بدون route/viewer؛ `Logs.tsx` فقط backtests/orders | متوسط | P1/M | API read-only + صفحهٔ Logs با filter/pagination |
| ۲۴ | خودکارسازی/ترید هوشمند | partial/blocked | `workers/live_runtime.py`، runtime/gates/approvals؛ `test_runtime_live/live_gate/execution_gate`؛ `live_approvals/orders/trades=0`؛ live/auto بدون tuple/approval اجرا نشده | بالا (کد) / P0 (live) | P0/L | gate read-only + shadow/24h + یک سفارش دمو با tuple/approval + acceptance |
| ۲۵ | داشبورد وب مدرن/پویا | implemented | ۱۱ صفحه، charts، `npm test` 18/18؛ build/tsc جدا؛ i18n ناقص | بالا | P2/S | build/smoke/هر route |
| ۲۶ | کنترل/مدیریت همهٔ تنظیمات از داشبورد | partial | `Settings.tsx` کامل نماد/zبان؛ صفحات Optimization/Risk/Scoring/Models/Backups/LiveGate کنترلهای خود را دارند؛ ولی «همهٔ تنظیمات» و i18n/ثبت audit ناقص | متوسط | P1/M | inventory کامل settings + UI/API/test هر دسته |
| ۲۷ | پشتیبانی فارسی/انگلیسی | partial | `i18n.tsx` + provider؛ فقط Layout/Login/Overview/Settings با `useI18n`؛ ۹ صفحه با متن فارسی سختکدشده؛ `index.html` fa/rtl ثابت | متوسط | P1/L | catalog کامل + toggle هر دو زبان/RTL در همهٔ صفحات + تست |

---

## ۳) register شکافها (خلاصه)

**P0 / human-gated**
- `۲۴` live/auto: بدون tuple/approval/terminal/owner/limits اجرا نمیشود؛ `live_approvals=0`. نیاز: gate read-only، shadow، یک سفارش دمو با tuple کامل، close/flat/reconcile، acceptance.
- `۲۱` production restore/offsite/encryption: API production restore 403؛ staging-only. نیاز: backup، validate staging، ابزار/تصمیم offsite/encryption، تأیید انسانی.
- `۰۸` اجرای کد آزاد: فعلاً غیرفعال/ایزوله نیست؛ فعالکردن نیازمند runner جدا، limits، approval، checksum، rollback. (فعلاً gap امنیتی، نه کار روزمره.)

**P1**
- `۱۳/۱۵/۱۶` ML: فقط LogisticRegression؛ آموزش از bars؛ `ml_models=0`/training runs 0. نیاز: مدلهای دیگر، dataset closed trades/backtests، registry/provenance/OOS.
- `۲۳` لاگ سیگنال/ترید: بدون API/viewer؛ `strategy_execution_logs=0`. نیاز: read-only API + صفحهٔ Logs.
- `۲۷` i18n: فقط ۴ صفحه؛ ۹ صفحه فارسی سختکدشده؛ نیاز: catalog + provider در همه + RTL/تست.
- `۲۶` همهٔ تنظیمات: inventory کامل + audit/ثبت تغییرات.
- `۲` whitelist UI: افزودن/حذف کد دارد ولی تست DELETE/مجوز/خطا کامل نیست.

**P2**
- `۱/۳/۴/۵/۶/۷/۹/۱۰/۱۱/۱۲/۱۷/۱۸/۲۰/۲۵` قابلیت/تست/داده دارند؛ شکافها mostly docs/ران واقعی/کیفیت داده/ارجاعهای قدیمی.
- اسناد قدیمی: README ۲۱۶/۱۲، runbook 0022، traceability «۲۷/۲۷» به معنی نگاشت فاز نه وضعیت.
- data sync: `data_sync_state=18` شامل خطاهای داده (coverage/gap)؛ این موضوع داده است، نه شکاف کد.

---

## ۴) ریسکهای باقیمانده

- tree dirty: تغییرات backtest/live/launcher تأییدنشده؛ commit نکن/قاطع نکن.
- live/دمو: دمو ≠ لایو؛ netting/hedging/requote/commission/swap/contract size؛ بدون tuple/approval سفارش نفرست.
- production restore/offsite/encryption: ریسک داده/سرور؛ اول staging/backup/انسان.
- ML: leakage/OOS/حجم نمونه/سازگاری schema؛ بدون acceptance نارسی/حیّت.
- i18n: متن کل اپ؛ کلید ناقص نباید متن انگلیسی خالی/غلط بدهد.
- logs: حجم/retention/بدون راز؛ viewer فقط read-only.

---

## ۵) قدمهای بعدی (این پلان)

1. **همین حال (P1/P2 کمریسک):** تست DELETE whitelist، viewer/API read-only لاگ decision/execution، i18n باقی صفحات؛ TDD per task؛ commit محلی.
2. **بعد از تأیید/ابزار:** ML (P1) با dataset/acceptance؛ backup production/offsite/encryption با gate؛ live demo با tuple/approval.
3. **سپس:** final gate (pytest/ruff/compile/checker/web build/test/alembic) + گزارش/اسناد/commit.

**بدون این پاسخ/تأیید:** هیچ سفارش live/دمو، restore production/offsite/encryption، commit تغییرات dirty/غيرمرتبط، و هیچ حذف gate/test.
