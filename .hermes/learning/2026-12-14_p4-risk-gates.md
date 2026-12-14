# Lesson: گیت‌های ریسک حساب/معامله/پوزیشن/drawdown (P4-T1)

- date: 2026-12-14
- task: P4-T1 — risk gates for account risk, trade risk, max positions, max drawdown
- outcome: success
- evidence: `pytest backend/tests/test_risk_gates.py -q` -> 6 passed؛ full suite -> 61 passed؛ commit `758ce04`; allowed within limits, blocked on each gate, zero equity returns None.
- root_cause: not_applicable
- lesson: چک‌های ریسک را pure و مستقل بنویس؛ هر گیت جداگانه باشد تا در تست و audit مشخص شود کدام شکست خورده؛ اولویت چک‌ها: account risk → trade risk → positions → drawdown (سفارشی)؛ equity صفر None برگردان تا تقسیم بر صفر پیش آید.
- action: P4-T2 را با گیت اجرا (اعتبارسنجی سفارش، approval، kill switch) شروع کن.
- status: applied
- review: self/2026-12-14

## جزئیات

- چه اتفاق افتاد: `services/risk/gates.py` با `RiskConfig`، `AccountState`، `RiskViolation` و `check_risk` ساخته شد؛ ۶ تست سبز شد.
- چرا: پلن P4-T1 نیاز به گیت‌های خطر حداکثر حساب/معامله/پوزیشن/کاهش داشت.
- بررسی نشده/ناتیفای: API/DB برای ریسک، approval زنده، kill switch؛ اینها P4-T2/بعدی.
- commit: `758ce04` feat: add risk gates with account/trade/position/drawdown limits.