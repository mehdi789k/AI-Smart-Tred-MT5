---
name: mt5-risk-execution
description: ریسک، اجرا، گیت زنده و همترازی سفارشها.
version: 0.1.0
author: Mehdi Karimiyan, Hermes Agent
license: MIT
platforms: [windows]
metadata:
  hermes:
    tags: [mt5, risk, execution, live-gate, reconciliation]
---

# ریسک، اجرا و گیتهای زنده

## When to Use

- فاز P7: sizing/ریسک/ریزش روزانه/کل، تنظیمات نماد، ماشین حالت paper/live، گیت تأیید زنده، kill switch، تأیید سفارش، همترازی، E2E paper.
- هر تغییر حجم/سیاست/سشن/نوع سفارش/approval/kill switch/همترازی.
- **Not for:** بکتست/ML (اسکیلهای مربوطه)؛ بکاپ/لاگ (اسکیل `mt5-backup-ops-logs`).

## Prerequisites / Read First

- پلن/ADR/security، مدل `risk_state`/`risk_events`/`trades`/`broker_sync`/`decisions`، تنظیمات نماد، FakeMT5/integration demo.
- Baseline تست/build و شکستهای پیشین. تستهای live/integration فقط با شرایط صریح/دمو؛ suite عادی به live وصل نشود.

## Procedure

1. **سایز ریسک:** equity/peak/daily/total DD، سقف روز/کل، ریسک هر معامله، حد پوزیشن/معاملهٔ چرخه. حجم با `contract_size` و `order_calc_profit/order_calc_margin`، نه تقریب. فرمول/رد با دلیل عددی: fixed lot، ریسک نقدی/درصد، سقف، equity لازم، min/max/step. تست ۱۰۰ برابر با `contract_size=1`.
2. **ریزش:** `risk_state` با day_key/equity start/pل/ DD؛ ریزش خودکار پل روز را ریست کند ولی DD کل/peak را نه. ریزش دستی daily/کل با دلیل/actor الزامی؛ قبل/بعد/actor/دلیل؛ ریزش مکرر سریع هشدار/قفل. reset = کاهش ریسک نیست.
3. **تنظیمات نماد:** حجم (fixed/risk)، break-even، نوع سفارش (market/limit/both)، سشن/روزها/ساعت (overnight)، SL/TP/max_hold/allow_short. payload کامل/merge امن؛ فیلدهای حذفشده override نشوند؛ `contract_size`/min lot از بروکر؛ سشن overnight صریح؛ `both` با timeout/فرض.
4. **اجرا:** request از سیگنال/ریسک/تنظیمات؛ `order_check` قبل از ارسال زنده؛ market/limit/both (limit با timeout بعد market، با ریسک/لاگ)؛ pending/تأیید/انصراف. paper با همان سیاست و slippage/هزینه. ماشین حالت: `intent/sent/unknown/filled/rejected/cancelled/closed`. `max_trades_per_cycle` واقعیتها/تلاشها را شمارش کند (تصمیم صریح برای denials). یک پوزیشن/حداکثر یک معامله در چرخه بر اساس سیاست.
5. **گیت زنده:** approval جدا از `mode=live`؛ bind به `account_login/server/connection_id/policy_hash/approved_by/at`. تغییر معنیادار باطل میکند؛ no-op save حفظ میکند. Gate روی مسیر سفارش، نه فقط API. `assert_live_allowed`: mode live + approval حساب/سرور/سیاست + kill switch inactive + ریسک/سیاست؛ هر نبود => رد/لاگ. دو گیت مستقل: kill switch و تأیید هر سفارش. هیچ bypass مستقیم DB.
6. **همترازی:** timeout/خطای شبکه = نتیجهٔ نامعلوم، نه شکست اثباتشده. ابتدا positions/orders/history؛ fill => `filled` + ticket/deal؛ بدون fill => `unknown` + هشدار و ممنوعیت retry تا همتراز. بدون retry کور. قبلاً closed => دوباره بسته نمیشود؛ بستن broker-side قبل از time exits؛ recent unknown برای همان نماد retry را بلاک کند.
7. **E2E paper:** whitelist → sync → سیگنال → ریسک → paper order → معامله → SL/TP/time → بستن → ریسک/لاگ/داشبورد. یک پوزیشن باز/حداکثر یک معامله در چرخه؛ بدون سفارش زنده.

## Invariants

- Gate زنده روی مسیر سفارش صدا زده شود؛ gate تعریفشده و صدا زدهنشده ضعف است.
- approval برای حساب A نباید حساب B را مجاز کند؛ تغییر سیاست باطل، no-op حفظ.
- kill switch و تأیید هر سفارش مستقلاند؛ هیچکدام برای تست حذف/ساده نشود.
- timeout/unknown = reconcile/alert، نه `failed` و نه retry کور.
- paper-first؛ live فقط با تأیید انسانی/حساب/سیاست/مود/کلسوچ و گیت کامل.
- هر اجرای زنده به decision/تأیید مرجع وصل باشد; یتيم/بینقص گزارش/عین، نه حذف.

## Verification

- تستهای sizing/contract size، reset (daily vs total، reason/actor)، symbol settings full payload، paper state machine، live gate (بدون approval/mismatch/policy/no-op)، kill switch/reconcile/unknown، E2E paper.
- `pytest backend/tests/test_risk_sizing.py backend/tests/test_risk_reset.py backend/tests/test_symbol_settings.py backend/tests/test_execution_paper.py backend/tests/test_live_gate.py backend/tests/test_execution_reconcile.py backend/tests/test_e2e_paper.py -q` (نامها مطابق پروژه).
- اگر gate حذف شود، تست زنده/گیت باید شکست بخواهد؛ اگر تنها راه سبز شدن حذف gate/test است، متوقف شو.
- شاهد command→output؛ integration live/demo جدا؛ تغییر ساختار/import: suite/build کامل.
- گزارش: حالت paper/live، armed/disarmed، استراتژیهای فعال، آخرین sync، پوزیشن باز، تست/gate، ناتیفای.