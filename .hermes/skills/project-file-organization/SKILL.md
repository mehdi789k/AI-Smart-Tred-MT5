---
name: project-file-organization
description: ساختن و مرتبسازی فایلهای پروژه در هر مرحله کدنویسی.
version: 0.1.0
author: Mehdi Karimiyan, Hermes Agent
license: MIT
platforms: [windows]
metadata:
  hermes:
    tags: [project-organization, files, structure, hygiene, mt5]
---

# سازماندهی فایلهای پروژه

## When to Use

- هر بار که فایل جدید ساخته، تغییر نام، جابهجا، بازنویسی یا حذف میشود.
- پایان هر task، پایان هر فاز، و پایان پروژه.
- قبل از commit و قبل از تحویل، مطمئن شو درخت و مرجعها مرتباند.

**Don't use for:** تغییر نام متغیر/تابع، بازنویسی منطق یا کدنویسی؛ برای آنها `simplify-code`/بازبینی کد مناسبتر است. این مهارت فقط ساختار/مکان/مرجع فایلها را مدیریت میکند.

## اصل

هر فایل یک خانه، یک مالک، یک نام. اگر فایل نمیداند کجاست، یا جای اشتباه است یا نقشش مبهم است. سازماندهی یعنی **کاویدن و کنترل کردن**، نه جابهجایی سراسری یا حذف فایل برای تمیزی.

## درخت مرجع این پروژه

```
project/
  backend/
    app/
      main.py
      core/            # config, db, logging, timeutil, security
      models/          # SQLAlchemy entities
      schemas/         # Pydantic request/response
      adapters/        # MT5 real/fake/protocol
      services/
        ingest.py, whitelist.py, scoring.py, backup.py, scheduler.py
        strategies/    # base/registry/builtin + custom
        backtest/      # engine, costs, metrics, export
        optimizer/
        ml/            # features, labels, split, train, predict, artifacts
        risk/
        execution/     # orders, paper, reconcile
      api/
        routes/        # symbols, strategies, backtests, ml, risk, trades, logs, backups, settings
    workers/
    tests/
    migrations/
      versions/        # Alembic: new revision only, never edit applied ones
    pyproject.toml
    .env.example
    .gitignore
  web/
    src/
      pages/
      components/
      lib/
      i18n/
  docs/
    adr/
    runbook.md
    architecture.md
    scaling-and-agents.md
  scripts/             # optional: utility/repair scripts; one-off stays out of git
  .hermes/
    plans/             # task/program plans
    skills/
      project-file-organization/SKILL.md   # this skill
  data/                # runtime data: ignored, never commit
  backups/             # runtime/backups: ignored, policy + explicit approval
  logs/                # runtime logs: ignored
  .venv/ node_modules/ __pycache__/ .pytest_cache/ dist/ build/  # ignored
```

نامها نمونهاند؛ مهم این است که هر مفهوم یک مالک و یک خانه داشته باشد. اگر درخت واقعی با این مرجع تفاوت داشت، مرجع واقعی را مبنا بگیر و این سند را هم بهروز کن.

## دستهبندی فایلها

| دسته | نمونهها | جا | commit؟ |
|---|---|---|---|
| کد/تنظیمات | `backend/app/**`, `web/src/**`, `pyproject.toml`, `alembic.ini`, `.env.example` | مسیر مالک (لایه/دامنه) | بله |
| تست | `backend/tests/**`, `web` tests/smoke | نزدیک حوزه یا `tests/`؛ بدون import ناشناس | بله |
| مهاجرت | `backend/migrations/versions/*` | فقط نسخهٔ جدید؛ ویرایش نسخهٔ اعمالشده ممنوع | بله |
| مستند | `docs/**`, `.hermes/plans/**` | `docs/adr` برای تصمیم، `runbook` برای عملیات، `plans` برای برنامه | بله |
| مهارت/اجنت | `.hermes/skills/<name>/SKILL.md` | پوشهٔ مخصوص مهارت | بله |
| اسکریپت | `scripts/<name>.py` | ابزار تکراری/تعمیر؛ مونوسازی/موقت نه commit | بله/خیر |
| build/تولیدشده | `dist/`, `build/`, `node_modules/`, `.vite/`, `__pycache__/`, `.pytest_cache/` | ignored | خیر |
| داده/زمان اجرا | `data/`, `backups/`, `logs/`, `*.db`, `*.sqlite` | ignored؛ بکاپ با policy و تأیید | خیر |
| راز | `.env`, credentials, keys | ignored؛ فقط `.env.example` بدون راز | خیر |
| موقت/scratch | فایل تستی/اسکریپت یکبارمصرف | بیرون repo یا `scratch/`؛ اگر جا داشت، manifest + حذف/ignore | خیر |

