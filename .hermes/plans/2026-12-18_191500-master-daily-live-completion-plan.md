# پلان اصلی: استفادهٔ روزانه و ترید دمو/لایو

- تاریخ: ۲۰۲۶-۱۲-۱۸
- وضعیت این فایل: فقط پلان. در این turn هیچ کد، دیتابیس، ترمینال/سفارش/commit/action ویرایشگرای انجام نشده است.
- جایگزین/مرجع: پلان `2026-12-18_033200-demo-live-adapter-approval.md` و `docs/runbook.md` (که با تاریخ ۲۰۲۶-۱۲-۱۶ و توصیف «بدون adapter سفارش زنده» قدیمی شده)؛ این پلان وضعیت فعلی/ناتمامها را بازنویسی میکند.
- ریشه: `D:/Nojom mali/robat metatreder5/AI Smart Tred MT5` (branch `main`)
- وضعیت شروع: HEAD `e20081a`، `git status` تمیز، ۶۰ فایل `backend/tests/test_*.py`، venv `.venv/Scripts/python.exe`، PostgreSQL محلی، ترمینال MT5 ویندوز/دمو.
- حساب دمو: login `91570948` / server `LiteFinance-MT5-Demo` / balance=equity≈`1046.17` USD / 0 پوزیشن-0 سفارش (بررسی read-only).
- `XAUUSD_l`: contract `100`، volume `0.01–100` با step `0.01`، filling `1 (IOC)/FOK` مجاز، stops `0`، digits `2`/point `0.01`.
- `.env` محلی: `PAPER_ONLY=false`، `LIVE_DEMO=true`، `LIVE_APPROVAL_ENABLED=true`، `LIVE_SHADOW=false`. این فقط deployment mode است؛ **approval سفارش زنده نیست**.
- `live_approvals = 0`؛ هیچ tuple سفارش/سفارش دمویی ارسال نشده. `scripts/send_live_demo.py` ۷ تست سبز دارد، ولی test واقعی ترمینال/close/flat ندارد.

## 0) Execution log (پلن)

- ۲۰۲۶-۱۲-۱۸: 1.1/1.2 انجام شد: SL/TP الزامی در `scripts/send_live_demo.py`، `side` در `ExecutionContext`/manual/live_runtime، اعتبارسنجی جهت SL/TP برای buy/sell در `execution_gate.py`، و بررسی volume min/max/step قبل از broker در `approvals.py`; تستها `test_send_live_demo_cli` (۷)، `test_execution_gate` (buy/sell)، `test_live_execution` (volume policy) سبز. Commit `8939f79`. Full non-integration/ruff/compile/checker/web 16/16 سبز.
- فاز ۲ هنوز gate انسانی است: tuple دقیق/approval/terminal owner لازم است؛ هیچ سفارش ارسال نشده. 1.3 integration real/close/flat، 1.4 dry-run با approval، 24h shadow، auto کوچک، launcher reboot/elevated، production restore/offsite/encryption و acceptance ناتمام/نامعین؛ 5.1/5.3/5.5/5.6 ops/persistence/docs انجام/مستند شده و live/auto بلاک است.
- 2026-12-18: 5.1/5.3/5.5/5.6 ops/persistence/docs انجام/مستند شد: `--install --no-register` via bat exit 0؛ `--install` default و `--register` بدون elevation exit 5 (install complete/registration pending)؛ `--start`/`--check`/`--status` exit 0؛ task registered/one owner/1 child؛ quote check اضافه شد؛ reboot/elevated ثبت نشده. backup/restore staging 35/35 (backup `20261218T163817Z-c3e67167`، sha/size؛ staging dropped)؛ launcher/check/checker 0؛ offsite/encryption/production restore و app update/rollback gap؛ live/auto بلاک. full suite/ruff/compile/checker/web 16/16 سبز.
- 2026-12-18: 5.4 broker snapshot انجام شد: `LiveBrokerSnapshot`/migration 0022/writer در `live_runtime`/read-only API/UI + stale/error/unavailable alerts (commit 389d08c). full suite/ruff/compile/checker/web 16/16 سبز؛ Alembic 0022 روی SQLite temp سبز؛ production DB/backup migration بیرون از این session انجام نشده. 5.1/5.2/5.3/5.5/5.6 و live gate/24h/auto/acceptance باقی است.
- 2026-12-18: 5.2 cooperative shutdown انجام شد: `workers/shutdown.py` flag + `sleep_until_stop`، launcher flag/wait/force fallback، `--stop` روی کد جدید بدون force fallback، `--start`، `--check` exit 0 (migration 0022/backup 0.1h/task/worker/API/web). backup/restore staging سبز (34/34) و Alembic 0022 production بعد از backup. 5.1 reboot/elevated، 5.3 production restore/offsite/encryption، 5.5/5.6 و live gate/24h/auto/close-flat/acceptance باقی.
- فازهای P0–P8 پلان قبلی/کد/تست/مستندات تقریباً کامل شده؛ ۷.۱ shadow کد/تست دارد، ۷.۲ manual sender کد/تست دارد، ۷.۳ خودکار کوچک/acceptance/close-flat/reboot/elevated/production restore/offsite/24h comparison ناتمام/نامعین است. `docs/runbook.md` ۲۰۲۶-۱۲-۱۸ بهروز شده؛ 5.1/5.2/5.3/5.4/5.5/5.6 ops/persistence/docs انجام/مستند شده؛ live/auto بلاک.

