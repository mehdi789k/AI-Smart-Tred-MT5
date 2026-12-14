---
name: mt5-strategy-backtest
description: بکتست، بهینهسازی و امتیازدهی استراتژیها بدون look-ahead.
version: 0.1.0
author: Mehdi Karimiyan, Hermes Agent
license: MIT
platforms: [windows]
metadata:
  hermes:
    tags: [mt5, backtest, strategy, optimizer, metrics]
---

# استراتژی، بکتست و امتیازدهی

## When to Use

- فاز P2/P3/P6: registry استراتژی، موتور بکتست، هزینه/contract size، متریک، export/delete، optimizer walk-forward، اعمال پارامتر، امتیازدهی.
- هر تغییر سیاست خروج/ریسک/هزینه/پارامتر/وزن امتیاز.
- **Not for:** ML (اسکل `mt5-ml-provenance`)، ریسک/اجرا زنده (اسکیل `mt5-risk-execution`)، داشبورد (اسکیل `mt5-dashboard-i18n`).

## Prerequisites / Read First

- پلن/ADR، `BaseStrategy`/registry/facade، مدل `strategies`/`strategy_versions`/`backtests`/`backtest_trades`/`optimization_runs`، تستهای بکتست.
- Fake داده/DB موقت؛ integration live نباید suite عادی را خراب کند.
- Baseline تست/build و شکستهای پیشین.

## Procedure

1. **Registry/base:** `default_params/validate_params/warmup_bars/generate_signals`؛ استراتژی symbol-agnostic (بدون قیمت/نماد/ثابت دستگاه). خروجی side/entry/stop/tp یا params؛ کلیدهای خروج (`stop_loss_atr`, `take_profit_atr`, `max_hold_bars`, `allow_short`) در facade/exit policy، نه defaults خطرناک کلاس. نوع ناشناس 422.
2. **بدون look-ahead:** کندلها بر اساس `utc_time`؛ سیگنال در پایان کندل بستهٔ `t`؛ پر شدن در بازگشایی `t+1` (یا فرض صریح). هیچ دسترسی به آینده در سیگنال. تست: کندل `t` سیگنال، `t+1` open فاصلهٔ معنادار؛ ورودی باید open بعدی باشد. سیگنال صفر = بدون معامله، نه فروپاشی/متریک جعلی.
3. **هزینه/حجم:** spread/commission/swap/slippage با تنظیمات نماد/اجرای بکتست. `contract_size` در پول و مخرج R؛ با `contract_size=100` و فاصلهٔ استاپ معلوم، سود/زیان ۱۰۰ برابر؛ `contract_size=1` ۱۰۰ برابر تفاوت. هزینه از سود کم شود. اگر SL/TP در یک کندل هر دو برخورد، سناریوی بدتر.
4. **متریک:** net profit، expectancy R، PF، win rate، max DD، Sharpe/Sortino با فرض، n، cost sensitivity. تقسیم بر صفر/نمونهٔ ناکافی خطای صریح/penalty. R با contract_size/volume. خروجی برای امتیاز.
5. **Export/حذف:** CSV معاملات (زمان/جهت/حجم/قیمت/سود/R) و JSON متریک/منحنی/assumptions؛ حذف تجمیع معاملات/فایل/audit؛ id ناموجود 404.
6. **بهینهسازی:** شبکه از `optimization_grid` استراتژی؛ walk-forward/purged/embargo؛ حذف ترکیب مسلط/سقف زمان؛ غربال/top-K کامل؛ معیار انتخاب صریح (expectancy OOS با ن/پنجره)؛ بدون جستوجوی زیاد روی OOS. اگر هیچ معتبری نبود، شکست صریح، نه برچسب جعلی.
7. **اعمال:** payload کامل/نسخهٔ جدید؛ حفظ `risk_percent`/weekdays/contract_size/کلیدهای خروج؛ اگر سیاست خروج/ریسک تغییر کرده، تأیید/هشدار و نسخه؛ `enabled` live نیست. partial update نباید فیلدهای حذفشده را override کند.
8. **امتیاز:** وزنها جمع ۱؛ نمونهٔ ناکافی penalty/رد؛ مقیاسها stable؛ تفکیک score استراتژی/ML؛ snapshot غیرقابل تغییر؛ تغییر وزن snapshot قبلی را عوض نکند.

## Invariants

- لیست سیگنال خالی نباید به SMA/استراتژی پیشفرض سقوط کند؛ `assumptions.signal_source`/`external_signals` ثبت شود.
- هیچ سیگنال/ویژگی/بهینهسازی به دادهٔ آینده نگاه نکند.
- `contract_size` در محاسبهٔ پول/R بخشی از محاسبه است، نه برچسب.
- تغییر ریسک/خروج بدون تأیید/نسخه اعمال نشود؛ live بدون approval/gate ممکن نیست.
- ML فیلتر است نه جانشین ریسک؛ برای ترویج ML شواهد OOS لازم است.
- امتیاز استراتژی و ML تفکیک شده؛ ML خنثی نباید score استراتژی را تغییر دهد (مگر وزن صریح).

## Verification

- تستهای مورد انتظار: no-lookahead، costs/contract size، metrics edge cases، registry/scale invariance، optimizer/walk-forward، apply preserves risk، scoring weights/separation.
- `pytest backend/tests/test_backtest_no_lookahead.py backend/tests/test_backtest_costs.py backend/tests/test_backtest_metrics.py backend/tests/test_optimizer.py backend/tests/test_apply_params.py backend/tests/test_scoring.py -q` (نامها مطابق پروژه).
- شاهد command→output؛ اگر integration live نشد، skip با دلیل. تغییر ساختار/import: suite/build کامل و revert در صورت شکست.
- گزارش: تغییر، تست، OOS/شواهد، ناتیفای.