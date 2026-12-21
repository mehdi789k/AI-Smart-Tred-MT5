# گزارش وضعیت ۲۷ نیازمندی — ۲۰۲۶-۱۲-۲۰

## بهروزرسانی ۲۰۲۶-۱۲-۲۲ (docs/commit/verify و گیتهای باقیمانده)

- baseline امروز: backend `360 passed, 1 deselected in 74.08s` (exit 0)؛ web `27 passed` (۵ فایل)؛ build/ruff/compile/checker سبز؛ Alembic `0025_settings_audit (head)`؛ commit code/tests `0388802` (inventory/audit APIs/UI) و docs/plan `f28adb4` (baseline/verify).
- **۴.۱/۲۲/۲۶:** i18n key parity و صفحات/کامپوننتها ترجمه شده؛ Logs viewer decisions/execution/orders با filter/pagination/read-only و retention/purge/redaction؛ Settings inventory/audit API/UI/test. `backend/tests/test_orders_pagination.py` (۳ تست pagination/filter/auth) سبز است. هیچ purge زنده/حذف خودکار در حالت `manual` اجرا نشد.
- **۲۱:** staging restore/validate `20261221T154230Z-bea17b93`/sha `b9e49d3b...`/۴.۰۵ MB/۳۵/۳۵ tables/کلیدها سبز و staging drop شد؛ production/offsite/encryption اجرا نشده (production restore 403، offsite/encryption فقط گزارش/طرح).
- **۲۴:** `live_approvals=1` (id1 active)، `live_orders=2` هر دو `rejected` با `script error before send` (بدون ticket/deal)، `live_trades=0`؛ paper 3/3؛ shadow loop `shadow-24h-20261221b` در حال اجراست (cycle 3234 shadow/0 signal، 1440 cycle/60s، 0 fill/order). سفارش دمو با tuple/approval منتظر است؛ بدون tuple/approval `no_active_approval`/written=false/exit 2.
- **DB امروز (read-only، count-only):** `live_approvals=1`، `live_orders=2`، `live_trades=0`، `paper_orders=3`، `paper_trades=3`، `decisions=3`، `strategy_execution_logs=0`، `ml_models=11`، `ml_training_runs=11`، `score_snapshots=0`، `risk_state=9`، `backtest_runs=28` (run28 XAUUSD_l/H1: ۱ ترید، net -756.88)، `worker_runs=3284`، `bars=99553`، `data_sync_state=14`؛ ۳۵ جدول.
- **باقی/گیت:** 4.6 production/offsite/encryption با gate انسانی/ابزار/backup؛ 4.7 سفارش دمو با tuple/approval، acceptance/auto؛ 27 centralization کاتالوگ متمرکز (P2)؛ audit فعلاً settings است و صفحات دیگر کنترل خودشان دارند. هیچ live order/restore production/offsite/encryption تولیدی اجرا نشد. docs/plan/lesson/commit امروز با این تغییرات؛ dirty pre-existing جدا مانده است.

## بهروزرسانی ۲۰۲۶-۱۲-۲۱ (۴.۱ / ۲۲ / ۲۶)

- baseline امروز: backend `360 passed, 1 deselected in 74.08s` (exit 0)؛ web `27 passed` (۵ فایل)؛ build/ruff/compile/checker سبز؛ Alembic `0025_settings_audit (head)`؛ commit code/tests بهروز جدا از dirty pre-existing.
- **۴.1 i18n:** `web/src/i18n.test.ts` حالا کلیدهای fa/en را برابر میسازد و همهٔ `t("...")` را در هر دو catalog چک میکند؛ smoke/build سبز. centralization کامل کاتالوگ متمرکز باقی P2 است (دیکشنری مرکزی + تست key parity).
- **۲۲ لاگ هوشمند/جامع:** viewer decisions/execution/orders با filter/pagination/read-only، retention/purge (dry-run/commit/state/manual-auto) و redaction توکن/رمز؛ `test_logs_api.py` پوشش میدهد؛ لاگ Orders هم در UI/API/viewer دیده میشود. هیچ purge زنده/حذف خودکار در حالت پیشفرض `manual` اجرا نشد.
- **۲۶ تنظیمات از داشبورد:** `/api/settings/inventory` (مجموعه/مسیر/قابل ویرایش/حسابرسی) و `/api/settings/audit` (filter/pagination/actor/changes) اضافه شد؛ UI Settings هم inventory و آخرین حسابرسی را نشان میدهد؛ `test_settings_audit.py` اضافه شد. Settings نماد/whitelist/همهٔ فیلدها و add/remove با aria-label تست/تست UI دارند.
- **تست داده:** `test_data_repair.py::_naive` برای datetimes naive UTC اصلاح شد تا در TZ محلی شکست نگیرد؛ full suite 360 سبز شد.
- **commit:** کد/تست و اسناد بهروز بهصورت جدا commit میشود؛ dirty pre-existing (`backtest/engine.py`, `backtest/service.py`, `live_runtime.py`, `pyproject.toml`, launcher, `test_backtest_exits.py`, `qa_*`) دستنخورده میماند.