## ۱) هدف یکخطی

تکمیل پروژه برای استفادهٔ روزانه و ترید دمو/لایو با یک مالک/owner، گیت approval/connection/policy/kill/limits، rollout shadow → یک سفارش دستی → خودکار کوچک، backup/restore/لاگ/پایش و acceptance؛ بدون دستزدن به paper/حساب غیردمو، بدون حدس سفارش زنده و بدون گزارش سبز جعلی.

## ۲) زمینه/فرضها

- هدف: استفادهٔ روزانه (install/check/start/stop/status/guide، backup/restore staging، لاگ/پایش/آپدیت) و ترید دمی/لایو با سفارش market کوچک، SL/TP، باینید approval، همترازی و rollback.
- دامنه: حساب دمو `91570948`/LiteFinance-MT5-Demo؛ نه حساب لایو/سرپروری/سرمایهٔ واقعی. لایو/سرپروری در این پلان scope نیست.
- فرض: netting، market-only، حداکثر ۱ پوزیشن/نماد، حجم پیشنهادی `0.01`، سقف زیان روزانه پیشنهادی `1%`/equity، سقف کلی `10%`؛ اینها پیشنهاد اولیه هستند و با کاربر/ops تأیید شوند.
- محدودیت: no limit/pending، no hedging/چندپوزیشنی، no broad auto، no تغییر استراتژی/ML بدون acceptance جداگانه.
- کاربر تأیید گزینهٔ ۲/«live continue» را داده، اما tuple دقیق سفارش (symbol/side/volume/SL/TP/strategy/magic/request-id) را نداده؛ من برای live حدس نمیزنم.
- `.env` محلی/ignored است؛ رمزها/ارزشها را در پلان/لاگ/commit ننویس؛ فقط کلیدها/فرضها.

## ۳) معماری/رویکرد

Paper-first است: worker paper و sync داده بدون تغییر؛ live worker جدا با قفل `live-runtime` و process mutex/owner واحد؛ مسیر سفارش تنها از `execute_live_order`/`ExecutionGate` و approval باینشده (account/server/connection/policy/kill/limits) عبور میکند. rollout از shadow بدون send → یک سفارش دستی با `--send-one --confirm DEMO-LIVE` → auto کوچک فقط بعد از acceptance؛ timeout/unknown بدون retry کور، close/flat با تأیید انسانی و بدون auto-close؛ backup/restore staging قبل از هر migration/live، لاگ/پایش بدون راز، و docs/runbook همیشه با وضعیت واقعی.

## ۴) قواعد الزامی (invariants)

1. `mode/live` یا `.env` ≠ approval؛ approval bind به account/server/connection/policy و فعال/فعال باشد؛ تغییر معنادار policy → revoke/rotate؛ no-op save حفظ.
2. گیت approval روی مسیر سفارش صدا زده شود؛ kill switch و تأیید سفارش مستقل؛ هیچ bypass DB/دومی در order path.
3. بدون approval/kill/policy/account/connection/limits → no broker/no write (dry-run فقط).
4. timeout/خطای شبکه = `unknown`/reconcile؛ بدون retry کور؛ no auto-close/retry; already-closed دوباره بسته نشود.
5. live جداول/پوزیشنهای خودش را بنویسد؛ paper tables هرگز نوشته نشود؛ dashboard/ledger برچسب paper/demo/real و freshness دارد.
6. قبل از migration/live/restore: backup + manifest/checksum/retention؛ production restore فقط staging/validate/تأیید/انسان.
7. یک مالک ترمینال/worker؛ بدون duplicate root/process؛ stop/start/status/exit codes صریح؛ graceful shutdown دوستانه، نه فقط force-kill.
8. هر تست باید gate را حذف کند تا شکست بخورد؛ سبز کردن با حذف gate/test ممنوع؛ تستهای hermetic/FakeMT5؛ integration real opt-in/دستی.
9. TDD برای کارهای کد: failing test → شکست مستند → پیادهسازی حداقلی → pass → commit؛ سپس full suite/ruff/build/checker.
10. هیچ راز/کد دمو/اطلاعات کارت در پلان/commit/لاگ/chat نه.

## ۵) مرحله به مرحله

الگوی هر کار کد: تست ناقص بنویس → اجرا تا شکست با دلیل مشخص → پیادهسازی حداقلی → اجرا تا سبز → commit؛ بعد full suite/ruff/compile/checker. کارهای docs/ops/verification کد ندارند؛ با command/expected output تأیید شوند. `SL/TP`/tuple سفارش را با مقدار پیشفرض پر نکن.

### فاز ۰ — پایه/بازرسی و قفل کامل (۷ کار، حدود ۳۰–۴۵ دقیقه)

