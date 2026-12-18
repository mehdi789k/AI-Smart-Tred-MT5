# راهاندازی ویندوز / فایل اجرایی

این سند برای میزبان ویندوزی ۱۱ استفاده میشود. پیشفرض **paper-only** است؛ کد live execution/manual sender و gate وجود دارد، اما هیچ سفارش دمویی/لایو ارسال نشده و approval/order tuple موجود نیست. هیچ راز/رمزی در bat/گیت/لاگ نوشته نمیشود.

## فایل اجرایی

`run AI Smart MT5.bat` در ریشهٔ مخزن است. منوی تعاملی:

1) نصب/آپدیت
2) بررسی/عیب‌یابی
3) راه‌اندازی API + worker paper + web preview
4) توقف کامل
5) راهنما
6) وضعیت/در حال اجرا بودن
7) باز کردن وب (اگر لازم بود شروع کند)
0) خروج

flags غیرتعاملی:

```bat
run AI Smart MT5.bat --install
run AI Smart MT5.bat --install --no-register
run AI Smart MT5.bat --register
run AI Smart MT5.bat --check
run AI Smart MT5.bat --start
run AI Smart MT5.bat --status
run AI Smart MT5.bat --open
run AI Smart MT5.bat --stop
run AI Smart MT5.bat --guide
run AI Smart MT5.bat --help
```

exit codes: `0` موفق، `2` پیش‌نیاز/مشکل check/install/update، `3` شروع/status/open کامل نیست، `4` توقف ناقص، `5` نصب کامل ولی ثبت logon نیاز به elevation/مجوز دارد. `--install` به‌طور پیش‌فرض logon را ثبت می‌کند؛ در شل غیرمجاز install موفق است ولی exit 5 می‌دهد. `--install --no-register` نصب/آپدیت بدون ثبت است (exit 0) و `--register` فقط ثبت logon را تلاش می‌کند (نیاز elevation). لاگ: `logs/bat.log` و `logs/runtime.log`؛ خروجی سرویس‌ها در `logs/api.out/.err`، `logs/worker.out/.err`، `logs/web.out/.err`.

## نصب/آپدیت (`--install`)

- بررسی Python 3.13/3.14 (اول 3.14، بعد 3.13، بعد `python`)، Node/npm، PostgreSQL روی `localhost:5432`، ترمینال MT5 (`terminal64`)، venv، `web/dist`.
- `.venv` را می‌سازد (اگر نبود) با Python 3.13/3.14؛ `pip install -e ".[dev,mt5]"`، `npm install`، `npm run build`، `alembic upgrade head`؛ خروجی هر گام در کنسول و `logs/runtime.log`.
- اگر `.env` نبود، از `.env.example` کپی می‌کند و **overwrite نمی‌کند**؛ مقادیر `DATABASE_URL`/MT5 را در `.env` (git-ignored) پر کنید. رمزها را از vault/مدیریت رمز وارد کنید، نه در bat/گیت.
- ثبت Task Scheduler با action `-Action StartAll` برای راه‌اندازی در logon با restart on failure (۳ بار هر ۱ دقیقه) تلاش می‌شود. بدون elevation `Access is denied` می‌دهد و install با exit 5 تمام می‌شود (install موفق، ثبت ناموفق). `--install --no-register` exit 0 بدون ثبت؛ `--register` فقط ثبت logon را تلاش می‌کند (نیاز elevation)؛ با `schtasks` دستی هم ثبت می‌شود. بدون elevation، `--start`/`--open` دستی کافی است.
- اجرای دوم idempotent است؛ migration فعلی head است و داده/بکاپ را تغییر نمی‌دهد؛ warningهای npm باعث abort نمی‌شوند (EAP Continue و بررسی exit code).

## بررسی (`--check`)

- venv/Python 3.13/3.14، Node/npm، پورت PostgreSQL، ترمینال MT5، `alembic current` باید head باشد، `web/dist`، API `/ready`، web preview 4173، worker، `.env`، ثبت Task Scheduler (OK/WARN) و جدیدترین بکاپ/سن آن (≤26h OK/WARN).
- سرویس‌های در حال اجرا یا نبودن‌ها `[OK]/[WARN]` می‌شوند؛ فقط نبود پیش‌نیاز/مigrations/dist/DB/ready `FAIL` و exit 2 می‌دهد. مالکیت worker: دو یا بیشتر process worker `FAIL`/exit 2 است؛ صفر worker `WARN` است. `--status` exit 0 وقتی API/web **و دقیقاً یکی** از workerها (paper یا live) در حال اجرا هستند؛ exit 3 با صفر/چند worker یا هر سرویس نیست. `--start-live` قبل از هر تغییری ترمینال و live gate را بررسی می‌کند و فقط بعد از آن paper را برای live قطع می‌کند.
- check فقط خواندنی/تجدید‌تلاش است؛ داده/بکاپ/سرویس را حذف/تغییر نمی‌دهد. `--open` اول شروع لازم را انجام می‌دهد و مرورگر را روی `http://127.0.0.1:4173` باز می‌کند.

## شروع/توقف (`--start` / `--stop`)

