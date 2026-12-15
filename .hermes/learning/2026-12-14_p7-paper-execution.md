# Lesson: paper execution state machine with shared sizing/session policy (P7-T4)

- date: 2026-12-14
- task: P7-T4 — paper execution state machine
- outcome: success
- evidence: `pytest backend/tests/test_execution_paper.py -q` -> 6 passed؛ full suite -> 154 passed؛ commit `TBD`.
- root_cause: not_applicable
- lesson: validate before writing and keep the decision pure (`validate_signal`) so paper and live share one gate; persist SL/TP/max hold and contract size on the trade so exits never re-read the signal. SQLite returns naive datetimes for timezone-aware columns, so normalize both sides to naive UTC before elapsed-time math (bars_held). `max_open_positions` must be checked after validation and before fill, and the rejected attempt still gets an order row (attempts are real, denials are not counted as trades).
- action: P7-T5 (account-bound live approval gate). No live trading; paper fills are not an execution path.
- status: applied
- review: self/2026-12-14

## جزئیات

- چه اتفاق افتاد: migration 0013 (paper_orders/paper_orders trades با contract_size) + models/paper.py + execution/orders.py (Signal/OrderRequest/validate/build) + execution/paper.py (execute/close/check exits) + test_execution_paper.py (۶ تست) + اصلاح naive UTC برای bars_held.
- چرا: پلن P7-T4 خواست ماشین حالت paper با همان سیاست ریسک/سشن و ذخیرهٔ SL/TP/مدت.
- بررسی نشده/ناتیفای: `order_check` زنده، reconciliation/timeout و kill switch (P7-T5/T6) و `both` دو مرحلهای واقعی (الان limit با timeout، بعد market در پلن بعدی). بعدی/ناتیفای.
- commit: `TBD`.