**0.1 Baseline و مسیر درست**
- `Do`: `git rev-parse --show-toplevel`، `git status --short`، `git log -1 --oneline`، `ls backend/tests | wc -l`، `ls docs` را ثبت کن؛ ریشهٔ واقعی را با پلان/کد تطبیق بده.
- `Verify`: `cd "D:/Nojom mali/robat metatreder5/AI Smart Tred MT5"`؛ `git status --short` تمیز، HEAD `e20081a` (یا commit جدید هدف)، ۶۰ فایل تست.
- `Expected`: خروج بدون untracked/uncommitted ناخواسته؛ اگر dirty، کارهای unrelated را جدا کن و فقط task را commit کن.

**0.2 Audit manual sender و تستهایش**
- `Do`: `scripts/send_live_demo.py` و `backend/tests/test_send_live_demo_cli.py` و `backend/app/services/risk/approvals.py` را بخوان؛ ۶ تست را فهرست کن؛ ببین `--sl/--tp` اختیاری است و no real terminal/close/flat.
- `Verify`: `.venv/Scripts/python.exe -m pytest backend/tests/test_send_live_demo_cli.py -q`؛ `......` / exit 0.
- `Expected`: ۶ passed؛ ثبت: SL/TP اختیاری، dry-run/no broker/write، replay/revoke/kill/connection/paper-only سبز؛ integration real سبز نیست.

**0.3 Audit config/approval/account/connection**
- `Do`: `backend/app/core/config.py`، `get_settings()`، `LiveApproval`/`LiveOrderAttempt`/approval CLI را بخوان؛ فقط کلید `.env` را ببین (نه رمز). `live_approvals=0` را ثبت کن.
- `Verify`: `PAPER_ONLY=false/LIVE_DEMO=true/LIVE_APPROVAL_ENABLED=true/LIVE_SHADOW=false`؛ no approval/order؛ no send.
- `Expected`: config live deployment است، ولی gate approval/order tuple/terminal connection ناقص؛ هیچ CLI send نزن.

**0.4 Audit launcher/lifecycle**
- `Do`: `docs/RUN_WINDOWS.md`، `run AI Smart MT5.bat`، `scripts/runtime_control.ps1`، `backend/workers/live_runtime.py`/`runtime.py` را بخوان؛ exit codes/owner/child/duplicate/stop/start-live/register را ثبت کن.
- `Verify`: `--install --no-register` exit 0؛ `--install` بدون elevation ممکن است exit 5 (install موفق/ثبت ناموفق)؛ `--check/--status/--start/--stop` exit 0/3/4؛ `--start-live` gate/terminal/one owner.
- `Expected`: reboot/elevated/graceful shutdown/force-kill/Task Scheduler action دقیق مستند/تست نشده؛ اینها gap/verify باشند، نه ادعای سبز.

**0.5 Audit backup/restore/پایش**
- `Do`: `scripts/manual_backup_restore_check.py`، route backup/restore، retention/ops status/logs را بخوان؛ staging/production/offsite/encryption/retention را جدا کن.
- `Verify`: backup full/section/manifest/checksum/retention؛ restore staging validate؛ production 403/بدون تغییر؛ offsite/encryption/production restore gap.
- `Expected`: staging restore ممکن است در plan/integration اجرا شود؛ production restore و offsite/encryption قبل از go-live ناتیفای/تأیید.

**0.6 Audit pre-live strategy/ML/backtest**
- `Do`: enabled strategy/ML/backtest/exit policy/contract size/oom/OOS/cost sensitivity را در `backend/app`/`ml`/`backend/tests` پیدا کن؛ اگر evidence موجود نیست، auto-live را متوقف کن.
- `Verify`: OOS n>=20، expected R>0، DD<15% at 25/35 bps، cost/0/10/25/35 sensitivity، no-lookahead، ML filter improvement، exit policy match؛ اگر نبود، record gap.
- `Expected`: auto-live فقط با evidence؛ بدون evidence فقط manual/shadow/paper. تغییر strategy/ML/exit policy جداگانه TDD.

**0.7 Update docs/plan/ledger و backup**
- `Do`: `docs/runbook.md` را با وضعیت فعلی/commit/test counts/commands/gates/remaining gaps بهروز کن؛ plan قبلی/lesson/status را بهروز کن؛ قبل از هر migration/live full backup/record sha/head.
- `Verify`: `docs/runbook.md` حاوی `.env` live/approval absent/manual sender/close-flat/reboot/backup/restore/gates باشد؛ `git status --short`/diff check.
- `Expected`: commit docs/plan/lesson جدا؛ هیچ کد live/order/restore production.

### فاز ۱ — سختسازی sender دمو (۴ کار، حدود ۴۵–۶۰ دقیقه)

**1.1 SL/TP الزامی و تست**
- `Do`: در `scripts/send_live_demo.py` دو argument را `required=True` کن:
  ```python
  parser.add_argument("--sl", type=float, required=True)
  parser.add_argument("--tp", type=float, required=True)
  ```
  در `backend/tests/test_send_live_demo_cli.py` تست `missing_sl_tp_rejected_before_broker` بنویس که `_parse_args` بدون `--sl/--tp` را با `SystemExit`/exit 2 رد کند و broker/DB write نسازد.
- `Verify`: اول تست را بدون implement اجرا کن → شکست مورد انتظار؛ بعد implement → `pytest backend/tests/test_send_live_demo_cli.py -q`؛ `ruff check`/`compileall`.
- `Expected`: قبل ۶ passed/بدون SL/TP accepted (یا شکست موفق); بعد ۷ passed و dry-run بدون SL/TP exit 2. commit.