- **ریشه:** `D:/Nojom mali/robat metatreder5/AI Smart Tred MT5`
- **HEAD کد:** `89b8e9e` (`fix(live): select MT5 symbol before order check`)
- **commitهای کد این turn/قبل:** `89b8e9e` (انتخاب نماد MT5 پیش از order_check)؛ `b820c46` (ویژگیهای causal و promotion model 11)؛ `768cd07` (مدل 10/9)؛ `d01c173` (مدل 7/8)؛ `a75bdac` (گیت نهایی/رد 6/دامنهٔ 4-c)؛ `f6a6a25` (splitهای زمانی/ویژگی سیگنال-بار/فیلتر امن exit/model_id)؛ `a7eca6b` (گزارش/README/runbook/پلن با 340/22/0023)؛ `81f9e97` (retention لاگ/CLI/مترادف Logs)؛ `3a5b970` (i18n صفحات/کامپوننت + smoke انگلیسی)؛ `78ca297` (پدر staging قبل از decrypt/route offsite)؛ `d3ae13d` (ML چندمدل/از تریدها/بکاپ آفلاین/رمزگذاری/tests whitelist DELETE)؛ `2806674` (viewer لاگ decisions/execution).
- **دامنه:** حسابرسی ۲۷ درخواست + تعیین شکافها؛ رفع فقط شکافهای P1/P2 کمریسک با commit محلی. live/دمو و restore production/offsite/encryption فقط با gate انسانی.
- **تصمیمهای نهایی:** ۱-A (acceptance کامل + promotion مشروط)، ۳-b (یک سفارش دمو دستی با tuple/approval)، ۴-c (offsite/encryption در دامنهٔ گزارش/طرح)؛ ۲-A/۵-A طبق انتخاب اولیه.
- **تفسیر:** همهٔ ۲۷ در ledger و backlog؛ اجرای کد فقط برای P1/P2 کمریسک. سفارش دمو بدون tuple/approval اجرا نمیشود؛ restore production/offsite/encryption بدون ابزار/تأیید/backup اجرا نمیشود. Acceptance model 11 رد نشد/accepted شد (0.57528958/259، 128 kept، delta +8450.993/+30.431؛ 18 feature؛ 324 unique non-run15)؛ model 11 فعال و model 2 archived؛ model 6/7/8/10 candidates؛ model 9 cleaned؛ سفارش دمو با tuple/approval منتظر؛ 4-c scope offsite/encryption در گزارش/طرح، بدون اجرا.

---

## ۱) baseline (command → output، بدون pipe)

| کنترل | دستور | نتیجه |
|---|---|---|
| backend pytest | `.\\.venv\\Scripts\\python.exe -m pytest backend/tests -m "not integration" -p no:warnings` | `360 passed, 1 deselected in 74.08s`، exit 0 |
| ruff | `.\\.venv\\Scripts\\ruff.exe check ml backend/app backend/tests backend/migrations scoring.py scoring_separation.py` | `All checks passed!`، exit 0 |
| compile | `.\\.venv\\Scripts\\python.exe -m compileall -q backend backend/workers` | exit 0، بدون output |
| checker | `.\\.venv\\Scripts\\python.exe scripts/check_hermes_project.py` | `skills: 8`, `agent cards: 7`, `lessons: 71`, `OK: ... consistent.`، exit 0 |
| web test | `npm test --prefix web -- --reporter=dot` | `Test Files 5 passed (5)`, `Tests 27 passed (27)`، exit 0 |
| web build | `npm run build --prefix web` | `tsc --noEmit && vite build` سبز، `index-CG5k3feu.js 368.39 kB` |
| alembic | `.\\.venv\\Scripts\\python.exe -m alembic -c alembic.ini current` | `0025_settings_audit (head)`، exit 0 |

**نکته:** README/runbook با 360/27/0025 بهروز شد؛ 216/12 و migration 0022 تاریخچه/اسناد قدیمی است. اعداد بالا از command امروز.

**وضعیت مخزن:** تغییرات pre-existing `backend/app/services/backtest/engine.py`، `service.py`، `backend/workers/live_runtime.py`، `pyproject.toml` و `run AI Smart MT5.bat` و `backend/tests/test_backtest_exits.py`/فایلهای `qa_*` هنوز commit نشدهاند؛ commitهای این turn: `89b8e9e` (انتخاب نماد پیش از order_check)، `b820c46` (causal/feature و promotion model 11)، `768cd07` (مدل 10/9)، `d01c173` (مدل 7/8)، `a75bdac` (گیت/رد 6/4-c)، `f6a6a25` (split/features/exit/model_id)؛ `a7eca6b` (گزارش/README/runbook/پلن با 340/22/0023) و `3a5b970` (i18n) و `81f9e97` (logs retention) و `48194e2` (logs scheduler/state) commit شدهاند.

