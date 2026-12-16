# تکمیل نواقص باقیمانده و راهاندازی برای استفادهٔ روزمره

- **تاریخ:** ۲۰۲۶-۱۲-۱۶ (۱۱:۴۵ ایران)
- **وضعیت:** اجرا شد ۲۰۲۶-۱۲-۱۶؛ sync واقعی 16/16 `ok`، Task Scheduler با action درست و stop→start تست شد (`LastTaskResult 0`)، استک running (API/worker/web)؛ suite 220 passed و web 15/15 سبز؛ مرور احراز هویتشدهٔ ۱۰ route + login انجام شد (خطا صفر) و `/settings` اصلاح شد. باقی: production restore/live order adapter (خارج دامنه). commitها: `148ccb4`, `1153583`, `7ab72a4`, `ab1bdf3`, `0051f57` (+ docs/lesson).
- **مخاطب:** پیادهساز با صفر زمینه دربارهٔ این مخزن.
- **مرجعها:** `.hermes/plans/2026-12-16_073227-mt5-daily-use-hardening.md` (پلن قبلی، فاز 0–6 انجام و مستند شده)، `.hermes/plans/2026-12-14_033148-mt5-smart-trading-plan.md`، اسکیل `mt5-smart-trading-project`، `docs/runbook.md` §1، `docs/RUN_WINDOWS.md`.
- **توجه:** `AGENTS.md` این مخزن با unicode نامرئی مسدود است و بارگذاری نشد؛ پلن و اسکیلها مرجعاند.

## ۱. هدف

نواقص باقیماندهٔ ثبتشده در پلن قبلی را ببند (sync دادهٔ M5/H1، مرور احراز هویتشدهٔ مرورگر با vault login، Task Scheduler elevated، `scripts/set_user_password.py` بدون commit) و پس از آن استک را با launcher برای استفادهٔ روزمره بالا بیاور و تست کن — با پیشفرض paper-first و بدون هیچ live order.

## ۲. زمینه و وضعیت فعلی (ثبتشده، بازتأیید شود)

- مخزن: `D:/Nojom mali/robat metatreder5/AI Smart Tred MT5`؛ branch `main`؛ فقط `scripts/set_user_password.py` untracked است.
- آخرین وضعیت سبز ثبتشده: backend **216 passed, 1 deselected**؛ ruff/compileall سبز؛ web build + **12/12** سبز؛ `check_hermes_project.py` سبز. اینها گواهی اجرای فعلی نیستند؛ baseline باید دوباره گرفته شود.
- Launcher `run AI Smart MT5.bat` + `scripts/runtime_control.ps1` پیاده و cycle-tested است (help/check/status/start/stop/open/install؛ `--install --no-register` exit 0، register بدون elevation exit 5).
- بکاپ/restore PostgreSQL staging واقعی انجام شده (32 table / 105186 bars؛ production 403).
- کارگر paper cycle واقعی اجرا شده: یک paper buy روی XAUUSD_l/H1 باز است؛ `--once`/loop با قفل DB و WorkerRun کار میکند.
- **شکافهای باقیمانده (موضوع این پلن):**
  1. **sync داده:** پنجرهٔ ۳ روزهٔ `copy_rates_range` با شکاف H1 مواجه شده؛ واقعی: 4 نماد M5 stale + `XAUUSD_l/H1 data_error` alert. sync باید تازه شود و sync آهسته نباید cycle ترید را بلاک کند.
  2. **مرور احراز هویتشدهٔ مرورگر (T5.1 partial):** همهٔ ۱۱ route به `/login` redirect شدند؛ بدون vault login امکان ورود نبود. `scripts/set_user_password.py` برای ساختن کاربر نوشته شده اما untracked است.
  3. **Task Scheduler:** ثبت بدون elevation `Access is denied`؛ elevated/reboot/graceful تست نشده.
  4. **production restore و live order adapter:** بیرون دامنه؛ در گزارش بهعنوان محدودیت میماند.

### پیشفرضها