**1.2 Policy/limits/contract size/daily loss**
- `Do`: بررسی کن `execute_live_order`/approval policy volume min/max/step/contract size/daily loss/max positions را قبل از broker بررسی میکند؛ اگر نبود، test/fake + implement. `scripts/send_live_demo.py` مقدار `--volume` را با broker/approval مقایسه کند.
- `Verify`: `pytest backend/tests/test_send_live_demo_cli.py backend/tests/test_live_execution.py backend/tests/test_live_gate.py -q`؛ test volume invalid/beyond max/contract/daily loss → no broker/no send.
- `Expected`: همه سبز؛ هر gate حذفشده شکست بخواهد. commit.

**1.3 Integration real/close/flat: opt-in/manual**
- `Do`: یک integration test/CLI `RUN_MT5_INTEGRATION=1` با `MT5Live`/fake seam برای `order_check`/`send`/`close`/`history_deals` اضافه کن؛ skip/block بدون terminal/approval؛ close/flat واقعی با DEAL/position (چون build `order_close` ندارد) را مستند/آزمون کن. `backend/tests/test_live_broker.py`/`test_live_execution.py` را با fake بهروزرسانی.
- `Verify`: default suite بدون terminal/approval skip/block؛ integration با terminal/approval مستقل؛ no fake green جعلی.
- `Expected`: unit/spy سبز؛ real integration ناتیفای/دستی؛ close/flat mismatch → stop/rollback. commit اگر کد/تست.

**1.4 Dry-run exact tuple**
- `Do`: با approval/account/server/connection/contract/volume limits/max hold و `--sl/--tp` که کاربر داده، `scripts/send_live_demo.py` را با dry-run اجرا کن (بدون `--send-one`).
- `Verify`: output `status=dry_run`، `written=false`، send_requires؛ no broker/DB write/exit 0.
- `Expected`: policy hash/account/server/connection/limits/ticket-free معتبر؛ اگر mismatch، exit 2 و لاگ؛ هیچ send.

### فاز ۲ — یک سفارش دمو واقعی/بستن/rollback (۷ کار، با gate انسانی)

**2.1 Exact tuple و تأیید انسانی**
- `Do`: از کاربر/ops بگیر: symbol/side/volume/SL/TP/strategy/magic/request-id/account/server/connection/contract/min/max/step/max-hold؛ اینها را در plan/approval ثبت کن. پیشنهاد/حدس را نگذار؛ `XAUUSD_l buy 0.01` هم فقط اگر کاربر تأیید کند.
- `Verify`: tuple/limits/contract/filling/account mode/netting/hedging/blackout/session؛ approval policy hash؛ no default.
- `Expected`: کاربر explicit confirm؛ قبل از send، checklist `docs/live-rollout-and-rollback.md` کامل؛ gate.

**2.2 Connection/account/owner read-only**
- `Do`: `MT5Live`/terminal را read-only initialize کن؛ login/server/connection fingerprint/account/positions/orders/فilling/contract/dots؛ اگر terminal/owner/account mismatch/نبود، متوقف. رمز/secret را چاپ/لاگ نکن.
- `Verify`: command/snippet read-only؛ fingerprint پایدار؛ account=demo؛ positions/orders 0 یا مورد بررسی؛ یک owner/لاگ؛ no send.
- `Expected`: `connection_id` دقیق برای approval؛ اگر fingerprint/account/server mismatch، stop.

**2.3 Approval dry-run/ساخت**
- `Do`: `scripts/approve_live.py --dry-run` با tuple/limits/connection؛ سپس بدون `--dry-run` با actor/reason/تأیید انسانی بساز؛ `LiveApprovalEvent`/active را بررسی؛ approval قبلی را revoke/rotate.
- `Verify`: `scripts/approve_live.py ... --dry-run` → `dry_run/written=false`؛ create → `status=ok/approval_id/policy_hash`؛ DB active/binding؛ no send.
- `Expected`: approval برای این tuple/account/server/connection؛ revoke قبلی idempotent؛ no live order.

**2.4 Dry-run → send**
- `Do`: `scripts/send_live_demo.py` با `--approval-id`/`--connection-id`/tuple/`--sl/--tp` dry-run؛ بعد `--send-one --confirm DEMO-LIVE` فقط اگر 2.1–2.3/owner/terminal/approval/kill/limits سبز باشد. بعد send: record ticket/deal/position/SL/TP/DB; auto-close/retry نکن.
- `Verify`: dry-run `dry_run/written=false`؛ send output با ticket/deal/position/SL/TP و status؛ `live_orders/live_trades`/reconciliation؛ MT5 position/order؛ no paper write.
- `Expected`: یک order/one trade/ticket/deal؛ SL/TP در ترمینال؛ no duplicate/unknown/auto-close؛ اگر timeout/partial/unknown، resolve قبل از هر اقدام؛ mismatch → stop/rollback.