**DB (read-only، count-only):** `live_approvals=1`، `live_orders=2` (هر دو `rejected` با `script error before send`، بدون ticket/deal)، `live_trades=0`، `paper_orders=3`، `paper_trades=3`، `decisions=3`، `strategy_execution_logs=0`، `ml_models=11` (۱ active: model 11 gradient/run12/version 10؛ model 2 archived؛ model 12 XRPUSD_l/H1 candidate/run13؛ ۸ candidate/cleaned)، `ml_training_runs=11`، `score_snapshots=0`، `risk_state=9`، `backtest_runs=28` (run28 XAUUSD_l/H1: ۱ ترید، net -756.88)، `worker_runs=3284`، `bars=99553`، `data_sync_state=14`؛ ۳۵ جدول.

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

**شواهد اجرا:** backend `360 passed, 1 deselected`؛ web `27 passed`؛ build/ruff/compile/checker/alembic 0025_settings_audit سبز. اینها شمارهٔ تستها را بعد از `d3ae13d` و `78ca297` و تغییرات i18n/logs تکرار کردهاند.

### i18n fa/en — صفحات/کامپوننتها (۲۰۲۶-۱۲-۲۰ ۰۷:۴۵)
- `web/src/i18n.tsx`: provider با `locale`/`dir`، `t` و `tx`؛ `document.documentElement.lang/dir` بر اساس زبان.
- صفحات `Scoring`، `Backups`، `LiveGate`، `LiveDashboard`، `Models`، `Strategies`، `Optimization`، `Risk`، `Placeholder` و کامپوننتهای `ui.tsx`/`Charts.tsx` با `tx`/کلیدهای `t` ترجمه شدهاند؛ `Logs.tsx` از قبل کلیددار بود.
- تستهای جدید `smoke.test.tsx`: تبزیکی به انگلیسی و LTR برای Overview، Models و Strategies؛ RTL/LTR و `lang` بررسی میشود.
- اجرا: `npm test` `22/22` سبز؛ `npm run build` سبز. این پیادهسازی `tx` جفتی است (نه یک کاتالوگ کامل متمرکز)؛ برای P2 میتوان همهٔ جفتها را به catalog متمرکز کرد. هیچ متن فارسی سختکدشدهٔ Visible در این صفحات/کامپوننتها باقی نمانده است.

### ML promotion + logs retention + backup staging + demo preflight (۲۰۲۶-۱۲-۲۰ ۰۷:۵x–۰۸:۰x)
- **ML:** model 2 `XRPUSD_l/M15` v2 `gradient_boosting` فعال شد (test accuracy `0.90234375` در برابر baseline `0.69140625`، `n_test=256`، `leakage.pass=true`، split `train/val/test` با purge/embargo). Model 1/3/4 candidate باقی است؛ `ml_models=4` با ۱ active. Acceptance نسبت به strategy-only و پوشش کامل نماد/TF باقی است.
- **Logs:** `Settings` مقدارهای `log_retention_days=30`، `log_max_rows=200000`، `log_purge_enabled=true`، `log_purge_mode=manual` را دارد؛ `backend/app/services/logs_retention.py` age + per-table cap را برای `decisions`/`strategy_execution_logs` با dry-run rollback و commit اختیاری انجام میدهد؛ `scripts/prune_logs.py` dry-run پیشفرض و `--yes` برای commit. تست `test_logs_api.py` dry-run/commit/update state و meta را پوشش میدهد؛ `346 passed`. اجرای واقعی dry-run `0/0` حذف و `decisions=3`/execution=0 را نشان داد؛ هیچ purge زنده بهصورت خودکار اجرا نشد؛ `last_purged_at` با prune/auto ست میشود (پیشفرض null تا اولین prune)؛ UI Logs همان سیاست/حالت/manual/آخرین پاکسازی را نشان میدهد.
- **Backup staging:** `scripts/manual_backup_restore_check.py` با `--staging-db ai_smart_trading_restore_20261220` سبز شد: backup id `20261220T042806Z-83f20ad6`، sha256 `cdc7ba20...af8655b`، ۳.۴ MB، ۳۵ جدول؛ source/staging ۳۵/۳۵ و کلیدها برابر؛ staging بعداً drop شد. production/offsite/encryption اجرا نشده.
- **Demo order:** `test_send_live_demo_cli`/`test_execution_gate`/`test_live_gate` سبز؛ preflight بدون approval با id 999999 به `no_active_approval` و `written=false` منتهی شد؛ `live_approvals/orders/trades=0` میماند. بدون tuple/approval هیچ سفارشی نفرستاده نشده.

---

## ۳) ماتریس ۲۷ نیازمندی

وضعیتها: `implemented` = کد+تست+اجرا/ران (یا اجرا غیرقابلتعمیم/غیرمرتبط با شواهد کافی)، `partial` = کد+تست ولی فاصله/اجرا ناقص، `blocked` = وابستگی خارجی/تأیید انسانی، `not_started` = بدون کد/تست معتبر، `unverified` = دسترسی/زمان.