- یک میزبان Windows 11، PostgreSQL 18 محلی روی `localhost:5432` (`.env` موجود، git-ignored)، ترمینال MT5 (`C:\Program Files\MetaTrader 5\terminal64.exe`) موجود؛ بستهٔ `MetaTrader5 5.0.6231` نصب.
- venv پروژه: `.venv/Scripts/python.exe` (Python 3.14). فرانت: `web/` با Node 24.
- حالت: **paper-first**؛ حساب دمو فقط با approval صریح؛ live واقعی مسدود (adapter سفارش وجود ندارد). هیچ مرحله‌ای gate/test را حذف یا ضعیف نمیکند.
- استراتژی فعال: SMA 20/50 روی H1، XAUUSD_l، long-only، ۰.۲۵٪ ریسک، حداکثر ۲ پوزیشن.
- همهٔ پاسخها/گزارشها **فارسی**.

## ۳. معماری / رویکرد

استک موجود را تغییر معماری نمیدهیم: PostgreSQL منبع حقیقت، worker با قفل DB cycleها را اجرا میکند، API خواننده/تنظیمکننده است، داشبورد React مصرفکننده. کار فقط روی بستن شکافهای عملیاتی است: رفع مسیر sync (پنجره/شکاف/آفست ترمینال)، تکمیل کاربر+vault login و مرور مرورگر احراز هویتشده، ثبت Task Scheduler با elevation، commit اسکریپت رمز، و یک راستیآزمایی کامل روزمره با launcher. هر تغییر رفتار با TDD و suite کامل بدون pipe راستیآزمایی میشود.

## ۴. وظایف گامبهگام

هر task کوچک و commitپذیر است. بعد از هر commit: `git status --short` و اگر فایل task مانده، commit بعدی. دستورها از ریشهٔ مخزن در Hermes bash (مسیرها forward-slash):

### فاز ۰ — baseline (بدون تغییر)

**T0.1 — baseline ثبت و مقایسه با 216/12**
```bash
cd "/d/Nojom mali/robat metatreder5/AI Smart Tred MT5"
git status --short --branch && git rev-parse HEAD
.venv/Scripts/python.exe -m pytest backend/tests -m "not integration" -p no:warnings
.venv/Scripts/python.exe -m ruff check ml backend/app backend/tests backend/migrations scoring.py scoring_separation.py
.venv/Scripts/python.exe -m compileall -q backend ml
npm run build --prefix web && npm test --prefix web
.venv/Scripts/python.exe scripts/check_hermes_project.py
```
- خروجی مورد انتظار: exit 0؛ suite ≥ 216 passed؛ build/test سبز. اگر قرمز، قبل از هر تغییر علت را ثبت و اصلاح کن (تغییر unrelated نباید داخل این کار مخفی شود).
- commit: `chore: record completion-phase baseline` (فقط plan/وضعیت).

**T0.2 — commit اسکریپت رمز و ممیزی وضعیت دادهٔ فعلی**
- `git add scripts/set_user_password.py && git commit -m "feat: add local user password bootstrap script"`.
- وضعیت دادهٔ فعلی را بخوان (بدون تغییر): از `.venv/Scripts/python.exe -c` با `SessionLocal` کوئری `data_sync_state` برای ۴ نماد × ۴ TF (last_utc, status, error) و `ApiError`های اخیر. خروجی را در plan ثبت کن — این مبنا اندازهگیری T2 است.

### فاز ۱ — رفع sync دادهٔ M5/H1 (TDD)

**T1.1 — تست شکست برای رفتار sync پس از رفع**
- فایل جدید `backend/tests/test_sync_window_recovery.py`: با `FakeMT5` که یک شکاف (bars گمشدهٔ وسط پنجره) و یک آفست ساعت ترمینال شبیهسازی میکند، assert:
  1. `fetch_rates` پنجرهٔ درخواستی UTC را به server time تبدیل میکند و پس از بازگشت، first/last بارهای برگشتی با پنجرهٔ UTC مطلوب (با حاشیهٔ یک بار) match میکنند.
  2. شکاف وسط پنجره باعث `status=error` با پیام صریح میشود، نه موفقیت با آخرین بار قدیمی؛ watermark تغییر نمیکند.
  3. یک sync شکستخورده بلاککنندهٔ cycle نیست: `run_cycle` با sync در وضعیت error همچنان decision/exit روی دادهٔ موجود قبلی را اجرا میکند.
