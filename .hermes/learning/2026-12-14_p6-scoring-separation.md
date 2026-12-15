# Lesson: strategy/ML score separation and transparency (P6-T3)

- date: 2026-12-14
- task: P6-T3 — separate strategy/ML scores with composition transparency
- outcome: success
- evidence: `pytest backend/tests/test_scoring_separation.py -q` -> 5 passed؛ full suite -> 134 passed؛ commit `TBD`.
- root_cause: not_applicable
- lesson: never expose only the combined number — keep per-component score/weight/weighted contributions and an explicit `ml_role`. When ML is a filter or unused, zero its weights and set the total to the strategy score, with an explanation that says ML is quality, not performance. A neutral ML must not move the strategy score because strategy_score is renormalized over strategy components only; the combined total may differ, which is expected.
- action: next phase is execution/readiness (P7) or docs consolidation. No live trading; scoring is not an execution path.
- status: applied
- review: self/2026-12-14

## جزئیات

- چه اتفاق افتاد: `backend/app/services/scoring_separation.py` (ComponentContribution/SeparatedScore/separate_score با roles) + facade root `scoring_separation.py` + `test_scoring_separation.py` (۵ تست).
- چرا: پلن P6-T3 خواست تفکیک صریح score استراتژی/ML، دلیل ترکیب، و جلوگیری از خواندن score ML بهعنوان عمل مستقل.
- بررسی نشده/ناتیفای: UI/API برای نمایش تفکیک. بعدی/ناتیفای.
- commit: `TBD`.