**2.5 Close/flat و acceptance دستی**
- `Do`: بعد از سفارش/مشاهده، close/flat با تأیید انسانی/ترمینال (adapter DEAL/position یا order_close اگر موجود)؛ verify positions/orders 0؛ DB/ledger/ریزش/alert؛ no auto-close.
- `Verify`: MT5 positions/orders 0؛ `live_orders.status`/`live_trades.exit`/P&L/costs/connection؛ no double close/unknown؛ dashboard/ops fresh.
- `Expected`: flat/verified؛ اگر mismatch/partial/unknown، rollback/تحقیق؛ paper دستنخورده.

**2.6 Rollback/revoke/kill drill**
- `Do`: `scripts/approve_live.py --revoke <id> --actor ... --reason ...`؛ kill switch؛ stop worker/owner؛ close/flat اگر لازم؛ verify flat؛ backup قبل؛ production/DB اصلی دستنخورده.
- `Verify`: revoke idempotent/no active approval؛ kill switch block؛ stop/start one owner؛ flat/verify؛ no duplicate/retry؛ paper/DB.
- `Expected`: rollback کامل/گزارش؛ اگر نمیواند flat/verify، stop و human decision؛ commit docs/lesson.

**2.7 Docs/plan/lesson/commit**
- `Do`: `docs/runbook.md`/ADR/plan/lesson با وضعیت واقعی/commit/evidence؛ اصلاح runbook قدیمی؛ commit code/test/docs/plan/lesson جدا.
- `Verify`: `git status --short`/diff check؛ `check_hermes_project.py`؛ full non-integration/ruff/compile/build/test.
- `Expected`: همهٔ claimها با command/output؛ no live claim بدون evidence؛ clean commit.

### فاز ۳ — shadow ۲۴ ساعته/مقایسهٔ paper (۵ کار)

**3.1 Shadow/one owner/guard**
- Done: `--once --shadow` exit 0/status shadow؛ no live orders/trades؛ paper counts unchanged؛ risk_state دمو به 1046.17 اصلاح شد؛ fixed_volume 0.01 و ambiguity sizing اصلاح شد؛ `--sync --shadow` bar فعلی 19:30+03:30 را گرفت و no_signal داد؛ حلقه 24h/60s با `--sync` background است (`logs/shadow-24h.log`).
- `Do`: `Settings.live_shadow`/`LIVE_SHADOW=true` یا `python -m workers.live_runtime --once --shadow`؛ kill/approval/connection/limits؛ owner/terminal/stop paper؛ shadow بدون send/ledger/exit/reconcile.
- `Verify`: no broker call/no live order row/no paper write؛ shadow log/guard `shadow_mode`; `--once`/loop; one owner.
- `Expected`: shadow فقط plan/log؛ 0 send/check/ledger؛ no auto-close; اگر terminal/account نبود exit 2/block.

**3.2 اجرا ۲۴ ساعت/۲N چرخه**
- Done: حلقه shadow 24h/60s با `--sync` background است؛ latest worker run 1965/status shadow/no_signal/bar 2026-12-18T19:30+03:30؛ live orders/trades 0؛ paper 3/3 بدون تغییر؛ full suite/ruff/compile/checker/web 16/16 سبز.
- `Do`: shadow را در یک owner/terminal اجرا/keep alive؛ ۲۴ ساعت یا N cycles (تعریف/limit)؛ compare paper؛ unresolved state؛ periodic check; stop after window.
- `Verify`: counts sends/checks/live ledger 0؛ paper vs shadow signals/orders/size/SL/TP/risk؛ freshness/data gaps؛ no silent drops؛ stop.
- `Expected`: هیچ send/رکورد live جدید؛ اگر mismatch/unknown/unresolved، تعیین/توقف؛ compare report؛ لاگ/تاریخ.

**3.3 بررسی mismatches/fixes**
- Done: 10 valid shadow cycles (2055–2064, 20:30–21:30 Iran) all `ok`/0 errors/0 fills; paper 3/3; live 0; no sends. 181 extra cycles after 01:25 UTC were `broker_account_unavailable`; loop now stops on `--max-cycles`/`--max-errors`. Risk state/events are account-scoped (`account_login`/`account_server`), migration 0023 adds/backs up the columns and replaces the unique constraint; `/api/risk/state`/`reset`/equity dashboard accept account filters; 5.6 staging rollback/DR script added. Evidence: `.hermes/reports/2026-12-18_shadow-10-cycles.md`; full non-integration suite/ruff/compile/web green; commit d849280. No live send/approval bypass/production change. 3.4 recorded as **HOLD/manual-only**: 10-cycle evidence is not a 24h/manual/tiny-auto acceptance; acceptance harness/tests added (`backend/app/services/acceptance.py`, `scripts/acceptance_report.py`, `backend/tests/test_acceptance.py`) and current evidence evaluates HOLD. No auto/arm/kill/live order/production change; commit ad82ac9.
- `Do`: هر mismatch/non-gated bug را با failing test/fix/retest؛ fix ریسک/گیت را بدون مرور/انسان حذف نکن؛ shadow را restart/do not send.
- `Verify`: full non-integration/ruff/compile/checker؛ targeted tests؛ no live send.
- `Expected`: fix committed/evidence؛ اگر gated/risk/security، human review/approval؛ shadow stop/restart.

