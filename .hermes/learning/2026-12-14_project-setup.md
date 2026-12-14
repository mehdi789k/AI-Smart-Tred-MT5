# Lesson: ایجاد چرخهٔ یادگیری و اکوسیستم اسکیل/اجنت

- date: 2026-12-14
- task: P0/setup — ساخت سایتست یادگیری Hermes برای پروژه MT5
- outcome: success
- evidence: `python scripts/check_hermes_project.py` → skills: 8, agent cards: 7, lessons: 1, OK (after this lesson).
- root_cause: not_applicable
- lesson: برای پروژهٔ MT5، یک اسکیل متبدل (یادگیری/ترویج) بههمراه ۶ اسکیل دامنه و ۷ کارت اجنت، یادگیری را از «تکرار دستور» به «ثبت/ترویج قاعده» تبدیل میکند؛ چکش از frontmatter/فیلد/مرجع محافظت میکند.
- action: skill:create `project-evolution-loop` + `mt5-data-ingest` + `mt5-strategy-backtest` + `mt5-ml-provenance` + `mt5-risk-execution` + `mt5-dashboard-i18n` + `mt5-backup-ops-logs`; agent:create 7 cards; script:create `scripts/check_hermes_project.py`; doc:create `docs/agent-ecosystem.md`; update `AGENTS.md` and plan section 8.
- status: applied
- review: self/2026-12-14

## جزئیات

- چه اتفاق افتاد: ساخت سایتست/کارت اجنت/لاگ/چکش و مستندسازی اکوسیستم؛ هیچ کد/تست/commit اجرا نشد.
- چرا: پلن ۲۷ نیازمندی/۵۷ کار/۱۰ فاز را دارد و بدون نظام یادگیری، تکرار/فرض/بازبینی ضعیف تکرار میشود.
- چه چیزی بررسی نشد/ناتیفای: اجرای واقعی MT5/integration live/تست کد (کدی وجود ندارد).
- اقدام بعدی: شروع P0-T1..T5 و پس از هر task ثبت lesson؛ اجرای checker پس از هر تغییر اسکیل/lesson.