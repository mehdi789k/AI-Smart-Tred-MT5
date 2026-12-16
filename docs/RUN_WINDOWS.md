# راهاندازی ویندوز / فایل اجرایی

این سند برای میزبان ویندوزی ۱۱ استفاده میشود. پیشفرض **paper-only** است؛ کد سفارش زنده (`order_send`) در این نسخه وجود ندارد. هیچ رسویی/رمزی در bat/گیت/لاگ نوشته نمیشود.

## فایل اجرایی

`run AI Smart MT5.bat` در ریشهٔ مخزن است. منوی تعاملی:

1) نصب/آپدیت
2) بررسی/عیب‌یابی
3) راه‌اندازی API + worker paper + web preview
4) توقف کامل
5) راهنما
0) خروج

flags غیرتعاملی:

```bat
run AI Smart MT5.bat --install
run AI Smart MT5.bat --check
run AI Smart MT5.bat --start
run AI Smart MT5.bat --stop
run AI Smart MT5.bat --guide
run AI Smart MT5.bat --help
```

exit codes: `0` موفق، `2` پیش‌نیاز/مشکل check، `3` شروع ناموفق، `4` توقف ناموفق. لاگ: `logs/bat.log` و `logs/runtime.log`؛ خروجی سرویس‌ها در `logs/api.out/.err`، `logs/worker.out/.err`، `logs/web.out/.err`.

## نصب/آپدیت (`--install`)

- بررسی Python 3.13/3.14، Node/npm، PostgreSQL روی `localhost:5432`، ترمینال MT5 (`terminal64`)، venv، `web/dist`.
- `.venv` را می‌سازد (اگر نبود)، `pip install -e ".[dev,mt5]"`، `npm install`، `npm run build`، `alembic upgrade head`.
- اگر `.env` نبود، از `.env.example` کپی می‌کند و **overwrite نمی‌کند**؛ مقادیر `DATABASE_URL`/MT5 را در `.env` (git-ignored) پر کنید. رمزها را از vault/مدیریت رمز وارد کنید، نه در bat/گیت.
- ثبت Task Scheduler برای راه‌اندازی در logon با restart on failure (۳ بار) تلاش می‌شود. اگر شل غیرمجاز باشد، پیام `Access is denied` می‌دهد و install با exit 0 تمام می‌شود؛ برای خودکارسازی، `run AI Smart MT5.bat --install` را از PowerShell/CMD elevated اجرا کنید یا با `schtasks` دستی ثبت کنید. بدون elevation، `--start` دستی کافی است.
- اجرای دوم idempotent است؛ migration فعلی head است و داده/بکاپ را تغییر نمی‌دهد.

## بررسی (`--check`)

- venv/Python، Node/npm، پورت PostgreSQL، ترمینال MT5، `alembic current` باید head باشد، `web/dist`، API `/ready`، web preview 4173، worker.
- سرویس‌های در حال اجرا یا نبودن‌ها `[OK]/[WARN]` می‌شوند؛ فقط نبود پیش‌نیاز/مigrations/dist/DB/ready `FAIL` و exit 2 می‌دهد.
- check فقط خواندنی/تجدید‌تلاش است؛ داده/بکاپ/سرویس را حذف/تغییر نمی‌دهد.

## شروع/توقف (`--start` / `--stop`)

- `--start` اول API را روی `127.0.0.1:8000` بالا می‌آورد و `/ready` صبر می‌کند؛ بعد worker paper loop (`python -m workers.runtime --interval 60`) و web preview روی `4173`؛ double-start/پورت تکراری رد می‌شود و تکراری worker پاک می‌شود. worker با قفل DB یک-cycle-هم‌زمان دارد.
- `--stop` API/web/worker را می‌بندد و task logon را end/delete می‌کند؛ اگر پورت/worker باقی بماند exit 4 می‌دهد. توقف force-kill است (cycleها commit‌شده‌اند؛ بدون دستکاری داده). داده/بکاپ پاک نمی‌شود.
- web را با `http://127.0.0.1:4173` باز کنید؛ API `http://127.0.0.1:8000/docs` برای بررسی endpointها.

## Task Scheduler / خودکارسازی

- نام task: `AI Smart MT5 Stack`؛ action: `powershell ... runtime_control.ps1 -Action StartAll`؛ trigger logon؛ restart ۳ هر ۱ دقیقه.
- ثبت بدون elevation ممکن نیست؛ در shell elevated یا `schtasks /Create` انجام شود. `--stop` task را end/delete می‌کند.
- اگر reboot ممکن نیست، حداقل `--start/--stop` و duplicate trigger را تست کرده‌ایم؛ reboot واقعی ثبت نشده است.

## رازها/بکاپ/محدودیت‌ها

- `.env` در `.gitignore` است؛ رمز/کلید در bat/log/فرانت نباشد. اگر رزویی در تاریخچه/لاگ رد شد، rotate کنید.
- بکاپ/restore PostgreSQL staging پیاده شده (T4.1): `pg_dump` custom + manifest/SHA/retention + restore staging/validation؛ production 403، non-Postgres 422؛ `scripts/manual_backup_restore_check.py` برای درس واقعی؛ restore production/offsite/encryption خارج از scope؛ هیچ restore production انجام نشده. آخرین بکاپ قبل از پاکسازی یک ردیف تست `/ready` 503 در `api_errors` را داشت؛ بعداً در DB واقعی 0 شد؛ اگر بکاپ تمیز لازم است، جدید بساز.
- Worker paper-only است؛ بدون adapter سفارش زنده، live order ممکن نیست. MT5 sync اختیاری است؛ اگر پنجرهٔ اخیر MT5 H1 شکاف داشته باشد، worker از دادهٔ DB جلو می‌رود و `sync_failed` در لاگ/خلاصه می‌بیند.
- integration واقعی MT5/Postgres و restore production تاکنون ثبت نشده؛ E2E مرورگر: build/test 12/12 و route walk 11 route به `/login` gate بدون 500/blank؛ مسیرهای احراز هویت‌شده/full reload/فرم/login-logout با vault login بسته‌اند (credentials). skip/fail با دلیل، نه سبز جعلی.
- stop force-kill است؛ graceful shutdown کامل worker/API/web ثبت نشده. cycleها commit‌شده‌اند، پس انتشار دادهٔ نیمه‌کاره در cycle معمولی رخ نمی‌دهد.

## اولین اجرا

1. `run AI Smart MT5.bat --install` (برای task registration elevated؛ وگرنه `--start`).
2. `run AI Smart MT5.bat --check` → exit 0.
3. `run AI Smart MT5.bat --start` → API/worker/web ready.
4. در مرورگر `http://127.0.0.1:4173`، ورود و بررسی overview/strategies/positions/orders.
5. `run AI Smart MT5.bat --stop` بسته‌سازی را تأیید کنید.

برای backup/restore و پایش/هشدار به `docs/runbook.md` و فازهای T4.1/T4.2 پلن مراجعه کنید (در این مرحله pending).