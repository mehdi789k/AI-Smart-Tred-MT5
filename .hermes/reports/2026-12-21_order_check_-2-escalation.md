# Escalation bundle: MT5 `order_check` returns -2 Invalid arguments

Date/time (UTC): 2026-12-21 ~22:55 (Tehran 02:25)
Status: **read-only diagnosis plus one diagnostic manual UI order/close with explicit `DEMO-LIVE`; no API/worker order.** Live worker stopped; terminal flat (0 positions/0 orders).
Purpose: get broker/terminal support to explain why `order_check` returns `None` / retcode `-2 ("Invalid arguments")` for every tested request, including a minimal market buy with no SL/TP.

## 1. Environment

- MetaTrader 5 Windows x64 build **6410** (`TerminalInfo.build`), terminal path `C:\Program Files\MetaTrader 5`.
- Terminal data path: `C:\Users\Mehdi-karimiyan\AppData\Roaming\MetaQuotes\Terminal\D0E8209F77C8CF37AD8BF550E51FF075`.
- Terminal connected: **True**; `trade_allowed=True`; `tradeapi_disabled=False`; `dlls_allowed=True`.
- Account login: **91570948**; server **LiteFinance-MT5-Demo**; company **LiteFinance Global LLC**; currency USD; leverage **200**; balance/equity/margin_free **1046.17**; margin_mode **2 (NETTING)**; trade_mode **0 (full)**; trade_allowed **True**; trade_expert **True**; fifo_close **False**.
- Symbol: **XAUUSD_l**; path `Cent\Commodities\XAUUSD_l`; trade_mode **4 (FULL)**; filling_mode **1**; order_mode **127**; trade_exemode **2**; trade_calc_mode **2**; contract size **100**; volume min/max/step **0.01/100/0.01**; tick size/point **0.01**; tick value **1.0**; trade_stops_level **0**; trade_freeze_level **0**; spread **26**; digits **2**; session start_time **0**; expiration_mode **15**.
- Tick at diagnosis: bid **3618.80**, ask **3619.06**, time `1797897539`, flags **6**.
- Terminal log highlights: build 6410 started 01:16; "auto trading is disabled" then "auto trading is enabled" 01:18; "trading has been enabled, demo account - hedging mode"; terminal stopped/restarted around 01:24/01:27; account server authorized via AWS Frankfurt, ping 93.3 ms.

## 2. Request and result

Exact vector from the rejected live order id3, using the **current ask** (3619.06; id3 had 3619.58):

- `TRADE_ACTION_DEAL`, `ORDER_TYPE_BUY`, symbol `XAUUSD_l`, volume **0.01**, price **3619.06**, SL **3602.58**, TP **3639.52**, deviation **20**, `type_filling=ORDER_FILLING_IOC (1)`, `type_time=ORDER_TIME_GTC`, expiration 0, magic **20261218**, comment `diag`, position/position_by 0.
- `mt5.order_check(...)` → `None`; `mt5.last_error()` → `(-2, 'Invalid arguments')`.

Request fields/repr are structurally correct for this build. Important detail: this build's `TradeRequest` has **17 fields**, including `stoplimit` immediately after `price` before `sl`/`tp`; the adapter's 17-field tuple is correct. A 16-field tuple is rejected by the constructor (`TypeError: TradeRequest() takes a 17-sequence (16-sequence given)`). The 17-field request is well-formed, yet `order_check` still returns `None` / `-2`.

2026-12-22 rerun with the same 17-field tuple at ask **3626.64**: no SL/TP (FOK/IOC/RETURN, deviation 0/20/100) and SL/TP (3602.58/3639.52, wider 3599/3645) all return `None` / `-2`. This confirms the API `order_check` failure is independent of SL/TP, filling, deviation, volume, symbol, and side in the tested matrix.

## 3. What was tested (all -2 unless noted)

| Test | Volume | SL/TP | Filling | Deviation | Result |
|---|---:|---|---:|---:|---|
| Exact vector | 0.01 | 3602.58/3639.52 | IOC (1) | 20 | -2 |
| No SL/TP | 0.01 | 0/0 | IOC | 20 | -2 |
| No SL/TP | 0.01 | 0/0 | FOK (0) | 20 | -2 |
| No SL/TP | 0.01 | 0/0 | RETURN (2) | 20 | -2 |
| SL/TP | 0.01 | 3602.58/3639.52 | FOK | 20 | -2 |
| SL/TP | 0.01 | 3602.58/3639.52 | RETURN | 20 | -2 |
| SL/TP wider | 0.01 | 3599.00/3645.00 | IOC | 20 | -2 |
| SL/TP | 0.01 | 3602.58/3639.52 | IOC | 0 | -2 |
| SL/TP | 0.01 | 3602.58/3639.52 | IOC | 100 | -2 |
| No SL/TP | 0.1 | 0/0 | IOC | 20 | -2 |
| No SL/TP | 1.0 | 0/0 | IOC | 20 | -2 |
| No SL/TP | 10.0 | 0/0 | IOC | 20 | -2 |
| SL/TP | 0.1 / 1.0 | 3602.58/3639.52 | IOC | 20 | -2 |
| Sell at bid | 0.01 | 0/0 | IOC | 20 | -2 |

Other symbols with the same minimal market buy/no SL/TP/current ask/IOC request:

- `EURUSD_l` → -2
- `GBPUSD_l` → -2
- `BTCUSD_l` → -2