| # | نیازمندی | وضعیت | شواهد (کد/تست/اجرا) | اطمینان | severity/effort | acceptance |
|---|---|---|---|---|---|---|
| ۱ | اتصال MT5 با پایتون + مستندات | partial | `adapters/mt5_{client,real,fake}.py`، ADR 0001؛ `test_mt5_factory.py`/`test_mt5_real.py` سبز؛ integration real با ترمینال/حساب اجرا نشده | متوسط | P2/S | تست + read-only `account_info/terminal_info`/sync واقعی با ترمینال |
| ۲ | لیست whitelist انتخابی کاربر | implemented | `services/whitelist.py`، `routes/symbols.py`، `test_whitelist.py`؛ UI Settings add/remove + aria-label؛ smoke تست POST/DELETE | بالا | P2/S | backend + UI test add/delete + mock (انجامشده) |
| ۳ | دریافت نمادهای whitelist از MT5 | partial | `whitelist.add_symbol` با `symbol_info/select`؛ تست؛ بدون اتصال واقعی ترمینال | متوسط | P2/S | integration read-only با ترمینال/حساب دمو |
| ۴ | تمام دادهٔ تایمفریمها | implemented | `services/ingest.py`، `routes/sync.py`، `test_sync_api/ingest_bounds/sync_window_recovery`؛ DB `bars=99553`، `data_sync_state=14` | بالا | P2/S | تستها + یک sync واقعی/مock کامل؛ رفع data errors جدا |
| ۵ | بهروزرسانی داده در دیتابیس | implemented | `ingest._upsert_batch`/watermark، `test_ingest_upsert`؛ Alembic 0024؛ DB counts | بالا | P2/S | تست upsert/watermark + `alembic current` |
| ۶ | پردازش داده با پایتون | implemented | `ml/features.py`، `ml/label.py`، `services/ml/decision.py`؛ `test_ml_no_leakage` سبز | بالا | P2/S | تست no-leakage + یک run نمونه |
| ۷ | انتخاب/سفارشیسازی استراتژی برای نماد | implemented | `strategies/registry.py`، `service.py`، `symbol_settings.py`؛ `test_strategy_registry/api` + `test_symbol_settings` | بالا | P2/S | تست registry/symbol settings |
| ۸ | create/edit/upload/download/show/execution-check کد | partial | `strategies/code_service.py`، routes، `Strategies.tsx`؛ `test_custom_api/security`؛ کد ذخیره/دانلود/diff/check است، **اجرا کد آزاد/ایزوله نیست** و execution پیشفرض خاموش | متوسط | P1/M | isolated runner + امنیت/الگو/تست اجرا (فقط بعد از تصمیم امنیتی) |
| ۹ | بکتست با دادهٔ واقعی | implemented | `backtest/{engine,service,costs,metrics}`، `test_backtest_*`؛ ۲۸ run (run28 XAUUSD_l/H1: ۱ ترید، net -756.88؛ برای ML کافی نبود)؛ ۹۵۵۱۸ bar؛ تغییرات exit-policy در working tree commit نشده | متوسط | P1/S | تست + اجرای بکتست با دادهٔ واقعی/هزینه؛ commit تغییرات engine |
| ۱۰ | بهینهسازی و اعمال تغییرات | implemented | `optimizer/run.py`، `routes/optimizer.py`، `Optimization.tsx`؛ `test_optimizer/api` | بالا | P2/S | تست optimize/apply + یک اجرا |
| ۱۱ | حذف بکتستها | implemented | `DELETE /api/backtests/{id}`، `test_backtest_delete` (cascade/404) | بالا | P2/S | تست 204/404/cascade |
| ۱۲ | خروجی بکتست برای تحلیل | implemented | `backtest/export.py`، route، `downloadCsv`؛ `test_backtest_export` (CSV/JSON/R) | بالا | P2/S | تست export + دانلود |
| ۱۳ | ایجاد یادگیری ماشین مختلف | implemented | `ml/train.py`/services: ۱۱ مدل؛ `test_model_variants_train_and_serialize`؛ `test_api_creates_run...`؛ UI Models با OOS/پروونانس؛ ۱۱ run/model واقعی (۱۰ M15/M5 + run13/model12 XRPUSD_l/H1)؛ model 11 active (run12/version 10؛ 18 feature؛ 324 unique non-run15؛ test 0.4839؛ acceptance 259/0.57528958/128 kept/delta +8450.993/+30.431)؛ model 12 XRPUSD_l/H1 gradient candidate (run13؛ test 0.4783 < baseline 0.7101؛ promote نشده)؛ model 2 archived؛ model 6/7/8/10 candidates؛ model 9 cleaned؛ promotion model 11؛ run28 XAUUSD_l/H1 ۱ ترید کافی برای ML نبود؛ پوشش/retrain باقی | متوسط | P1/M | OOS/leakage/provenance + run واقعی/acceptance (اجرا local انجام شد؛ model 11 accepted؛ model 12 candidate/retrain/full coverage باقی) |
| ۱۴ | چرخهٔ زمانبندیشده/سفارشی ML | partial | `ml/scheduler.py`، services، `test_ml_scheduler` (model_type/metadata)؛ یک job واقعی M5 (run 4/model 4) ثبت شد؛ model 4 candidate؛ manual model 11 active؛ پوشش/acceptance باقی | متوسط | P1/M | تست scheduler + job واقعی/lock/failure (اجرا local انجام شد؛ full coverage/acceptance باقی) |
| ۱۵ | ML از بکتستها/تریدهای تکمیلشده | implemented | `build_trade_training_set`/loadها/route/UI؛ `test_api_trains_from_closed_trades` سبز؛ ۱۲۹۶ ترید بستهٔ XRPUSD_l/M15 -> ۱۱ run/model ... با OOS/leakage/provenance؛ model 11 active؛ model 12 XRPUSD_l/H1 candidate/run13 (test 0.4783 < baseline 0.7101؛ promote نشده)؛ model 2 archived؛ model 6/7/8/10 candidates؛ model 9 cleaned؛ acceptance model 11 شد (259/0.57528958/128 kept/delta +8450.993/+30.431)؛ dataset این کلید + M5 + run28 XAU/H1 ۱ ترید کافی نبود | متوسط | P1/L | dataset کامل + label/provenance/OOS + run واقعی/acceptance (local انجام شد؛ model 11 accepted؛ model 12 candidate/retrain/full coverage باقی) |
| ۱۶ | ML مخصوص هر نماد/TF و ذخیره | partial | `ml/registry.py`، scheduler `_active_model`؛ `test_ml_model_registry`؛ ۱۱ total: ۱ active (model 11 gradient/run12/version 10؛ 18 feature؛ 324 unique non-run15؛ test 0.4839؛ acceptance 259/0.57528958/128 kept/delta +8450.993/+30.431)؛ model 2 archived + ۹ candidate/cleaned (model 12 XRPUSD_l/H1 gradient candidate/run13، test 0.4783 < baseline 0.7101؛ promote نشده؛ model 6/7/8/10؛ model 9 cleaned؛ model 5/1/3/4)؛ run28 XAUUSD_l/H1 ۱ ترید کافی برای ML نبود؛ پوشش نماد/TF/acceptance ناقص | متوسط | P1/M | train/promote/active per symbol+TF + تست (endpoint/UI/tests سبز؛ model 11 accepted/active؛ model 12 candidate/promotion/retrain باقی) |
| ۱۷ | امتیازدهی سفارشی استراتژی/ML | implemented | `services/scoring*.py`، routes، `test_scoring/persistence/separation`؛ `score_snapshots=0` (قابلیت/تست است) | بالا | P2/S | تست scoring + یک snapshot |
| ۱۸ | مدیریت سرمایه/دراودان روزانه/کل/ریزش | implemented | `risk/{engine,reset}.py`، `routes/risk.py`؛ `test_risk_reset/sizing`؛ `risk_state=9`؛ live فقط با gate | بالا | P2/S | تست reset daily/total/manual/auto + live gate |
| ۱۹ | تنظیمات جداگانهٔ هر نماد | implemented | schema `symbol_settings.py` (همهٔ فیلدها) + `Settings.tsx` (full fields/whitelist) + `test_symbol_settings` + UI test save/add/delete | بالا | P2/S | تست schema↔UI + save/delete whitelist (انجامشده) |
| ۲۰ | ذخیرهسازی با PostgreSQL | implemented | migrations 0024، DB ۳۵ جدول، `test_backup_postgres`؛ production backup/restore جدا | بالا | P2/S | Alembic current + backup/restore staging |
| ۲۱ | بکاپ/رستور از بخشهای مختلف | partial | `services/backup.py`، routes (production 403/staging-only)، `test_backup_api/postgres`، `test_backup_offsite`؛ AES-GCM/offsite manifests/routes؛ staging restore/validate 2026-12-20 (۳۵/۳۵ tables/sha) سبز؛ production/offsite/encryption اجرا نشده | متوسط | P0/L (prod/offsite) / P1 (staging) | staging restore validate + production gate با approval/offsite/encryption |
| ۲۲ | لاگ هوشمند/جامع | implemented | `core/logging.py` (Rotating)، `services/ops.py`، `routes/ops.py`، `test_logging_json/ops`؛ viewer decision/execution/orders، retention/purge policy/CLI/tests/dry-run، redaction؛ viewer/filter/pagination/read-only/scheduler/last_purged_at implemented؛ Orders هم در API/UI/viewer | بالا | P2/M | retention/redaction + viewer کامل/فیلتر/pagination (انجامشده؛ auto/manual/tests/dry-run سبز) |
| ۲۳ | لاگ جامع سیگنال/ترید | implemented | `models/decision.py`/execution_log.py؛ `/api/logs/decisions`/execution + تبهای Logs + `net_profit`؛ pagination با `X-Total-Count`/offset/limit، فیلتر symbol/timeframe/strategy/ml_evaluated و strategy_id/allowed، retention/redaction meta، redaction متن و تست؛ UI pagination/filters/retention + smoke؛ `decisions=3`، `strategy_execution_logs=0`؛ policy 30/200k/manual + CLI/tests/dry-run (0/0)؛ default manual؛ auto/interval/last_purged_at implemented | متوسط | P1/M | API read-only + صفحهٔ Logs با filter/pagination (انجامشده؛ policy/tests/dry-run، scheduler/last_purged_at implemented؛ default manual، auto mode) |
| ۲۴ | خودکارسازی/ترید هوشمند | partial/blocked | `workers/live_runtime.py`، runtime/gates/approvals؛ `test_runtime_live/live_gate/execution_gate`/`test_send_live_demo_cli` سبز؛ `live_approvals/orders/trades=0`؛ preflight بدون approval `no_active_approval`/written=false/exit 2؛ سفارش دمو با tuple/approval منتظر است؛ live/auto بدون tuple/approval اجرا نشده؛ 4-c scope offsite/encryption در گزارش/طرح، بدون اجرا | بالا (کد) / P0 (live) | P0/L | gate read-only + shadow/24h + یک سفارش دمو با tuple/approval + acceptance؛ بدون tuple/approval denied؛ production/offsite/encryption gate |
| ۲۵ | داشبورد وب مدرن/پویا | implemented | ۱۱ صفحه، charts، `npm test` 27/27؛ build سبز؛ i18n صفحات/کامپوننت translate شده؛ Logs manual retention؛ key parity/test؛ centralization P2 | بالا | P2/S | build/smoke/هر route |
| ۲۶ | کنترل/مدیریت همهٔ تنظیمات از داشبورد | implemented | `Settings.tsx` کامل نماد/whitelist + همهٔ فیلدها + add/remove با aria-label؛ `/api/settings/inventory` (مجموعه/مسیر/قابل ویرایش/حسابرسی) و `/api/settings/audit` (filter/pagination/actor/changes) + UI inventory/audit + `test_settings_audit.py`؛ صفحات Optimization/Risk/Scoring/Models/Backups/LiveGate کنترلهای خود را دارند | بالا | P1/M | inventory کامل settings + UI/API/test هر دسته (انجامشده؛ audit فعلاً settings است؛ بقیهٔ صفحات کنترل خودشان) |
| ۲۷ | پشتیبانی فارسی/انگلیسی | implemented | `i18n.tsx` + provider (`locale`/`dir`/`t`/`tx`)؛ صفحات Scoring/Backups/LiveGate/LiveDashboard/Models/Strategies/Optimization/Risk/Placeholder و کامپوننتهای `ui.tsx`/`Charts.tsx` با `tx`/`t`؛ `Logs.tsx` با keys/manual retention/purge؛ smoke انگلیسی برای Overview/Models/Strategies؛ build/test سبز | بالا | P2/L | centralization catalog متمرکز + snapshot هر صفحه/کلید (P2) |

