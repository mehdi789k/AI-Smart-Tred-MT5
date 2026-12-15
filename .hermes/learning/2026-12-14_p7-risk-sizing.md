# Lesson: risk sizing with contract size (P7-T1)

- date: 2026-12-14
- task: P7-T1 — risk model and position sizing
- outcome: success
- evidence: `pytest backend/tests/test_risk_sizing.py -q` -> 5 passed؛ full suite -> 139 passed؛ commit `TBD`.
- root_cause: not_applicable
- lesson: size from `volume * stop_distance * contract_size` and `volume * price * contract_size * margin_rate`, never a per-lot approximation. Floor to the broker step before clamping so the min/max invariant holds, cap before computing risk so reported risk matches the accepted volume, and return numeric rejection details (computed volume, min lot, risk at min, margin required/available) instead of booleans. Prove contract-size scaling with a 100x assertion (contract 100 vs 1).
- action: P7-T2 (daily/total reset + audit). No live trading; sizing is not an execution path.
- status: applied
- review: self/2026-12-14

## جزئیات

- چه اتفاق افتاد: `backend/app/services/risk/engine.py` (size_trade: risk/فیکس/مارجین/سقف/notional/رد با جزئیات) + `test_risk_sizing.py` (۵ تست) + اصلاح انتظار مارجین پیشفرض صفر و افزودن notional.
- چرا: پلن P7-T1 خواست سایز ریسک با contract size و رد صریح/عددی.
- بررسی نشده/ناتیفای: order_check زنده، شمارندهٔ پوزیشن/چرخه، DD روز/کل در این ماژول (P7-T2). بعدی/ناتیفای.
- commit: `TBD`.