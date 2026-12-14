# AGENTS.md

این فایل برای هر اجنت/نویسنده کدی که در این پروژه کار میکند مبنای کوتاه است. سند کامل: `docs/scaling-and-agents.md`.

## پیش از کار

- برنامهٔ `.hermes/plans/2026-12-14_033148-mt5-smart-trading-plan.md` و سند `docs/scaling-and-agents.md` را بخوان.
- baseline بگیر: `git status --short`، تست/build قبلی، شکستهای پیشین. اگر درخت قرمز است، جدا کن.
- کار را با کارت task (هدف/دامنه/معیار پذیرش/تست/ریسک/gate) شروع کن.

## غیرقابل مذاکره

- پیشفرض **paper-only**؛ ترید زنده فقط با تأیید صریح/حساب/سیاست/مود/کلسوچ و روی مسیر سفارش، نه فقط API.
- تأیید زنده، سوئیچ کشتار و تأیید هر سفارش سه گیت مستقلاند؛ هیچکدام برای تست حذف/ساده نشود.
- بکتست/تست/integration واقعی را سبز جعلی نکن؛ skip/ناتیفای با دلیل و بدون دور زدن gate.
- راز/کد امنیتی/اطلاعات کارت در repo/لاگ/فرانت نباشد.
- داده/بکاپ/لاگ/دسترسی بدون بکاپ/تأیید دستکاری/حذف نشود.
- اجنت merge/deploy/استقرار زنده/تغییر مالی-ریسک را انجام نمیدهد؛ در gate انسانی توقف میکند.

## اسکیلها و اجنتها

- اسکیلها: `project-evolution-loop` (یادگیری/ترویج/checker)، `project-file-organization` (سازماندهی فایل)، `mt5-data-ingest`، `mt5-strategy-backtest`، `mt5-ml-provenance`، `mt5-risk-execution`، `mt5-dashboard-i18n`، `mt5-backup-ops-logs`.
- کارتهای اجنت: `orchestrator`، `implementer`، `verifier`، `security-risk-reviewer`، `mt5-domain`، `dashboard-ops`، `learner`.
- قبل از task: کارت task + اسکیل/کارت مرتبط + آخرین lessonهای مرتبط.
- بعد از task: lesson در `.hermes/learning` با evidence/action؛ بعد از فاز: مرور/ترویج/retire؛ `python scripts/check_hermes_project.py`.
- یادگیری = اقدام؛ یک‌بارمصرف فقط log/none+دلیل. gate/تست/امنیت/ریسک را برای یادگیری ضعیف/حذف نکن.
- نقشه/جزئیات: `docs/agent-ecosystem.md`؛ چرخه: `.hermes/skills/project-evolution-loop/SKILL.md`.

## کد و فایلها

- TDD برای رفتار: تست اول، کمترین تغییر، suite/build کامل.
- هر فایل یک خانه/مالک/نام؛ مهارت `.hermes/skills/project-file-organization/SKILL.md` را برای دستهبندی/جابهجایی/سازماندهی در پایان task/فاز/پروژه اجرا کن.
- commit فقط فایلهای task؛ تغییرات بیرونی جدا/گزارش. فایل تولیدی/داده/بکاپ/راز commit نشود.
- اگر move/تغییر ساختار: مرجعها را بهروز کن، suite/build کامل، در صورت شکست revert.
- پاسخ/شواهد به کاربر به فارسی؛ command → output برای ادعا.

## پایان کار

- تست/build کامل، وضعیت فایلها/commit، مستندات/runbook اگر تغییر کرده، و گزارش کوتاه: چه تغییر کرد، شاهد چه بود، چه چیزی ناتیفای/ریسک باقی است.