> این جدول وضعیت نهایی با شواهد امروز است؛ `partial` یعنی کد/تست هست ولی acceptance کامل/اجرا واقعی باقی است.

---

## ۴) register شکافها (خلاصه)

**P0 / human-gated**
- `۲۴` live/auto: بدون tuple/approval/terminal/owner/limits اجرا نمیشود؛ `live_approvals=1` (id1 active، demo account 91570948)؛ `live_orders=2` هر دو `rejected` با `reject_reason=script error before send` و بدون ticket/deal (no send)؛ `live_trades=0`؛ paper 3/3. preflight بدون approval `no_active_approval`/`written=false`. نیاز: gate read-only، shadow، یک سفارش دمو با tuple کامل، close/flat/reconcile، acceptance. 2026-12-21 ۲۲:۳۰ داده کامل شد: H1 1572، recent 74 بدون gap، 12-19/20 49 row؛ 73 bar تزریق شد (12-18T20–23 از tickهای XAUUSD_l، 12-19T00–12-21T01 از H1 XAUPUSD_l/contract perpetual، 12-21T01–20 از H1 XAUUSD_l؛ state ok، bars_fetched 73). shadow loop جدید `shadow-24h-20261221b` بدون `--sync` (از DB) اجرا شد؛ cycle 3234 shadow/0 signal؛ 1440 cycle/60s؛ paper runtime paused؛ 0 fill/order؛ live send/e acceptance انجام نشده.
- `۲۱` production restore/offsite/encryption: API production restore 403؛ staging-only؛ 2026-12-21 staging restore/validate `20261221T154230Z-bea17b93`/sha `b9e49d3b...`/۴.۰۵ MB/۳۵/۳۵ tables و key counts سبز، staging بعداً drop شد؛ production/offsite/encryption اجرا نشده. 4-c: offsite/encryption در دامنهٔ گزارش/طرح؛ نیاز: ابزار/تصمیم offsite/encryption، تأیید انسانی، backup؛ هیچ اجرا نشده.
- `۰۸` اجرای کد آزاد: فعلاً غیرفعال/ایزوله نیست؛ فعالکردن نیازمند runner جدا، limits، approval، checksum، rollback. (gap امنیتی، نه کار روزمره.)