Conclusion so far: the failure is not specific to XAUUSD_l, volume 0.01, SL/TP, price side, filling mode, or deviation. It reproduces across symbols and simple requests, pointing to the terminal/API/build/account/broker context or an `order_check` limitation/bug. No root cause has been confirmed by the broker yet.

## 4. What was actually executed

- API: only `mt5.order_check` was used for diagnosis; no API `order_send`/modify/close succeeded. The API modify/close attempts with the open position returned `-2 Invalid arguments` across position=ticket, volume 0/0.01, price 0/current, filling 0/1/2.
- Manual UI (explicit `DEMO-LIVE`, one diagnostic round): New Order `XAUUSD_l` Market Execution Buy 0.01 was filled as position **409740082** at **3622.97**, but its SL/TP were **0.0/0.0**. The terminal log shows buy order `#409740082` at 3622.97 and the later UI close order `#409741317` sell 0.01 at **3622.64**, closing that position. Final balance **1045.84** (before 1046.17), a net **-0.33** USD (spread/commission included); positions/orders are empty.
- UI sequence test (no send): with the New Order dialog open, clicking **Market Execution first** and then setting volume/SL/TP left the values in the edits (0.01 / 3602.58 / 3639.52). The earlier filled position had SL/TP zero; the order-type click may have reset them if made after the fields were set. This is a hypothesis, not proof of a clean protected send.
- Cleanup closed the old terminal window (PID 11480) accidentally; a new terminal instance (PID 3604/2360820, ZECUSD_l M5 chart, same account 91570948) is running and flat (balance 1045.84). The no-send sequence test was repeated there: Market Execution first, then volume/SL/TP, values remained, dialog closed without sending. This strengthens the order-type-reset hypothesis but is still not a protected-order proof. No new order was sent.
- No API/worker/live order was created. The one manual UI round was a diagnostic and was not protected by SL/TP. `order_check` remains `-2` for every tested API request.

## 5. Draft message to broker/terminal support

Subject: MT5 `order_check` returns -2 Invalid arguments (account 91570948, LiteFinance-MT5-Demo)

```
Hello,

I need help diagnosing a read-only MetaTrader 5 API issue. order_check returns None with retcode -2 "Invalid arguments" for a market order check, and no order is sent.

Environment:
- MetaTrader 5 Windows x64 build 6410
- Account 91570948 on LiteFinance-MT5-Demo (LiteFinance Global LLC), USD, leverage 200, margin mode NETTING (2)
- Terminal trade_allowed=True, tradeapi_disabled=False
- Account trade_allowed=True, trade_expert=True, trade_mode=0 (full)
- Symbol XAUUSD_l: trade_mode=4 (FULL), filling_mode=1, order_mode=127, trade_exemode=2, contract size 100, volume min/max/step 0.01/100/0.01, tick size 0.01, tick value 1.0, stops/freeze 0

Request:
TRADE_ACTION_DEAL, ORDER_TYPE_BUY, symbol XAUUSD_l, volume 0.01, price 3619.06, SL 3602.58, TP 3639.52, deviation 20, type_filling IOC (1), type_time GTC, magic 20261218.

The same -2 occurs with no SL/TP, with FOK/IOC/RETURN, volumes 0.01/0.1/1/10, deviations 0/20/100, wider SL/TP, sell at bid, and on EURUSD_l/GBPUSD_l/BTCUSD_l.

Please advise:
1. Is `order_check`/`order_send` supported for this account/server/build, or is the Python API order path disabled/broken?
2. Is any terminal/account setting or Market Execution/filling configuration required?
3. Is a terminal restart/build upgrade or server-side issue indicated?
4. If this is expected for this broker/build, what is the supported way to validate a pre-trade request without sending?

Additional evidence: this terminal build's `TradeRequest` has 17 fields including `stoplimit` after `price`; the request tuple is correct. A manual UI market buy/close works (buy #409740082 at 3622.97 with SL/TP 0/0, closed via UI at 3622.64), while the Python API `order_check` returns -2 for every request, including no SL/TP, and API modify/close also return -2. This suggests the API order path/build is the issue, not the request vector.

No API order was sent. One diagnostic manual UI round was executed with explicit `DEMO-LIVE`; it was not protected by SL/TP and has been closed. Terminal is flat.
```

Persian summary: مسیر API مرتبهٔ سفارش (`order_check` و modify/close) -2 میدهد، حتی بدون SL/TP؛ اما سفارش/بستن در UI موفق بود (با شکاف SL/TP). لطفاً پشتیبانی بگوید آیا API/این نسخه پشتیبانی میشود و اصلاح/رستارت لازم است یا نه؛ و مسیر تأییدشدهٔ پیش-تیکت چیست.

## 6. Next steps after response

1. If support says the Python API order path is broken/unsupported: do not use `order_check` as a preflight gate. Use a clean manual UI sequence (click Market Execution first, then set volume/SL/TP, then send) with explicit `DEMO-LIVE` for one tiny order, and verify the filled position actually carries the intended SL/TP before closing; otherwise move to a terminal/build/broker configuration support has confirmed.
2. If support confirms a fix (restart/build/config): retry `order_check` with the exact vector and the full matrix; only then run the fail-closed preflight.
3. Do not enable live/auto or repeat manual orders until SL/TP are verified on the filled position, the API `-2` path is resolved or explicitly replaced by a supported path, and the preflight/config/backup/approval gates pass. The previous manual UI diagnostic is not evidence of a protected order.