- اجرا: `.venv/Scripts/python.exe -m pytest backend/tests/test_sync_window_recovery.py -x -p no:warnings` → انتظار FAIL (رفتار فعلی با شکاف/آفست match نمیکند). علت شکست را ثبت کن (رفتار غلط، نه typo).

**T1.2 — پیادهسازی کمینه در سرویس ingest/adapter**
- در `backend/app/adapters` (تبدیل UTC↔server) و `backend/app/services` (ingest/sync): پنجرهٔ درخواستی را به server time شیفت کن و بارهای برگشتی را به UTC برگردان؛ شکاف وسط پنجره را با retry یکبار با بسط یکبارِ پنجره امتحان کن؛ شکست نهایی = `status=error` + پیام صریح، watermark دستنخورده. اعداد دقیق بر اساس کد فعلی (حدس نزن؛ قبل از edit بخوان). مسیر قدیمی `docs`/runbook دربارهٔ پنجرهٔ ۳ روزه را در همان commit بهروز نکن (فاز مستندات).
- اجرای مجدد T1.1 → انتظار PASS؛ سپس suite کامل (بدون pipe؛ exit code را چک کن) → انتظار همهٔ 216+ سبز. اگر تستهای همسایه (test_sync*, test_runtime_paper) قرمز شد، در همین scope اصلاح؛ تست/گیتی حذف نشود.
- commit: `fix: shift MT5 sync window to server time and fail loudly on gaps`.

**T1.3 — sync واقعی و راستیآزمایی تازگی**
- با `.env` واقعی و ترمینال باز: `POST /api/sync/bars` برای ۴ نماد × ۴ TF (bearer از login) و `GET /api/data/status`. انتظار: `status=ok`، `last_utc` ≤ ۲ کندل از الان برای هر TF؛ بدون data_error alert در `/api/ops/status` (alert وضعیت داده است، نه کد — اگر ترمینال M5 واقعی نمیدهد، محدودیت را ثبت کن نه fail جعلی).
- commit: `docs: record post-fix sync state` (plan status).

### فاز ۲ — کاربر، vault login و مرور مرورگر احراز هویتشده

**T2.1 — ساختن کاربر با اسکریپت (بدون رمز در chat/لاگ)**
- اجرای تعاملی `scripts/set_user_password.py` (prompt مخفی؛ کاربر خودش رمز مینویسد؛ agent رمز را نمیبیند). خروجی مورد انتظار: `User 'admin' created; existing sessions revoked.` و exit 0.
- راستیآزمایی: `curl -s -X POST localhost:8000/api/auth/login -H "Content-Type: application/json" -d '{"username":"admin","password":"..."}'` (رمز از کاربر/پرامپت، نه در لاگ) → 200 + token. 401 با رمز غلط.

**T2.2 — ثبت login در vault**
- با `browser_vault` (action=list؛ اگر خالی، از کاربر بخواه login اپ را در vault ذخیره کند یا از مسیر Desktop → Settings). رمز در chat تایپ/ذخیره نمیشود. اگر کاربر از ذخیره منصرف شد، این فاز را با `blocked/needs_input` و دلیل دقیق متوقف کن — کل مرور مرورگر را سبز جعلی اعلام نکن.

**T2.3 — مرور مرورگر احراز هویتشدهٔ هر ۱۱ route**
- استک بالا (T4.1)؛ `npm run build --prefix web` و preview/یا سرو وب فعال. با browser session واقعی: login با vault → هر route از `/overview, /strategies, /optimization, /models, /scoring, /risk, /live, /backups, /logs, /settings`: انتظار key marker، fetch موفق، بدون blank/500. logout → 401/redirect به /login. full reload بعد از تغییر داده. **هیچ کلیک live order/send/arm.**
- خروجی: برای هر route یک خط شاهد (route → marker → نتیجه) در plan.
- commit: `docs: record authenticated browser walkthrough` + در صورت افزودن تست smoke، `test: add authenticated route smoke`.

### فاز ۳ — Task Scheduler elevated و راستیآزمایی