**P1**
- `۱۳/۱۵/۱۶` ML: OOS/leakage/provenance و runهای local واقعی انجام شد (M15 gradient 0.9023/پروونانس pass؛ M5 scheduler candidate 0.5338)؛ model 2 برای XRPUSD_l/M15 active است؛ باقی: پوشش بیشتر نماد/TF، acceptance نسبت به strategy-only و promotion/active coverage. `ml_models=4` با ۱ active/۳ candidate.
- `۲۳` لاگ سیگنال/ترید: API/UI تبها/ستونها، pagination/filter/redaction و policy 30/200k/manual با CLI/tests/dry-run (0/0) هست؛ باقی scheduler/last_purged_at و یک viewer یکپارچه/گسترهٔ کامل؛ هیچ purge زنده اجرا نشده.

**P2**
- `۲۷` i18n: صفحات/کامپوننتها ترجمه و smoke انگلیسی سبز شد؛ باقی P2 centralization کاتالوگ متمرکز و audit کلید/تست هر صفحه.
- `۱/۳/۴/۵/۶/۷/۹/۱۰/۱۱/۱۲/۱۷/۱۸/۲۰/۲۵` قابلیت/تست/داده دارند؛ شکافها mostly docs/ران واقعی/کیفیت داده/ارجاعهای قدیمی.
- اسناد: README/runbook با 346/22 بهروز شد؛ runbook 0022 تاریخچه است؛ traceability «۲۷/۲۷» معنی نگاشت فاز نه وضعیت اجرا.
- data sync: `data_sync_state=14` شامل خطاهای داده (coverage/gap)؛ این موضوع داده است، نه شکاف کد.