**3.4 تصمیم manual/tiny auto**
- `Do`: با evidence 24h/comparison/zero-send/fixes، تصمیم manual/tiny auto را ثبت کن؛ auto فقط بعد از acceptance/family policy؛ بدون evidence shadow/paper/manual.
- `Verify`: doc/ADR/plan/approval/limits؛ no auto if gate fail.
- `Expected`: explicit go/no-go؛ no broad auto.

### فاز ۴ — auto-live کوچک/acceptance/expansion (۶ کار)

**4.1 Policy/approval/tests**
- `Do`: one symbol/TF، fixed volume 0.01، max 1 position، max volume/daily/overall، session/blackout/allow_short/exit policy؛ approval/tests; config/ADR; no changes that clear arm.
- `Verify`: tests for limits/sizing/contract/one position/kill/revoke/unknown; `pytest backend/tests/test_runtime_live.py backend/tests/test_live_execution.py backend/tests/test_live_config.py -q`.
- `Expected`: policy/limits/tests سبز؛ auto not enabled until acceptance; commit.

**4.2 Start live owner**
- `Do`: `--start-live`/worker `--once`/loop با terminal/approval/kill/owner؛ stop paper/one owner؛ verify `--status`/process tree/DB; no duplicate root/child.
- `Verify`: `--status` exit 0 one worker; duplicate root/second `--once` exit 3; gate/terminal/approval; no paper write; no live before tuple.
- `Expected`: one live owner/healthy; no send until acceptance; if duplicate/mismatch, stop/rollback.

**4.3 Drills real**
- `Do`: invalid volume/beyond max/revoke/kill/timeout/duplicate/unknown/partial/already-closed; if real, broker/terminal; fake for fast; no auto-close/retry; resolve.
- `Verify`: fake tests + real where safe; no duplicate send/unknown retry/close; exit/log/alert; retest.
- `Expected`: each denial/no send/block; if real close/flat needed, manual/verify; commit.

**4.4 Monitor/acceptance**
- Done: acceptance harness/tests added: `backend/app/services/acceptance.py`, `scripts/acceptance_report.py`, `backend/tests/test_acceptance.py`; current 10-cycle evidence evaluates HOLD (no 24h window, 181 error cycles, incomplete comparison, no manual/flat evidence). 3.4 is recorded HOLD/manual-only; auto remains disabled. Real 24h shadow/manual one-order/close-flat/tiny-auto evidence is not run and remains the human/real gate. No live/arm/kill/production change.
- `Do`: 24h/acceptance metrics: fills/rejections/unknown/close/flat/PnL/risk/drawdown/slippage/freshness; compare paper; no expansion; rollback plan. Use the harness for reproducible PASS/HOLD/NO_GO.
- `Verify`: metrics/ledger/dashboard/ops; no unresolved; thresholds; docs; no expansion.
- `Expected`: go/no-go explicit; if fail → stop/revoke/rollback; no auto broad.

**4.5 Expand only with explicit approval**
- `Do`: اگر acceptance سبز/تأیید، فقط expansion کوچک/one symbol/TF/limits؛ هر change policy/arm/tests; no broad auto; rollback.
- `Verify`: tests/config/approval/arm; no blind arm; docs; commit.
- `Expected`: explicit scope/limits; no new risk without review.

**4.6 Docs/lesson/commit**
- `Do`: update runbook/ADR/plan/lesson/evidence; commit; report.
- `Verify`: checker/full suite/build; status clean; no green claim without real integration.
- `Expected`: clean; remaining risks/not verified.

### فاز ۵ — استفادهٔ روزانه/operations (۷ کار)

- **5.1 Install/register/reboot/elevated**
- Done: `--install --no-register` via bat exit 0؛ `--install` default/register بدون elevation exit 5 (install complete/registration pending)؛ `--start`/`--check`/`--status` exit 0؛ task registered/one owner/1 child؛ quote check اضافه شد؛ reboot/elevated ثبت نشده.
- `Do`: `run AI Smart MT5.bat --install --no-register`/elevated `--install`; Task Scheduler `AI Smart MT5 Stack`/action `StartAll`; reboot/elevated/login; one owner; no duplicate; spaced paths/quotes; exit 5 registration vs 0.
- `Verify`: `--check` exit 0/2; `--status` 0/3; `--start/--stop` 0/4; reboot/login after restart; Task Scheduler LastTaskResult; one owner/child; no duplicate.
- `Expected`: install complete/registration pending if no elevation; not "install failed"; reboot/elevated tested or gap.

**5.2 Graceful shutdown/reboot**
- `Do`: implement/verify graceful stop worker/API/web/backup/commit; replace primary force-kill; preserve committed data; no half-cycle; reboot/elevated; test.
- `Verify`: stop/status/start; logs/DB/cycles; no data loss/duplicate; exit 0/4; if force-kill remains, document; TDD if code.
- `Expected`: graceful stop/start; no half-row/duplicate; reboot clean; commit/test.

