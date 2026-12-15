# Lesson: گیت اجرا با approval زنده و kill switch (P4-T2)

- date: 2026-12-14
- task: P4-T2 — execution gate with approval binding, kill switch, order validation
- outcome: success
- evidence: `pytest backend/tests/test_execution_gate.py -q` -> 11 passed؛ full suite -> 72 passed؛ commit `6404ffb`; paper allows, live blocks without/with mismatched approval, kill switch blocks, invalid stop/take blocks, activate/reset works.
- root_cause: not_applicable
- lesson: `KillSwitch` باید mutable باشد (`activate`/`reset`) نه frozen؛ gate اول kill switch را چک کند؛ paper را بدون approval مجاز بگذار ولی live را به account/server/approval active ببند؛ stop/take را نسبت به price چک کن؛ هشدار: policy_hash در این نسخه فقط حامل است و به object policy متصل نیست.
- action: P4-T3 (داشبورد کد/امنیت) یا P5 ML را انتخاب کن؛ no live trading.
- status: applied
- review: self/2026-12-14

## جزئیات

- چه اتفاق افتاد: `services/risk/execution_gate.py` با `Approval`، `ExecutionContext`، `KillSwitch`، `ExecutionResult`، `ExecutionGateError`، `validate_order` و `ExecutionGate.execute` ساخته شد؛ ۱۱ تست سبز شد.
- چرا: پلن P4-T2 نیاز به گیت سفارش قبل از ارسال/اجرا داشت.
- بررسی نشده/ناتیفای: API/DB/کد سفارش، broker adapter/fill/persistence، policy object؛ اینها بعدی/ناتیفای.
- commit: `6404ffb` feat: add execution gate with approval and kill switch.