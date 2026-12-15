# Lesson: kill switch and unknown-order reconciliation (P7-T6)

- date: 2026-12-14
- task: P7-T6 — independent kill switch and broker reconciliation
- outcome: success
- evidence: `pytest backend/tests/test_execution_reconcile.py -q` -> 4 passed؛ full suite -> 165 passed؛ commit `TBD`.
- root_cause: not_applicable
- lesson: an unknown order must not be retried: mark it unknown, persist the reconciliation, and block retries for that symbol/strategy until resolved. Bind broker ticket/deal on both order and trade when a later fill arrives. Keep the kill switch in its own DB row and check it on the live order path before approval lookup so it is independent of mode/approval. Never double-close: short-circuit `already_closed`. SQLite returns naive datetimes and a missing `execution/__init__.py` makes type resolution unhappy — add the package init.
- action: P7-T7 (end-to-end paper cycle). No live trading; reconciliation is not an execution path.
- status: applied
- review: self/2026-12-14

## جزئیات

- چه اتفاق افتاد: migration 0015 (kill_switch_state/order_reconciliations/ستهای ticket-deal) + models/reconciliation.py + execution/reconcile.py (set/kill switch، reconcile_order، assert_reconciliation_allowed) + بررسی kill switch در execute_live_order با audit + test_execution_reconcile.py (۴ تست) + ساخت execution/__init__.py + اصلاح variable unused.
- چرا: پلن P7-T6 خواست سوئیچ مستقل، همترازی unknown/fill و منع retry کور.
- بررسی نشده/ناتیفای: adapter واقعی positions_get/orders_get/history_deals_get و همترازی Postgres/MT5 (integration not verified). بعدی/ناتیفای.
- commit: `TBD`.