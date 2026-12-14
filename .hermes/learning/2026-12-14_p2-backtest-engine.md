# Lesson: موتور بکتست بدون نگاه به آینده (P2-T1)

- date: 2026-12-14
- task: P2-T1 — engine مبتنی بر کندل با ورود بدون lookahead
- outcome: success
- evidence: `pytest backend/tests -q -m "not integration"` -> 21 passed؛ `test_backtest_no_lookahead.py` -> 3 passed؛ ورود در open کندل t+1 با 200 (نه close 100)، سیگنال صفر = بدون معامله، سیگنال آخرین کندل = بدون پرکردن آینده؛ ruff/compile pass؛ commit `8746175`.
- root_cause: not_applicable
- lesson: سیگنال در close t تصمیم میگیرد و پر شدن باید در open t+1 باشد؛ مرتب کردن کندلها باید همراه سیگنالها انجام شود؛ بستن نهایی در close آخر صریح است. هزینه/contract size و SL/TP هنوز پیوند نیافتهاند و در assumptions با «none»/1-unit اعلام شدهاند.
- action: P2-T2 را با `costs.py` و contract_size شروع کن؛ فرض خروج/ورود و هزینهها صریح بماند و متریک جعلی ساخته نشود.
- status: applied
- review: self/2026-12-14

## جزئیات

- چه اتفاق افتاد: `backend/app/services/backtest/engine.py` با `BacktestBar`/`BacktestTrade`/`BacktestResult` و `run_backtest` اضافه شد؛ تست no-lookahead سه تستی نوشته شد و سپس engine سبز شد.
- چرا: پلن P2-T1 نیازمند اثبات اینکه سیگنال close t در open t+1 پر میشود، نه close t، و سیگنال صفر/آخرین کندل بدون معامله است.
- چه چیزی بررسی نشد/ناتیفای: هزینه، contract size، SL/TP، API بکتست و ذخیرهٔ نتیجه؛ اینها در P2-T2/P2-T3/P2-T5 هستند. engine با یک واحد و بدون هزینه کار میکند و این را در `assumptions` مینویسد.
- اقدام بعدی: P2-T2 با `test_backtest_costs.py` و engine costs/contract_size؛ بعد P2-T3 registry/استراتژیها.

## Commitها

- `8746175` feat: add bar-based backtest engine with no-lookahead entry