---

## ۵) ریسکهای باقیمانده

- tree dirty: تغییرات backtest/live/launcher تأییدنشده؛ commit نکن/قاطع نکن؛ کد i18n `3a5b970` و logs `81f9e97` commit شده؛ ML/backup/demo promotion/restore/order با gate پشت سر است؛ pre-existing جدا میماند.
- live/دمو: دمو ≠ لایو؛ netting/hedging/requote/commission/swap/contract size؛ بدون tuple/approval سفارش نفرست.
- production restore/offsite/encryption: ریسک داده/سرور؛ اول staging/backup/انسان؛ production 403.
- ML: model 11 gradient/run12/version 10 active با acceptance 259/18 ویژگی/324 non-run15، OOS/leakage pass؛ model 2 archived؛ پوشش بیشتر نماد/TF و acceptance نسبت به strategy-only باقی است؛ بدون acceptance نارسی/حیّت.
- i18n: صفحات/کامپوننت/Logs ترجمه و smoke انگلیسی/build سبز؛ centralization/key audit/complete snapshot P2.
- logs: policy 30/200k/manual/CLI/tests/dry-run سبز؛ default manual؛ auto/interval/last_purged_at implemented؛ viewer/filter/pagination/read-only سبز؛ حجم/retention/بدون راز.
- data sync: خطاهای coverage/gap در `data_sync_state=14`؛ نیاز بررسی داده، نه کد.

---

## ۶) قدمهای بعدی (اولویت)

1. **سفارش دمو با tuple کامل:** preflight بدون approval به `no_active_approval`/`written=false` سبز شد؛ از کاربر/ops symbol/side/volume/SL/TP/strategy/magic/request-id + account/server/connection fingerprint + approval. سپس dry-run → send با `--send-one --confirm DEMO-LIVE` → record ticket/deal/position/SL/TP/DB → manual close/flat → verify. بدون tuple/approval هیچ ارسالی.
2. **restore production/offsite/encryption:** gate انسانی + backup/validate staging (2026-12-20 سبز) + ابزار/تصمیم؛ production 403 باقی بماند.
3. **i18n:** صفحات/کامپوننت/Logs ترجمه و smoke انگلیسی/build سبز؛ P2 centralization کاتالوگ متمرکز و audit کلید/تست هر صفحه.
4. **ML acceptance:** model 11 active برای run12/version 10 با OOS/leakage pass و 259/18 ویژگی/324 non-run15؛ پوشش بیشتر نماد/TF و acceptance نسبت به strategy-only باقی است؛ coverage probe: run13/model12 XRPUSD_l/H1 candidate (test 0.4783 < baseline 0.7101؛ promote نشده) و run28 XAUUSD_l/H1 ۱ ترید کافی برای ML نبود؛ `ml_models=11`/`ml_training_runs=11`/`backtest_runs=28` مستند شد.
5. **لاگ کامل:** policy/CLI/tests/dry-run/viewer/filter/pagination/read-only سبز؛ scheduler/last_purged_at و یک viewer یکپارچه/گسترهٔ کامل باقی؛ `strategy_execution_logs`/decisions را ردیابی کن.
6. **اسناد/commit:** README/runbook را با 346/22/0024 و evidence امروز (ML/logs/backup/demo) بهروز کن؛ کد logs `81f9e97` و commitهای امروز commit شده؛ اسناد/plan commit جدا شود؛ dirty pre-existing را جدا نگه دار؛ checker/full gate سبز.
7. **حسابرسی نهایی:** اگر tuple/approval داده شد، evidence سفارش/close/flat/revoke/kill را ثبت کن؛ در غیر این صورت `blocked/unverified` باقی است و هیچ ادعای live نباشد.

