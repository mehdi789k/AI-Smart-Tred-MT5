# Lesson: separate daily reset from total drawdown (P7-T2)

- date: 2026-12-14
- task: P7-T2 — daily/total reset, audit, rapid-reset guard
- outcome: success
- evidence: `pytest backend/tests/test_risk_reset.py -q` -> 3 passed؛ full suite -> 142 passed؛ commit `TBD`.
- root_cause: not_applicable
- lesson: keep the daily baseline and the all-time peak as independent columns; a new day or daily reset may move the daily start/peak but must never touch the total peak, or total drawdown is silently reset. Manual resets require non-empty reason/actor (Pydantic 422) and persist before/after JSON plus actor. Model JSON columns need an explicit `JSON` type with `Mapped[dict[str, Any]]`; plain `Mapped[dict]` raises MappedAnnotationError. Alembic down_revision must match the previous revision id ("0010"), not the filename ("0010_score_persistence") — verify with `test_migrations`.
- action: P7-T3 (per-symbol settings). No live trading; resets are not an execution path.
- status: applied
- review: self/2026-12-14

## جزئیات

- چه اتفاق افتاد: migration 0011 (risk_state/risk_events) + models/risk.py + services/risk/reset.py (auto/manual daily/total، هشدار/قفل سریع) + schemas/risk.py + routes `/api/risk/state|reset` + test_risk_reset.py (۳ تست) + اصلاح down_revision.
- چرا: پلن P7-T2 خواست ریزش روزانه/کل جدا، audit با actor/دلیل، و قفل ریزش مکرر.
- بررسی نشده/ناتیفای: زمانبند خودکار شبکهای (اکنون تابع با day_key صریح) و بازخورد زنده. بعدی/ناتیفای.
- commit: `TBD`.