- **5.3 Backup/restore/offsite/encryption**
- Done: backup/restore staging 35/35 (`20261218T163817Z-c3e67167`؛ sha/size؛ staging dropped)؛ launcher/check/checker 0؛ offsite/encryption/production restore gap.
- `Do`: full/section/manifest/checksum/retention; staging restore/validate; production 403/gate; offsite/encryption/decision; one retention helper; manual/scheduled; production restore only explicit; test.
- `Verify`: backup/restore check/sha/head/table counts; staging restore; production 403/no change; retention mtimes; offsite/encryption recorded or gap.
- `Expected`: restore staging/validate; production not changed; no clean green without test; commit.

**5.4 Monitoring/alerting/dashboard provenance**
- `Do`: ops status/data freshness/disk/backup age/API errors/worker last/next; alerts; logs JSON/rotation/no secrets; dashboard labels paper/demo/real and broker snapshot/freshness/stale; no second MT5 client; API read-only.
- `Verify`: tests fake/read-only; live snapshot/manual read-only if available; no zeros/stale; no secrets; web build/test.
- `Expected`: alerts/ops/ledger or explicit stale; dashboard not paper-as-broker; commit/test.

- **5.5 Docs/runbook current/commands**
- Done: `docs/runbook.md`/`RUN_WINDOWS.md`/plan/lesson با 5.1/5.3/5.5/5.6 و exit codes/backup/restore/gates بهروز شد.
- `Do`: update `docs/runbook.md`/`RUN_WINDOWS.md`/ADR/plan/lesson with current state/commands/exit codes/backup/restore/gates; remove stale claims (no live adapter/220/12/12 if current differs); date/scope.
- `Verify`: grep old paths/claims; docs current; `git diff --check`; commit.
- `Expected`: no stale docs; every command/path/expected; remaining risks.

- **5.6 Update/rollback drill**
- Done: backup/restore staging rollback drill سبز؛ `scripts/app_update_rollback.py` (staging-only backup marker/rollback/verify) و دستور دستی backup/restore/verify؛ production restore بلاک/معذور و به `manual_backup_restore_check.py` ارجاع؛ no production change. 3.3/5.6 evidence: `.hermes/reports/2026-12-18_shadow-10-cycles.md` و commit. 3.4 HOLD/manual-only و acceptance harness/تست‌ها افزوده شد؛ evidence فعلی HOLD است؛ 24h/manual/tiny auto/real gate باقی است.
- `Do`: update app/version/backup before; rollback app/restore staging; verify; no production restore without gate; document.
- `Verify`: backup/restore check/update/rollback; exit/status; data/DB; no paper/prod change.
- `Expected`: rollback tested or gap; production restore 403/gate; commit.

### فاز ۶ — رهگیری نهایی/acceptance (۵ کار)

**6.1 Full quality gate**
- `Do`: `pytest backend/tests -m "not integration" -q`؛ `.venv/Scripts/ruff.exe check ...`؛ `compileall`؛ `scripts/check_hermes_project.py`؛ `npm run build/test`؛ alembic head/backup state.
- `Verify`: exact commands/exit 0؛ record counts/skipped; integration opt-in not fake; clean status.
- `Expected`: full non-integration/build/checker green; any red stop; no gate/test deletion; commit.

**6.2 Real integration/order/close/flat/revoke/kill**
- `Do`: with terminal/approval/limits/tuple, run dry-run/send/close/flat/revoke/kill/resolve; or mark not run; no claim.
- `Verify`: ticket/deal/position/SL/TP/DB/flat/revoke/kill/duplicate/unknown; no auto-close/retry; paper/DB.
- `Expected`: real evidence or explicit "not verified"; if mismatch/unknown, stop/rollback; no live claim.

**6.3 Acceptance/go-live checklist**
- `Do`: sign off: paper/24h/manual/auto (if any)/backup/restore/launcher/gates/tests/docs/security; exact tuple/limits; demo ≠ live; no live/supervision.
- `Verify`: checklist/evidence; remaining risks/not verified; approval authority; no default order.
- `Expected`: explicit go/no-go; no auto if fail; rollback.

**6.4 Final docs/lesson/plan/commit**
- `Do`: update plan/lesson/runbook/ADR with final evidence/commit; commit code/test/docs/plan/lesson; status clean.
- `Verify`: checker/full suite/build/build/test; `git status`/diff check; commits.
- `Expected`: clean; no uncommitted task files; no live claim without evidence.

**6.5 Persian final report**
- `Do`: short report: what changed, exact command→output, live state (mode/armed/disarmed, last run, positions), remaining risks/not verified.
- `Verify`: report only real evidence; if not run, say so; no green/judgment without command.
- `Expected`: user knows what is done/gated; next exact decision.

## ۶) TDD/الگو

- Code task: failing test first, run to expected failure with reason; minimal implement; run pass; commit; full suite/ruff/compile/checker; docs/runbook if behavior.
- Verification/docs/ops task: no code; command→expected; record; if a gate/test must be deleted to green, stop.
- Integration real: fake unit first; opt-in/real separate; never fake green; no live order in QA/dry-run; manual real only with explicit tuple/approval/limits.
- Commit scope: only task files; unrelated/unstaged report; commit plan/lesson/docs after code; `git status`/diff check.

## ۷) دستورات تأیید (model)