**بدون tuple/approval/تأیید:** هیچ سفارش live/دمو، restore production/offsite/encryption، commit تغییرات dirty/غيرمرتبط، و هیچ حذف gate/test انجام نمیشود.

## ۷) گیت نهایی/commit (۲۰۲۶-۱۲-۲۰ ۱۳:۳x)
- backend: `360 passed, 1 deselected in 74.08s`، exit 0؛ ruff `All checks passed!`؛ compileall بدون output؛ checker `OK: skills, agent cards, lessons, and registry are consistent.`؛ web build `tsc --noEmit && vite build` سبز (`index-CG5k3feu.js 368.39 kB`)؛ web `27 passed (27)`؛ alembic `0025_settings_audit (head)`.
- commit این مرحله: `48194e2` (code/tests retention scheduler/state) و `900b36f` (docs/plan/README/runbook با 346/22/0024)؛ commit جدا از dirty pre-existing.
- commit ۲۰۲۶-۱۲-۲۲: `0388802` (settings inventory/audit API/UI + tests) و `f28adb4` (docs/plan baseline/verify + 360/27/0025)؛ `backend/tests/test_orders_pagination.py` (۳ تست) جدا commit میشود؛ dirty pre-existing دستنخورده.
- باقیماندهٔ غیرکمریسک: سفارش دمو با tuple/approval (current: approval 1/orders 2 rejected/no fills/trades 0)، restore production/offsite/encryption (gate انسانی/ابزار)، 24h shadow/auto (loop b running from DB; 0 fills)؛ بدون اثری برای اینها ادعای سبز نکن.

## ۸) اجرا ۲۰۲۶-۱۲-۲۱: restore/24h shadow
- **restore:** `scripts/manual_backup_restore_check.py --staging-db ai_smart_trading_restore_20261221` exit 0؛ backup `20261221T154230Z-bea17b93`، sha256 `b9e49d3babe0707c7dd0c48ea8498a17dd623338a5f42dc87bf6c00396d0f93e`، ۴.۰۵ MB، ۳۵ table؛ source/staging ۳۵/۳۵ و کلیدها برابر (bars 95,518، paper 3/3، decisions 3، worker_runs 3,139)؛ staging drop شد؛ production/offsite/encryption دستنخورده.
- **shadow:** terminal64 start شد؛ paper runtime را برای قفل بین paper/live متوقف کرد؛ loop `shadow-24h-20261221` با `--sync --shadow --interval 60 --max-cycles 1440 --max-errors 0` در background started (pid/session `proc_8b97b6a7b728`، 19:15). cycle 3204/3205 `shadow`/equity 1046.17/0 signals/0 filled/0 errors؛ ولی `data coverage failed for XAUUSD_l H1: first=2026-12-21T01:00Z, last=15:00Z` و DB bars تا 2026-12-18T22:30؛ loop خطای data را میپذیرد و 1440 cycle ادامه میدهد. `live_orders`/trades/positions بدون تغییر (2 rejected/no send، 0 trade)؛ no live fill.
- **data fill:** 2026-12-21 22:30؛ H1 1572، recent 74 بدون gap، 12-19/20 49 row؛ 73 bar جدید/بهروزشده: 12-18T20–23 از tickهای XAUUSD_l (volume 0)، 12-19T00–12-21T01 از H1 `XAUPUSD_l` (contract perpetual/bridge؛ 50 bar)، 12-21T01–20 از H1 XAUUSD_l؛ `data_sync_state` ok/error null/last 2026-12-21T20:00Z/73. Bridge price continuity بررسی شد (jump حداکثر ~۰.۱۶٪)؛ historical gaps قبلی/تعطیلیات بازار دستنخورده.
- **shadow restart:** `shadow-24h-20261221b` بدون `--sync` (از DB) background started، 1440 cycle/60s؛ cycle 3234 `shadow`/0 signal/0 fill/0 errors؛ bar آخر 12-21T20:30+03:30 (۱۷:۰۰Z) چون cycle در ۱۸:۵۷Z شروع شد و ۱۸:00Z هنوز بسته نشده؛ paper runtime paused؛ 0 fill/order؛ live send/e acceptance انجام نشده.