قاعده: اگر فایلی در git نیست ولی برای اجرای پروژه لازم است، باید `.gitignore`/documented runtime path باشد؛ نه اینکه با `git add -f` وارد شود.

## تصمیم برای فایل جدید

1. **کد است؟** در لایه/مالک موجود بگذار: `backend/app/core|models|schemas|adapters|services|api/routes` یا `web/src/{pages,components,lib,i18n}`. اگر لایه/دامنهٔ جدید لازم است، اول plan/ADR و مالکیت را مشخص کن؛ نه فایل ریشهٔ `new_module.py`.
2. **تست است؟** `backend/tests/test_<area>.py`. اگر تستها با import برادر ناشناس collected میشوند، انتقال به زیرپوشه یک refactor است (نه زیبایی): `tests/__init__.py`، `pythonpath`، بازنویسی import و suite کامل.
3. **مهاجرت است؟** `backend/migrations/versions/<rev>_<slug>.py`؛ نسخهٔ جدید. نسخهٔ اعمالشده را edit نکن.
4. **مستند است؟** `docs/<topic>.md`; تصمیم معماری → `docs/adr/`؛ عملیات/عیبیابی → `runbook.md`؛ برنامه/تسک → `.hermes/plans/`.
5. **اسکریپت است؟** `scripts/<name>.py` اگر تکراری/مفید است؛ اگر یکبارمصرف/موقت است، scratch و commit نشود.
6. **تولیدشده است؟** مسیر ignored؛ اگر مرجع شود، مسیر مرجع را حفظ و در docs/plan بهروز کن.
7. **تنظیمات است؟** کد/`.env.example` برای مقدار پیشفرض؛ راز/کد امنیتی در `.env`/secret manager و هرگز repo/لاگ/فرانت.
8. **مهارت/برنامه است؟** `.hermes/skills/<name>/SKILL.md` یا `.hermes/plans/<date>-<slug>.md`.
9. **نامشخص است؟** نپراکن؛ یک نکتهٔ کوتاه در `docs/` بساز یا از کاربر/مالک بپرس. جای میانگین/تنها نساز.

## روال هر task

**قبل از نوشتن:**

- پلن/ADR/README و فایلهای مرتبط را بخوان؛ baseline بگیر: `git status --short`، تعداد تست/build، شکستهای پیشین. اگر درخت قرمز است، قبل از کار جدید جدا کن.
- خانهٔ هر فایل جدید را قبل از نوشتن تصمیم بگیر. اگر جابهجایی/تغییر import/collection لازم است، آن را task جدا/مستقل بگذار و اول تست/build پایه را ثبت کن.

**در طول:**

- رفتار جدید: تست اول (RED برای رفتار مورد انتظار)، سپس کمترین تغییر. برای pure move/سازماندهی، baseline + suite/build کافی است و RED/GREEN الزامی نیست.
- import/package path یکدست؛ بدون `utils/`/dumpهای مشترک؛ بدون تکرار مدل/schema؛ هر فایل یک نقش.
- اگر رفتار/command/path تغییر کرد، مستند/plan/runbook را هم بهروز کن.

**پس از انجام:**

- تست focused، سپس suite کامل و build/production (و doctor/health اگر startup/استقرار تغییر کرده). subset شواهد کافی نیست.
- `git status --short`، `git diff --name-status`، `git diff --check`.
- سازماندهی: هر فایل در درخت مرجع؛ مرجعهای قدیمی (docstring/comment/print/config/test/doc/plan) بهروز؛ نبود تکرار/یتیم/مسیر مرده؛ فایل تولیدی/داده/بکاپ/لاگ/cache در git نیست.
- commit فقط فایلهای task؛ پیام رفتار/تغییر ایمنی؛ تغییرات از پیش موجود بیرون بماند و گزارش شود. force push/merge/deploy توسط اجنت ممنوع.

## پایان فاز/پروژه

**پایان فاز:**

- فهرست فایلهای tracked/ignored دستهبندی و شمارش قبل/بعد؛ اطمینان data/backup/node_modules commit نشده.
- ردیابی نیازمندیها: هر نیاز کد/تست/مستند یا «not verified» صریح داشته باشد.
- مسیر/command/readme/runbook بهروز و مسیر مرده نداشته باشد.
- suite کامل/build/lint؛ اگر startup/تعمیرات تغییر کرده، health/doctor.
- بلوک وضعیت: حالت paper/live، armed/disarmed، استراتژیهای فعال، آخرین sync، پوزیشن باز، سن بکاپ، تست/build، موانع.

