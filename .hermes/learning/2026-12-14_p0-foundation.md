# Lesson: اجرای و اعتبارسنجی P0

- date: 2026-12-14
- task: P0-T1..T5 — بنا، محیط، health/ready، ADR MT5، architecture/runbook/traceability
- outcome: success
- evidence: `pytest backend/tests -q` → 3 passed؛ `ruff check` pass؛ `compileall` ok؛ `pip check` clean؛ build wheel ok (`ai_smart_trade_mt5-0.1.0-py3-none-any.whl`)؛ smoke uvicorn: `/health` 200، `/ready` 503 با پیشفرض DB بدون اعتبار، `/ready` 200 با SQLite موقت؛ `check_hermes_project.py` → 8 skills/7 agent cards/2 lessons OK؛ traceability 27/27 rows.
- root_cause: not_applicable
- lesson: P0 را میتوان با تست hermetic و smoke واقعی/api جدا از اتصال واقعی MT5/Postgres کامل کرد؛ عدم دسترسی به اعتبار DB/ترمینال را «not verified» ثبت کن نه سبز جعلی. ساختار/env/config/docs را جدا commit کن تا هر گام ریشهیابشده باشد.
- action: plan:update status/section 9; doc:update runbook/ADR/traceability; code:none; next:P1 with TDD/commits.
- status: applied
- review: self/2026-12-14

## جزئیات

- چه اتفاق افتاد: ساختار/git/env/config/health/ADR/architecture/runbook/traceability ساخته و commit شد؛ P0-T1..T5 بسته شد.
- چرا: پلن P0 به بنیان/قرارداد/مستندات نیاز داشت و integration واقعی را عمداً به بعد/شرطی موکور کرد.
- چه چیزی بررسی نشد/ناتیفای: Postgres credentials/DB creation، real MT5 `initialize()`/orders، live trading، web build (no web code)، Docker daemon.
- اقدام بعدی: P1-T1..T7 با TDD/commit؛ ابتدا schema/migration و FakeMT5، سپس integration جدا.

## Commitها

- `f3017a1` chore: bootstrap repository layout
- `33367f0` chore: add Hermes learning/agent ecosystem and planning docs
- `831d08a` chore: add Python project metadata and dev environment
- `8039614` feat: add configuration, database session, and health checks
- `8e749ae` docs: define architecture, safety gates, MVP scope, and runbook
- `17e25b1` docs: record MT5 adapter findings and constraints