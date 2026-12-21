# Lesson: tick-based data repair — watermark window and broker grid anchor

- date: 2026-12-21
- task: XRPUSD_l/XRP data repair; `data_repair` service, CLI, and paper-runtime maintenance
- outcome: success
- evidence: `scripts/repair_data_gaps.py --lookback-days 30` → XRPUSD_l H1/M15/M30/M5/H4 filled 5/27/10/99/13 bars from ticks and ok (last_utc 2026-12-21T23:30/23:35+03:30); BTCUSD_l H1/H4/M5 filled 7/1/125 and ok; XAUUSD_l H1/W1 ok; XAUUSD_l M5/H4 still error (625/12 bars) because ticks/lower TFs do not cover the gap; full backend suite exit 0 with 8 repair tests, ruff/compile/web 24/24/alembic 0024/checker OK; dashboard `/api/data/status` shows XRP/BTC all ok/fresh and XAU M5/H4 error with exact gaps; commit `e4b79df`.
- root_cause: `window_start_for` used `min(last-period, lookback limit)`, starting the repair seven days early and rejecting the whole gap; tick bars were floored from the Unix epoch instead of the broker's :30 server grid, so repaired bars landed on the wrong boundary; XAU M5/H4 exceed tick/lower-TF coverage (daily 03:30–04:30 server hole plus the M5/H4 outage), so fail-closed holds the watermark.
- lesson: use `max(last-period, lookback limit)` for the repair window; bucket ticks relative to an existing bar anchor on the broker grid; fill covered ranges and report the exact uncovered bars; never advance the watermark over >1 missing bar; XAU M5/H4 need broker data or manual gap acceptance, not UI masking.
- action: applied (code/tests/CLI/runtime maintenance; launcher starts the paper worker with `--sync`); XAU M5/H4 pending broker data/manual gap acceptance.
- status: applied
- review: dashboard API verified; full suite/ruff/compile/web/alembic/checker green; XAU M5/H4 unresolved by broker data; no live/production changes.