- `--start` اول API را روی `127.0.0.1:8000` بالا می‌آورد و `/ready` صبر می‌کند؛ بعد worker paper loop (`python -m workers.runtime --interval 60`) با ۸ ثانیه بررسی زنده بودن و web preview روی `4173`؛ اگر live worker فعال باشد `--start` با پیام و exit 3 می‌ماند (جایگزین: `--start-live`). worker paper با قفل DB یک-cycle-هم‌زمان و با قفل process یک-owner دارد. `--start-live` ترمینال و live gate را بررسی می‌کند، سپس paper را برای live قطع می‌کند و فقط یک worker live را بالا می‌آورد. `--status` exit 0 وقتی API/web و **دقیقاً یکی** از workerها هستند و exit 3 با صفر/چند worker یا هر سرویس نیست. `--open` شروع لازم را انجام می‌دهد و مرورگر را روی `http://127.0.0.1:4173` باز می‌کند.
- `--stop` API/web/worker را می‌بندد و task logon را end/delete می‌کند؛ اگر پورت/worker باقی بماند exit 4 می‌دهد. `--stop` هر دو worker paper/live را می‌بندد. توقف force-kill است (cycleها commit‌شده‌اند؛ بدون دستکاری داده). داده/بکاپ پاک نمی‌شود.
- web را با `http://127.0.0.1:4173` باز کنید؛ API `http://127.0.0.1:8000/docs` برای بررسی endpointها. `--open` همین مرورگر را با شروع لازم باز می‌کند.

## Task Scheduler / خودکارسازی

- نام task: `AI Smart MT5 Stack`؛ action: `powershell ... runtime_control.ps1 -Action StartAll` (الان `StartAll` در ValidateSet و switch پشتیبانی می‌شود)؛ trigger logon؛ restart ۳ هر ۱ دقیقه.
- ثبت بدون elevation ممکن نیست؛ در shell elevated یا `schtasks /Create` انجام شود. `--install`/`--register` بدون elevation exit 5 می‌دهد (install/install-only موفق بود، ثبت ناموفق)؛ `--stop` task را end/delete می‌کند. 5.1/5.3/5.5/5.6 ops/persistence/docs انجام/مستند شده؛ reboot/elevated/offsite/encryption/production restore/app rollback gap.
- reboot واقعی/ثبت elevated ثبت نشده است؛ حداقل `--start/--stop/--status/--open`/duplicate worker/پورت/5.1/5.3/5.5/5.6 تست شده.

## رازها/بکاپ/محدودیت‌ها

- `.env` در `.gitignore` است؛ رمز/کلید در bat/log/فرانت نباشد. اگر رزویی در تاریخچه/لاگ رد شد، rotate کنید.
- بکاپ/restore PostgreSQL staging پیاده شده (T4.1): `pg_dump` custom + manifest/SHA/retention + restore staging/validation؛ production 403، non-Postgres 422؛ `scripts/manual_backup_restore_check.py` برای درس واقعی؛ 35/35 جدول/کلیدها؛ restore production/offsite/encryption خارج از scope؛ هیچ restore production انجام نشده. 5.3/5.5/5.6 ops/persistence/docs انجام/مستند شده؛ offsite/encryption/production restore/app rollback gap. آخرین بکاپ قبل از پاکسازی یک ردیف تست `/ready` 503 در `api_errors` را داشت؛ بعداً در DB واقعی 0 شد؛ اگر بکاپ تمیز لازم است، جدید بساز.
- Worker paper/ worker live/manual sender: paper worker paper است؛ live execution/manual sender/approval/resolution/shadow کد/تست دارند؛ هیچ سفارش دمویی/لایو ارسال نشده. `MT5Live` order_check/order_send/close (با DEAL/position چون build order_close ندارد) دارد؛ close/flat واقعی integration/دستی باقی است. MT5 sync اختیاری است؛ اگر پنجرهٔ اخیر MT5 H1 شکاف داشته باشد، worker از دادهٔ DB جلو می‌رود و `sync_failed` در لاگ/خلاصه می‌بیند.
- integration واقعی MT5/Postgres و restore production تاکنون ثبت نشده؛ E2E مرورگر: build/test 12/12 و route walk 11 route به `/login` gate بدون 500/blank؛ مسیرهای احراز هویت‌شده/full reload/فرم/login-logout با vault login بسته‌اند (credentials). skip/fail با دلیل، نه سبز جعلی.
- cooperative shutdown: `--stop` writes runtime/shutdown.flag and the worker exits after the current committed cycle (`sleep_until_stop` 1s ticks); API/web are stopped after the worker. New-code `--stop` was graceful with no force fallback; old processes started before the code change needed the force fallback once. reboot/elevated not registered.
- launcher: `--install --no-register` via bat exit 0، `--install` default/register بدون elevation exit 5 (install موفق، ثبت ناموفق)، `--check`/`--status`/`--start`/`--stop`/`--open` تست شدند؛ `--check` stopped/running exit 0 (terminal missing WARN) و status 3 وقتی stopped؛ owner/child/duplicate root/second `--once`/migration 0021/0022 با backup/restore staging 35/35 تست شدند؛ graceful stop/start با کد جدید و `--check` exit 0 تایید شد؛ 5.1/5.3/5.5/5.6 ops/persistence/docs انجام/مستند شده؛ reboot/elevated registration ثبت نشده؛ offsite/encryption/production restore/app rollback gap.

## اولین اجرا

1. `run AI Smart MT5.bat --install --no-register` (exit 0) یا `--install` elevated (exit 0 با task؛ بدون elevation exit 5).
2. `run AI Smart MT5.bat --check` → exit 0 (WARNها؛ FAIL 2).
3. `run AI Smart MT5.bat --open` (start if needed + browser) یا `--start` → API/worker/web ready.
4. در مرورگر `http://127.0.0.1:4173`، ورود و بررسی overview/strategies/positions/orders.
5. `run AI Smart MT5.bat --status` (0 همه در حال اجرا/3 نه) و `--stop` برای بسته‌سازی.

برای backup/restore staging و پایش/هشدار به `docs/runbook.md` و فازهای T4.1/T4.2 پلن مراجعه کنید؛ restore production/offsite/encryption و E2E احراز هویت‌شده همچنان محدود/در انتظار است.