```powershell
cd "D:/Nojom mali/robat metatreder5/AI Smart Tred MT5"

.venv/Scripts/python.exe -m pytest backend/tests -m "not integration" -q
.venv/Scripts/ruff.exe check ml backend/app backend/tests backend/migrations scoring.py scoring_separation.py
.venv/Scripts/python.exe -m compileall -q backend backend/workers
.venv/Scripts/python.exe scripts/check_hermes_project.py
npm run build --prefix web
npm test --prefix web

cd backend
..\.venv\Scripts\python.exe -m alembic -c alembic.ini current
..\.venv\Scripts\python.exe -m alembic -c alembic.ini upgrade head
cd ..

.venv/Scripts/python.exe -m pytest backend/tests/test_send_live_demo_cli.py -q
.venv/Scripts/python.exe -m pytest backend/tests/test_runtime_live.py backend/tests/test_live_execution.py backend/tests/test_approval_cli.py -q

run AI Smart MT5.bat --check
run AI Smart MT5.bat --status
run AI Smart MT5.bat --install --no-register
run AI Smart MT5.bat --install   # elevated: 0; no elevation: exit 5 (install ok/registration pending)
run AI Smart MT5.bat --stop
run AI Smart MT5.bat --start
run AI Smart MT5.bat --start-live # only after gates/approval/tuple; otherwise do not run

.venv/Scripts/python.exe scripts/approve_live.py --symbol XAUUSD_l --account 91570948 `
  --server <SERVER> --connection-id <FP> --contract-size 100 `
  --volume-min 0.01 --volume-max 100 --volume-step 0.01 `
  --max-hold-seconds 3600 --magic 20261218 --side buy `
  --actor <ACTOR> --reason "<REASON>" --dry-run

.venv/Scripts/python.exe scripts/send_live_demo.py `
  --symbol XAUUSD_l --side buy --volume 0.01 --sl <SL> --tp <TP> `
  --account 91570948 --server <SERVER> --connection-id <FP> `
  --approval-id <APPROVAL_ID> --request-id <REQUEST_ID> `
  --magic 20261218 --contract-size 100 --volume-min 0.01 `
  --volume-max 100 --volume-step 0.01 --max-hold-seconds 3600
# dry-run expected: status=dry_run, written=false, exit 0
# send only: append --send-one --confirm DEMO-LIVE after gates; expected ticket/deal/position/SL/TP, no auto-close/retry
```

`Expected`: exit 0/recorded pass counts; 6→7 tests after 1.1; alembic head 0021; full non-integration/build/checker green; launcher exit 0/3/4/5 as documented; dry-run no broker/write; real integration/close/flat/acceptance only with explicit approval/tuple; otherwise "not verified".

## ۸) ریسکها/مبادله/سؤالهای باز

- دمو ≠ لایو؛ netting/hedging، partial/requote/slippage/commission/swap، contract size، broker filling/order_close absence (close با DEAL/position) → real integration/close/flat mandatory.
- `.env` live/approval/tuple: deployment mode ≠ authorization؛ no default order/SL/TP؛ no live without explicit tuple/approval/limits; no auto broad.
- one owner/terminal/process mutex/duplicate root/paper+live overlap؛ graceful shutdown/reboot/elevated/Task Scheduler spaced paths؛ exit 5 registration vs 0; no force-kill as primary.
- backup same host/offsite/encryption/production restore; staging validate/production gate; retention manual/scheduled; restore failure no production change.
- strategy/ML/backtest pre-live OOS/cost/no-lookahead/ML filter/exit policy; auto only with evidence; no strategy/ML change without separate acceptance.
- dashboard ledger vs broker snapshot/freshness; no paper-as-broker/zeros; API read-only/no second MT5.
- docs/runbook stale/old claims; secrets/`.env` ignored; no secrets in logs/plan/commit; tests hermetic; no live DB.
- Open questions: exact tuple/SL/TP/strategy/magic/request-id; manual only vs tiny auto/expansion; final limits/size/session/blackout; which strategy/ML candidates/evidence; backup/offsite/encryption/production restore; launcher elevated/reboot/graceful; netting/hedging/market-only; approval authority/revocation/audit; whether to add SL/TP required/close adapter change; demo account mode/filling; desired acceptance window/coverage.

## ۹) غیرهدفها

حساب لایو/سرپروری/سرمایهٔ واقعی؛ limit/pending/hedging/چندپوزیشنی؛ broad auto/درآمد/سرمایه؛ تغییر استراتژی/ML/exit policy بدون acceptance؛ production restore/offsite/encryption بدون تأیید؛ حذف gate/test برای سبز کردن؛ live order در QA/دربارهٔ dry-run.

## ۱۰) ترتیب اجرا/commit

فاز ۰ (baseline/audit/docs/backup) → فاز ۱ (sender hardening/tests) → فاز ۲ (one demo order/close/flat/rollback + acceptance) → فاز ۳ (24h shadow/compare) → فاز ۴ (tiny auto only after acceptance) → فاز ۵ (daily ops/launcher/backup/monitoring/docs) → فاز ۶ (full quality/real integration/final acceptance). هر مرحله commit جدا؛ plan/lesson/docs بعد از code؛ gate انسانی قبل از approval/send/restore production/expansion. هیچ مرحلهٔ live/order/acceptance قبل از tuple/approval/limits/terminal/owner و evidence شروع نشود.