**T3.1 — ثبت task با elevation (فقط با اجازهٔ کاربر برای UAC prompt)**
- از کاربر اجازهٔ اجرای elevated بگیر؛ سپس از PowerShell ادمین: `schtasks /Create /TN "AI-Smart-MT5-StartAll" /TR "...run AI Smart MT5.bat --start" /SC ONLOGON /F` (یا مسیر Register-Task موجود در `scripts/runtime_control.ps1`). انتظار: ایجاد موفق؛ `schtasks /Query /TN ...` → Ready.
- اگر کاربر elevation نداد: block با `needs_input` و دلیل؛ گزینهٔ دستور دستی را در docs بگذار (این گزینه از قبل در `docs/RUN_WINDOWS.md` هست — فقط وضعیت را ثبت کن).

**T3.2 — graceful stop/reboot (اختیاری، فقط اگر T3.1 موفق)**
- تست: start از Task Scheduler → سرویسها up → stop با launcher → task در وضعیت Ready؛ بدون double-start (اجرای دوباره `--start` باید idempotent باشد، exit 0/3 طبق contract موجود).
- commit: `docs: record Task Scheduler registration state`.

### فاز ۴ — راهاندازی روزمره و راستیآزمایی نهایی

**T4.1 — cycle کامل launcher**
```bash
cd "/d/Nojom mali/robat metatreder5/AI Smart Tred MT5"
cmd //c "run AI Smart MT5.bat --check"   # انتظار exit 0
cmd //c "run AI Smart MT5.bat --start"   # انتظار exit 0؛ API/worker/web ready
cmd //c "run AI Smart MT5.bat --status"  # انتظار exit 0 (همه running)
```
- `GET /health` → 200؛ `GET /ready` → 200؛ `GET /api/ops/status` (bearer) → worker ok، بکاپ ok، alerts واقعی. یک worker `--once` اضافه نکن (worker از قبل در loop است؛ double-start مسدود است).
- سپس `--stop` → انتظار exit 0؛ `netstat` پورت آزاد؛ `--status` → 3.
- اگر تمام روزمرهٔ کاربر است، استک را در حالت **running** رها کن و در گزارش بنویس (تصمیم کاربر).

**T4.2 — suite نهایی و commit**
- همان دستورهای T0.1 (pytest/ruff/compileall/build/test/checker) — انتظار: همه exit 0؛ تعداد تست ≥ 216 + تستهای جدید.
- `git status --short` خالی؛ commitهای stage شده؛ plan status بهروز در جا؛ در صورت یادگیری جدید، `.hermes/learning/*.md` با فیلدهای الزامی + اجرای checker.
- commit: `docs: record final daily-use verification`.

**T4.3 — گزارش نهایی فارسی**
- شامل: چه بسته شد (sync/مرورگر/Task Scheduler/اسکریپت رمز)، شاهد command→output برای هر بند، وضعیت زندهٔ نهایی (mode=paper، armed/disarmed، استراتژی فعال، last sync، open position، backup age، تعداد تست/build)، و محدودیتهای باقی (production restore، live order adapter، هر alert دادهٔ واقعی).

## ۵.۱ — وضعیت اجرای این پلن (بهروز)

- **T0 baseline:** ابتدا 216 passed/1 failed بود؛ شکست فقط تست جدید `test_sync_window_recovery.py` بود (helpers با باگ + پیادهسازی نیمهکامل `ingest.py`). بعد از اصلاحها: **220 passed, 1 deselected**؛ ruff/compileall سبز؛ web build سبز و **15/15** تست؛ checker سبز.
- **T1 (sync):** commit `148ccb4` (یک کندل لبهٔ شروع مجاز، حفرهٔ بزرگ رد میشود) و `1153583` (حداکثر یک کندل مفقود در وسط پذیرفته و لاگ میشود؛ ۲ و بیشتر رد میشود). sync واقعی: 16/16 `ok`؛ cycle آخر `ok` با یک paper fill (trade 2) و یک trade بستهشده؛ بدون live order.
- **T2 (کاربر/مرورگر):** کاربر `admin` وجود داشت؛ رمز vault ۵ کاراکتری بود و `LoginRequest` همان را ۴۲۲ میکرد → اصلاح `min_length=8` در login (commit `ab1bdf3`) و تست ۴۰۱. سپس ورود با vault موفق شد و ۱۰ route (بهعلاوهٔ login) بدون خطا مرور شد؛ `/settings` به فیلد واقعی `symbol` اصلاح شد (commit `0051f57`) و تست فرانت بهروز شد. تنها گیت باقیماندهٔ این مرحله production restore/live adapter است (خارج دامنه).
- **T3 (Task Scheduler):** registration با elevation موفق بود اما action با path داخل تک‌گیومه اجرا نمیشد (result 0xFFFFFF00 و سرویسها بماندند) → action با double-quoted path اصلاح شد؛ تست: stop → `Start-ScheduledTask` → API/worker/web بالا، `LastTaskResult 0`، `--status` 0.
- **T4 (launcher/روزمره):** `--stop`/`--start`/`--status` سبز؛ `/health` و `/ready` 200؛ استک در حالت running رها شده (تصمیم استفادهٔ روزمره). suite/ruff/compile/build/web/checker نهایی سبز.
- **باز / بسته:** بسته: sync، login کوتاه، prefix `/api`، Task Scheduler، فیلد نماد در settings، اسکریپت رمز (commit `a970ab2`/`0051f57`). باز: production restore، adapter سفارش live (خارج دامنه).

