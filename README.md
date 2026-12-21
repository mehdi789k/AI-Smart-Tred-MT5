# AI Smart Trade MT5

پلتفرمی برای جمعآوری دادهٔ انتخابی کاربر از MetaTrader 5، بکتست/بهینهسازی/یادگیری ماشین، امتیازدهی، مدیریت سرمایه و (در آینده) اجرای paper/live با کنترل ریسک و گیتهای تأیید.

**وضعیت فعلی:** بنیان + paper runtime worker (T3.5) + Windows launcher (T6) + بکاپ/restore PostgreSQL staging (T4.1) + پایش/ops (T4.2) + i18n/logs/backup/ML acceptance 1-A (logs scheduler/last_purged_at هم فعال بهعنوان manual/auto) + inventory/حسابرسی تنظیمات و viewer جامع لاگ (decisions/execution/orders، filter/pagination/read-only، redaction). اجرای زنده سفارش وجود ندارد؛ پیش‌فرض paper-only. Backend: 360 passed؛ Frontend: 27 passed (2026-12-21)؛ Alembic head `0025_settings_audit`؛ T5.1 partial/blocked by credentials (مرورگر احراز هویت‌شده/full reload/فرم/login-logout با vault login) و T5.2 با مستندسازی همین محدودیت؛ برای block وضعیت/آخرین sync/پوزیشن/بکاپ/alerts در `docs/runbook.md` ببین. live trading و restore production فعال نیست.

## شروع سریع (مقطع P0)

1. محیط Python:
   ```powershell
   py -3.14 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -U pip
   .\.venv\Scripts\python.exe -m pip install -e ".[dev]"
   ```
   اگر بستهٔ `MetaTrader5` روی 3.14 نصب نشد، Python 3.13 را نصب و محیط را روی آن بساز (باید با ترمینال MT5 ویندوز ارتباط داشته باشد).
2. نمونهٔ محیط:
   ```powershell
   Copy-Item .env.example .env
   ```
   مقادیر `DATABASE_URL`/MT5 را با محیط خودت پر کن. `.env` در git نیست.
3. Health (پس از نصب/کد):
   ```powershell
   .\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --reload
   ```
   سپس `http://127.0.0.1:8000/health` و `/ready`.
4. تستها:
   ```powershell
   .\.venv\Scripts\python.exe -m pytest backend/tests -q
   ```
5. Web (پس از نصب/کد):
   ```powershell
   npm install
   npm run dev --prefix web
   ```

> Docker در میزبان فعلی در دسترس نیست (daemon فعال نیست). PostgreSQL محلی روی `localhost:5432` در دسترس است. اگر Docker را ترجیح میدهی، daemon را روشن کن و سرویس PostgreSQL را با همان `DATABASE_URL` وصل کن.

## فایل اجرایی ویندوز

`run AI Smart MT5.bat` منوی نصب/آپدیت، بررسی/عیب‌یابی، شروع API+worker paper+web، توقف کامل، وضعیت/باز کردن وب و راهنما دارد. flags: `--install`, `--install --no-register`, `--register`, `--check`, `--start`, `--start-live`, `--status`, `--open`, `--stop`, `--guide`, `--help`. exit codes: 0 موفق، 2 مشکل پیش‌نیاز/check/install/update، 3 شروع/status/open کامل نیست، 4 توقف ناقص، 5 نصب کامل ولی ثبت logon نیاز به elevation دارد. برای جزئیات/exit codes/logs/Task Scheduler/محدودیت‌ها به `docs/RUN_WINDOWS.md` مراجعه کنید. `--install` به‌طور پیش‌فرض logon را ثبت می‌کند؛ در شل غیرمجاز install موفق است ولی exit 5 می‌دهد؛ برای نصب بدون ثبت از `--install --no-register` یا `--register` elevated استفاده کنید. پیش‌فرض paper-only است و live order نفرستده می‌شود. `--start-live` فقط با `PAPER_ONLY=false`، `LIVE_DEMO=true` و gate تأییدشده اجرا می‌شود و پیش از قطع paper worker، ترمینال/گیت را بررسی می‌کند؛ `--status` دقیقاً یک worker (paper یا live) را می‌بیند و با صفر یا بیش از یک worker exit 3 می‌دهد؛ `--stop` هر دو worker را می‌بندد.

## ساختار

```
backend/
  app/            # FastAPI، core/models/schemas/adapters/services/api
  workers/        # کارگران/اسکدولر
  tests/          # تستها (FakeMT5/DB موقت)
  migrations/     # Alembic
web/              # داشبورد React/TypeScript
docs/             # plan/ADR/architecture/runbook/scaling/agents
.hermes/          # plans/skills/agents/learning (sysname/هوش پروژه)
scripts/          # ابزارهای اعتبارسنجی/کار
```

## ایمنی و محدودیتها

- پیشفرض **paper-only**؛ بدون تست paper و گیت ریسک، هیچ مسیر زنده‌ای فعال نمیشود.
- بکتست/تست پیشبینی است، نه شاهد عمل زنده.
- `contract_size` بخشی از محاسبهٔ پول است؛ با خطای ۱۰۰ برابر، ریسک/سود ۱۰۰ برابر میشود.
- کد سفارشی/پایتون آزاد فقط با ایزوله/opt-in و محدودیت؛ اجرا روی هاست برنامه = دسترسی جدی.
- رازها/کد امنیتی/اطلاعات کارت در repo/لاگ/فرانت نباشد.
- MT5/server time/timezone/DST/نام نماد و پسوند بروکر باید داده/تست کنترل شود، فرض نشود.

## یادگیری و سازماندهی فایل

- بعد از هر task/شکست/فاز: lesson در `.hermes/learning` با evidence/action.
- ترویج/retire اسکیل/کارت اجنت: `.hermes/skills/project-evolution-loop/SKILL.md`.
- سازماندهی فایل: `.hermes/skills/project-file-organization/SKILL.md`.
- بررسی سازگاری: `python scripts/check_hermes_project.py`.
- نقشهٔ اسکیل/اجنت: `docs/agent-ecosystem.md`.

## مستندات

- برنامهٔ اجرایی: `.hermes/plans/2026-12-14_033148-mt5-smart-trading-plan.md`
- مقیاس/اجنت/بررسی پلن: `docs/scaling-and-agents.md`
- اکوسیستم اسکیل/اجنت/یادگیری: `docs/agent-ecosystem.md`
- ADRهای فنی: `docs/adr/`
- عملیات: `docs/runbook.md`، `docs/architecture.md`

## مجوز/دسترسی

این پروژه اولیه تککاربر/میزی است؛ احراز هویت/نقش/scope از روز اول در طرح ریشه دارد. چندکاربر/چندحساب بعدی است و نیاز به تصمیم/اجرا جدا دارد.