**پایان پروژه:**

- inventory کامل دستهبندی؛ تکرار/یتیم/فایل مرده؛ مرجعها؛ TODO/FIXME با مالک/تصمیم؛ اسکن راز؛ `.gitignore` برای runtime؛ Alembic head/current؛ تست/backup/restore؛ مستندات/آییننامه.
- مهارت/برنامهها و نقشه ساختار بهروز؛ commit فقط taskها؛ گزارش کوتاه: چه تغییر کرد، شاهد چه بود، ریسک/ناتیفای باقی.
- اگر جایی «سبز جعلی» است (تست حذفشده، gate دور زده، integration skip بدون دلیل)، گزارش کن؛ نه اینکه پنهان شود.

## قواعد جابهجایی/تغییر نام

- برای فایل tracked از `git mv`، برای ignored از `mv`؛ فقط فایلهای هدف stage شود.
- `git diff --name-status` باید renameها را `R` نشان دهد نه `D+A`؛ حساب: قبل − حذف + افزودن = بعد.
- مرجع را قبل و بعد جستوجو کن: مسیر قدیمی در doc/README/comment/print/config/test/migration/plan/script. مسیر در print/docstring هم مرجع است.
- چیدمانهای toolchain را صاف نگه دار: MQL5 Experts/Include، Alembic `versions/`, اسکریپت ورودی. جابهجایی آنها refactor ابزار است، نه زیبایی؛ compile/test.
- تستها: اگر import برادر ناشناس دارند، صاف بمانند؛ زیرپوشه فقط با `__init__.py`، `pythonpath`/pytest config، بازنویسی import و suite کامل (refactor بستهٔ تست).
- داده/بکاپ/لاگ/دستگاه اجرا را بدون بکاپ/تأیید جابهجا/حذف نکن. scratch را آرشیو کن و manifest بنویس. فایل ignored commit نشود؛ `git add -f` ممنوع.
- اگر تغییر رفتار میدهد، «سازماندهی» نیست؛ task جدا با تست. move که collection/import/startup را عوض کند، refactor مستقل با suite کامل؛ در صورت شکست revert کن.

## تلههای رایج

- `utils/`/`common/` به دفترچهٔ زباله تبدیل نشود؛ هر تابع مالک/دامنه داشته باشد.
- مدل/schema/سرویس تکراری ساخته نشود؛ قبل از ساخت، جستوجو کن.
- فایل تولیدشده/node_modules/data/backups/.env در commit نشود.
- مسیرهای قدیمی در docs/plan/print/docstring باقی نماند.
- تست را برای سبز کردن حذف نکن؛ اگر رفتار باگ بود، تست با invariant جدید بهروز و دلیل گفته شود.
- بازآرایی بدون baseline/suite، یا با تغییر رفتار، «تidy» نامیده نشود.
- `git add -A` با بازی/داده/راز؛ فقط فایلهای task.
- بازآرایی زیاد در یک commit؛ گروه منطقی/کمریسک.

## Quick Reference

- `terminal`: `git status --short`، `git diff --name-status`، `git diff --check`، suite/build کامل (با python/virtualenv درست پروژه).
- `search_files`: جستوجوی مسیر قدیمی/مرجع در tracked و working tree (شامل docs/tests/scripts/configs).
- `read_file`/`write_file`/`patch`: ویرایش هدفمند؛ patch با بلوک کامل/indentation درست.
- بعد از هر تغییر: suite/build و status/diff؛ commit بعد از سبز بودن و فقط فایلهای task.
- اگر repo هنوز git نیست (P0-T1)، baseline/file inventory جای git status را بگیر؛ بعد از `git init` قواعد git اعمال شود.

## Verification

- پس از هر تغییر فایل: status/diff بدون تغییر بیرونی، مرجعها بهروز، suite/build سبز (یا شکست/ناتیفای با دلیل).
- پایان task: همهٔ چکلیستهای این مهارت بله.
- پایان فاز/پروژه: inventory کامل + گزارش سازماندهی (چند فایل/دسته، چه جابهجایی، چه commit، چه ناتیفای).
- اگر move/تغییر ساختار: suite/build کامل و رستور/ریتست در صورت لزوم؛ در غیر این صورت revert.