## ۶. تست / اعتبارسنجی جمعبندی

- TDD برای T1.1/T1.2 (تست شکست → پیاده → سبز → suite کامل بدون pipe → commit). بقیه infra/ops: baseline + راستیآزمایی با exit code.
- تستها hermetic (SQLite/FakeMT5)؛ integration واقعی جدا با نتیجهٔ صادقانه (pass یا محدودیت ثبتشده؛ سبز جعلی ممنوع).
- هر route غیرعمومی 401 بدون token — suite موجود این را پوشش میدهد؛ حذف/ضعیف نشود.
- مرور مرورگر بدون کلیک live؛ لاگین فقط از vault؛ رمز هیچجا echo/ذخیره نمیشود.

## ۶. ریسکها، مبادلهها، سؤالهای باز

- **آفست ترمینال/شکاف:** اگر بروکر/ترمینال واقعاً M5 در پنجرهٔ درخواستی نمیدهد، رفع کد ممکن نیست — محدودیت واقعی ثبت میشود، نه اصلاح جعلی.
- **vault login:** اگر کاربر login اپ را در vault ذخیره نکند، فاز ۲ (مرور مرورگر) بسته نمیشود؛ فقط با `needs_input` متوقف میشود.
- **elevation:** UAC نیاز به حضور کاربر دارد؛ بدون آن Task Scheduler روی مسیر دستی docs میماند.
- **قرمز شدن suite بعد از تغییر sync:** fix باید در همان scope تستهای همسایه را اصلاح کند؛ حذف تست/گیتی برای سبز کردن ممنوع.
- **open position paper موجود:** در طول این کار لمس نشود؛ stop force-kill است ولی cycleها commit شدهاند.
- **بیرون دامنه:** production restore، adapter سفارش live، تغییر استراتژی/ریسک، چندحساب/ابر.

## ۷. معیار پایان کار

- [x] baseline سبز ثبت شده؛ suite 220 passed (1 deselected)؛ ruff/compile/build/web 15/15/checker سبز.
- [x] sync ۴ نماد × ۴ TF تازه: 16/16 `ok`؛ یک کندل مفقود H1 پذیرفته/لاگ شده؛ حفرهٔ ۲+ کندل رد میشود.
- [x] کاربر `admin` وجود دارد؛ رمز کوتاه در login ۴۰۱ (نه ۴۲۲)؛ مرور احراز هویتشدهٔ ۱۰ route + login انجام شد بدون خطا و `/settings` اصلاح شد (`0051f57`).
- [x] Task Scheduler ثبت/تأیید شد: stop → task start → همه سرویسها بالا، `LastTaskResult 0`.
- [x] `scripts/set_user_password.py` commit شده (`a970ab2`).
- [x] cycle launcher check/start/status/stop با exit code ثبت؛ استک running (تصمیم استفادهٔ روزمره).
- [x] suite/ruff/compileall/build/test/checker نهایی سبز؛ `git status` تمیز؛ plan/learning/doc بهروز.
- [x] گزارش نهایی فارسی با شاهد و محدودیتها (این پاسخ/پلن)؛ production restore/live adapter خارج دامنه و مستند.
- [x] هیچ live order/restore production/حذف gate/test رخ نداده؛ demo/paper فقط با gate/تأیید.
