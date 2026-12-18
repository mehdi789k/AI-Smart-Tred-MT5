# پلان: اجرای واقعی روی حساب دمو با adapter سفارش و تأیید

- تاریخ: ۲۰۲۶-۱۲-۱۸
- وضعیت: پلان؛ فاز ۰/۱/۲/۳/۴/۵/۶ پیادهسازی و تست شده؛ فاز ۷ آغاز شد: shadow mode کد/تست/مستند شده؛ ۷.۱ ۲۴ ساعت/مقایسهٔ paper باقی؛ ۷.۲/۷.۳ actual live با تأیید/terminal/approval باز؛ فاز ۸ (ADR/rollback/approval/commit/verify) بسته؛ هیچ سفارش دمویی ارسال نشده
- دامنه: همان حساب دمو متاتریدر (login 91570948 / LiteFinance-MT5-Demo)؛ نه حساب لایو/سرپروری
- هدف: یک مسیر واقعی و گیتدار برای سفارش روی دمو، با adapter واقعی MT5، تأیید حساب/سرور/اتصال/پالیسی، همترازی و قفل تلاقی؛ بدون تغییر رفتار paper و بدون ریسک روی حساب غیردمو

## ۱) هدف یکخطی

بررسی و پیادهسازی حداقل قابل قبول اجرای واقعی دمو: سفارش market با SL/TP، ثبت ticket/deal در DB، تأیید بایندشده، همترازی بعد از timeout/partial، و rollout مرحلهای (shadow → دستی → خودکار کوچک) با kill switch و rollback.

## ۲) وضعیت فعلی (شواهد کد/ابزار)

- رانتر فعلی صرفاً paper است: `backend/workers/runtime.py:1` ("Paper runtime worker ... no live orders") و `:599` پیشفرض `--equity 10000`؛ قفل `paper-runtime` (`:501`/`:600`).
- `MT5Real` در `backend/app/adapters/mt5_real.py` فقط خواندن است: `account_info`/`positions_get`/`orders_get`؛ هیچ `order_send`/`order_check` در repo نیست (grep).
- دروازهٔ live فعلی استواب است: `execute_live_order` در `backend/app/services/risk/approvals.py:289` فقط گیت/لاگ میکند و `order_id` ساختگی `live-<approval>-<symbol>` برمیگرداند؛ هیچ تماسی با بروکر ندارد.
- `ExecutionGate.execute` در `backend/app/services/risk/execution_gate.py:105-120` هم برای حالت live یک ID ساختگی `paper-...` برمیگرداند؛ نمیتواند بهتنهایی مسیر live باشد.
- زیرساخت تأیید وجود دارد: `LiveApproval`/`LiveApprovalEvent`/`LiveOrderAttempt` (`backend/app/models/live_approval.py`)، `save_approval` (`approvals.py:130`)، `/api/live/approvals` (فقط list/revoke)، kill switch و attempts (`backend/app/api/routes/live.py`). اما **endpoint/CLI ساخت تأیید پیدا نشد**؛ `save_approval` فقط در تستها صدا زده میشود.
- همترازی فعلی paper-oriented است: `reconcile_order` در `backend/app/execution/reconcile.py` فقط `PaperOrder`/`PaperTrade` را میشناسد؛ مدلها `backend/app/models/paper.py` هستند و جدول live وجود ندارد.
- تنظیمات `paper_only`/`live_demo`/`live_approval_enabled` در `backend/app/core/config.py:24-28` و `.env.example` هستند و `live_execution_gate`/worker آنها را میخوانند؛ `LIVE_SHADOW`/flag `--shadow` برای مشاهده بدون send اضافه شد.
- حساب متصل دمو است: login 91570948، server LiteFinance-MT5-Demo، balance=equity=1046.17 USD، 0 پوزیشن/0 سفارش (بررسی read-only). اگر چنین حسابي نبود، گام صفر متوقف میشود.
- مالکیت ترمینال: `factory.py` یک client per process میسازد و `mt5.initialize` را صدا میزند؛ دو پروسهٔ همزمان روی یک ترمینال پشتیبانیشده نیست. در زمان بررسی دو پروسهٔ worker فعال بودند؛ پیش از live باید یک owner باشد.
- دو تست روی رفتار استواب وابستهاند: `backend/tests/test_execution_reconcile.py:197-201` و `test_live_gate.py:180+` انتظار `approved`/ID ساختگی دارند؛ پس با پیادهسازی real باید آگاهانه update شوند، نه اینکه تستهای fake را کنار بگذاریم.

### ۲.۱) وضعیت اجرا تا این لحظه (۲۰۲۶-۱۲-۱۸)

- بکاپ: `backups/20261218T014543Z-34772767.dump`، ۲,۱۷۶,۳۸۲ بایت، sha256 `18806ad5081cd193838158c5c3793ebcac964df1ced455f984573ded8c432be9`، ۳۲ جدول، full scope.
- خواندن خواندنی حساب دمو: login 91570948 / LiteFinance-MT5-Demo / LiteFinance Global LLC / balance=equity=1046.17 USD / margin_mode 2 (exchange) / positions 0 / orders 0. `XAUUSD_l`: filling 1 (IOC) و FOK مجاز، stops 0، contract 100، volume 0.01–100 با step 0.01، digits 2، point 0.01. EURUSD به این نماد/سرور نیست.
- گیت config: `LIVE_DEMO=false` پیشفرض؛ `live_execution_gate` کدهای `paper_only`/`live_demo_disabled`/`approval_disabled` را برمیگرداند؛ ۴ تست سبز.
- adapter: `MT5Live` با `check`/`send`/`close`/`history_deals`/`connection_fingerprint` و نگاشت RETCODE؛ ۹ تست unit سبز. محدودیت محیط: این build MT5 `order_close` ندارد و `TradeRequest` یک structseq موقعیتی ۱۷ فیلدی است؛ `close` با یک DEAL و `position` پوزیشن ساخته میشود و نیازمند تأیید integration واقعی است. `10009`/`10010` در نگاشت اضافه شد.
- تستها: full non-integration suite exit 0؛ `ruff check` پروژه سبز؛ `compileall` سبز.
- مالکیت/launch: launcher حالا owner/child را جدا میکند: parent/child با همان commandline یک owner شمرده میشود، root دوم `FAIL`/exit 3 میدهد؛ `WorkerLock` نامحصور Windows هم process دوم را با exit 3 رد میکند. `--start-live` پیش از قطع paper، ترمینال و live gate را بررسی میکند؛ `--status` فقط با API/web و دقیقاً یک owner exit 0. تست واقعی: start/status 0 (1 owner+1 child)، duplicate root → status/start 3، second `--once` → 3، stop/status 3؛ migration 0021 روی Postgres با backup `20261218T031802Z-6123d6a1` (sha b977830d…) اجرا و head 0021؛ `--check` stopped/running exit 0 (terminal missing WARN). remaining: live start با `PAPER_ONLY=true`/بدون terminal و live order integration انجام نشده.
- وضعیت ران: `PAPER_ONLY=true` فعال، بدون سفارش live؛ فاز ۰/۱/۲/۳/۴/۵/۶ پیادهسازی/تست شده (p0-2/p3-1/p5/p6 بسته)، shadow mode با تست سبز، migration 0021 روی Postgres با backup اعمال شده، `--check` stopped/running exit 0؛ ۷.۲+ (دستی/خودکار/دِریل/acceptance) باز.

### ۲.۲) فاز ۲ — persistence و اجرای واقعی (تکمیل شد)

- Migration `0020_live_execution`: جدولهای `live_orders`/`live_trades` و ستال اختیاری `order_reconciliations.live_order_id` با FK/ایندکس؛ `request_id`/ticket/deal یکتا؛ `test_migrations` جداول، یکتاییها و upgrade/downgrade را بررسی میکند.
- `execute_live_order` در `approvals.py` واقعی شد: گیت kill/approval/binding → بررسی unknown قبلی → ساخت request → ثبت `intent` و commit → `broker.check` → `sent` → `broker.send`؛ موفقیت باعث `filled` + `LiveTrade` + رکورد همترازی filled میشود؛ رد بروکر `rejected`؛ timeout/خطای شبکه یا نبود ticket `unknown` و ممنوعیت retry. تکرار `request_id` بدون send دوباره replay میشود و سفارش معلق/نامعلوم retry بسته میشود.
- `LiveOrderResult` حالا ticket/deal/حجم پرشده/وضعیت واقعی را برمیگرداند و ID ساختگی حذف شد. تابع broker را اختیاری میگیرد؛ در بدون broker مسیر fail-closed (`broker_unavailable`) است. تستها `FakeLiveBroker` را inject میکنند؛ integration واقعی باید worker را به `MT5Live` وصل کند (فاز ۳).
- تستها: ۱۱ تست جدید `test_live_execution.py` (fill/partial، duplicate، بدون approval، kill switch، mismatch، reject، timeout/exception/retcode، pending/side نامعتبر) سبز؛ تستهای قبلی با fake بهروزرسانی شدند؛ full non-integration suite exit 0؛ ruff/compileall سبز.
- محدودیت: worker واقعی و CLI approval اضافه شدند؛ `execute_live_order` بدون broker و بدون approval ارسال نمیکند. `PAPER_ONLY=true` فعال است و هیچ سفارش دمویی ارسال نشده.

### ۲.۳) فاز ۳/۴ — worker واقعی و CLI approval (تکمیل شد)

- `backend/workers/live_runtime.py`: cycle با قفل `live-runtime`، broker injection (CLI `MT5Live`)، equity واقعی حساب، sizing با contract/limits بروکر و `live_max_volume`، gates روزانه/کل روی `RiskState`، مدیریت همه پوزشونهای باز (حتی استراتژی غیرفعال) با آخرین بارهٔ بسته و SL/TP/max hold، و ورود از طریق `execute_live_order`. بدون approval/kill/config فعال، بدون تماس بروکر ارسال نمیکند؛ جدول paper هرگز نوشته نمیشود. `--sync` اختیاری است (ingest جدا).
- `0021_live_trade_position`: ستونهای `live_trades.magic`/`position_ticket`؛ `execute_live_order` magic را مینویسد و exit با position ticket/magic/volume تطبیق میدهد.
- CLI worker: `python -m workers.live_runtime --once/--interval --sync --lock-key live-runtime --max-open-positions N --max-volume V`؛ خروج JSON و exit 2 روی خطا. فرآیندها با قفل نام `AI_Smart_MT5_Worker` (mutex/file) یک-owner میمانند؛ launcher `Start-Worker`/`Start-LiveWorker` owner/child را تفکیک میکند و root دوم را رد میکند.
- `backend/app/services/risk/approval_cli.py` + `scripts/approve_live.py`: حساب/سرور/connection/contract/volume/max-hold/magic/side صریح، چاپ policy hash، `--dry-run` بدون نوشتن، create از `save_approval` (no-op/rotate) و revoke با id/actor/reason که idempotent است؛ نماد غیرفعال یا order_type غیرmarket رد میشود.
- تستها: ۱۰ تست `test_runtime_live.py`، ۶ تست `test_approval_cli.py`، ۳ تست `test_single_instance.py` و ۸ تست `test_live_resolution.py` سبز؛ full non-integration suite exit 0؛ ruff/compileall سبز. migration 0021 با backup قبل اعمال شد و `--check` stopped/running exit 0 (terminal missing WARN)؛ launcher start/status/stop و رد duplicate root/second `--once` تست واقعی شدند.
- محدودیت: exit بر اساس بارهٔ بسته و `broker.close` (adapter فعلی با DEAL) است؛ تأیید integration روی دمو لازم است. worker بدون `--sync` از bars موجود استفاده میکند. `PAPER_ONLY=true` فعال است و هیچ سفارش دمویی ارسال نشده. live start با terminal/PAPER_ONLY اجازه ندارد؛ p0-2/p3-1/p5 کد/تست بسته شده و فاز ۶ (داشبورد) و integration سفارش زنده به فاز بعدی منتقل میشود.

## ۳) تصمیمهای پیشنهادی (architectural decisions)

1. **Worker جدا، نه تغییر رانتر paper:** یک `live_runtime.py` مستقل با قفل `live-runtime` و equity واقعی حساب؛ مسیر paper دستنخورده میماند. برای دمو live، رانتر paper را متوقف میکنیم (یک مالک ترمینال) یا حداقل `--sync` را خاموش میکنیم. الان process mutex + owner/child launcher + gate/terminal در `--start-live` این مالکیت را اجرا میکند.
2. **جدولهای جدا:** `live_orders`/`live_trades` جدا از paper، بههمراه FK اختیاری `live_order_id` در `order_reconciliations` (یا جدول همترازی مستقل). منطق sizing/validation/gate مشترک؛ هیچ ادعای ترکیب metrics paper/live.
3. **Adapter واقعی:** `MT5Live` با `connection_fingerprint`، `positions`، `orders`، `history_deals`، `check` (order_check)، `send` (order_send market)، `close` (order_close). فاز ۱ فقط market execution؛ limit/both/pending عمداً rejected شود تا پیچیدگی pending/ expiry حذف نشود.
4. **جایگزینی استواب:** `execute_live_order` واقعاً گیت → audit allowed → check → send → persist → reconcile میکند؛ ID ساختگی حذف. برای idempotency، رکورد intent **پیش از** send با کلید یکتا commit میشود؛ بعد از send update/unknown.
5. **تأیید:** CLI ادمین (`scripts/approve_live.py`) با چاپ کامل binding/caps و تأیید تایپی `DEMO-LIVE`، یا endpoint ادمین؛ نه یک دکمهٔ عادی در داشبورد. `connection_id` = اثر انگشت پایدار ترمینال/login/server؛ `policy_hash` = هش پالیسی تنظیمات نماد و محدودیتهای اجرا.
6. **Rollout:** shadow (فقط لاگ سفارش موردنظر، بدون send) → یک سفارش دستی/تأییدشده با حجم کوچک → خودکار کوچک با سقفها → گسترش. بدون پاس acceptance، مرحلهٔ بعدی فعال نمیشود.

## ۴) فازها و کارها

الگوی هر کار: تست ناقص بنویس → اجرا تا شکست مستند → پیادهسازی حداقلی → اجرا تا سبز → commit. برای integration با ترمینال واقعی، تست واحدها hermetic با fake adapter و integration جدا/دستی است.

### فاز ۰ — پیشنیازها و ایمنی (حدود ۳۰ دقیقه)

- **0.1** بکاپ DB و یادداشت وضعیت paper فعلی؛ استفاده از اسکریپت بکاپ موجود. شاهد: فایل بکاپ با timestamp و exit 0.
- **0.2** یکپارچهسازی مالک ترمینال: `--stop`، سپس `--start` یک worker؛ تأیید `workers: 1` و `--status` all running. تکمیل شد: start → 0، status `[OK] ... (1 owner, 1 child)` → 0، duplicate root → status/start 3، second `--once` → 3، stop → 0/status 3؛ migration 0021 با backup و head؛ `--check` stopped/running 0 (terminal missing WARN). integration live باز است.
- **0.3** تأیید حساب دمو و حالت netting/hedging و filling modes با `MT5Real.account_info`/`symbol_info`؛ لاگ login/server/balance/position mode. اگر سرور دمو نیست یا account مطابق approval نیست، متوقف.
- **0.4** config guards: پیشفرض `PAPER_ONLY=true`/live غیرفعال؛ برای worker live فقط `LIVE_DEMO=true` + `LIVE_APPROVAL_ENABLED=true` + approval active. `LIVE_DEMO`/`.env.example`/`Settings`/gate اعمال شده؛ `--shadow`/LIVE_SHADOW حالت مشاهده را بدون send باز میکند. تست: ترکیبهای نادر رد شوند و shadow اجازهٔ observation بدهد. **تکمیل شد:** gate/worker/`.env.example`/تست shadow سبز.
- **0.5** تعریف سقفهای اولیه پیشنهادی (ثبت در config/ADR): حجم ثابت کوچک (مثلاً ۰.۰۱)، حداکثر ۱ پوزیشن به ازای هر نماد/کل، سقف زیان روزانه (مثلاً ۱٪ equity)، حداکثر حجم کلی. مقادیر نهایی با کاربر تأیید شود. **پیشفرض/محدودیت در config شد:** `live_max_volume=0.01`، `live_max_open_positions=1`، `live_max_daily_loss_pct=1.0`؛ تأیید نهایی با کاربر/ops باقی است.

### فاز ۱ — adapter واقعی (حدود ۱–۲ ساعت)

- **1.1** پروتکل `LiveBroker` و نوعهای نتیجه/خطا در `backend/app/execution/live_broker.py`:
  ```
  class LiveBroker(Protocol):
      def connection_fingerprint(self) -> str: ...
      def account(self) -> AccountInfo: ...
      def positions(self) -> list[PositionInfo]: ...
      def orders(self) -> list[OrderInfo]: ...
      def history_deals(self, since: datetime) -> list[DealInfo]: ...
      def check(self, req: LiveOrderRequest) -> LiveCheckResult: ...
      def send(self, req: LiveOrderRequest, idempotency_key: str) -> LiveSendResult: ...
      def close(self, ticket: str, volume: float) -> LiveSendResult: ...
  ```
  Fake adapter در تستها با حالتهای success/reject/partial/timeout/duplicate.
- **1.2** `MT5Live` در `backend/app/adapters/mt5_live.py`: fingerprint، خواندن حساب/پوزیشن/سفارش/هزینهها، و `check`/`send` با `mt5.order_check`/`mt5.order_send`. نقشهٔ request: `TRADE_ACTION_DEAL`، symbol/volume/type/price/sl/tp/deviation/magic/comment/type_time/type_filling؛ انتخاب filling mode از `symbol_info.trading_filling_mode`؛ اگر مجاز نبود، reject شفاف.
- **1.3** نگاشت RETCODE: DONE/DONE_PARTIAL موفق؛ PLACED برای pending (در فاز ۱ پشتیبانی نمیشود)؛ REQUOTE/INVALID_VOLUME/NO_MONEY/MARKET_CLOSED/INVALID_STOPS/REJECT موارد را به `code`/پیام تبدیل و در attempt/log ثبت. بدون retry خودکار در `send`.
- **1.4** `close` با `order_close` و برای pending `order_delete` (فاز ۲/بعدی). مدیریت partial: حجم پرشده از response/deal، نه فرض full.
- **1.5** تستها: ساخت request از `OrderRequest` (mapping درست fieldها)، reject/partial/timeout، و اینکه `send` بدون check موفق نیست. اجرا: `pytest backend/tests/test_live_broker.py -q`.

### فاز ۲ — اجرای واقعی + persistence (حدود ۱–۲ ساعت)

- **2.1** Migration جدید (`0019_live_execution.py`): `live_orders` (strategy/symbol/side/order_type/volume_requested/volume_filled/status/request/limit/sl/tp/magic/comment/broker_ticket/deal_id/approval_id/connection_id/policy_hash/request_id/created/filled/reject) و `live_trades` (order_id unique، حجم/قیمت/SL/TP/max hold/contract_size/broker ticket/deal/exit/PnL/costs/net/status)؛ `order_reconciliations.live_order_id` nullable. Alembic upgrade/downgrade؛ شاهد `alembic current` head.
- **2.2** `execute_live_order` در `approvals.py` واقعی شود: گیت (kill switch/approval/account/server/connection/policy) → audit allowed → insert intent با `idempotency_key` unique و commit → adapter.check → adapter.send → update order/trade با ticket/deal → reconcile. اگر send timeout/خطای نامشخص: status `unknown` + reconciliation، **بدون** resend؛ retry ممنوع تا resolve. اگر approval/gate رد شود: attempt denied و بدون تماس بروکر.
- **2.3** حذف ID ساختگی؛ `order_id`/ticket واقعی یا local request id + ticket. هر دو path (check/send) باید لاگ/request/response کد داشته باشند (بدون رمز/کد دمو).
- **2.4** تستها: بدون approval → بدون تماس بروکر؛ kill switch/policy mismatch/account mismatch → denied؛ success → یک order و یک trade با ticket؛ duplicate idempotency → هیچ send دومی؛ timeout → unknown و retry بسته. بهروزرسانی تستهای استواب (`test_execution_reconcile.py`/ `test_live_gate.py`) تا رفتار fake را تأیید نکنند.

### فاز ۳ — worker واقعی (حدود ۱–۲ ساعت)

- **3.1** `backend/workers/live_runtime.py`: حلقهٔ cycle با قفل `live-runtime`، sync bars از MT5، تولید signal بههمراه `OrderRequest`، sizing با **equity واقعی حساب** (نه 10000) در هر cycle/شروع، اعمال سقفهای live، و فراخوانی سرویس execution. اگر `paper_only`/`live_demo`/approval فعال نباشد، cycle fail-closed.
- **3.2** خروجها: SL/TP هنگام send به بروکر داده شود؛ monitor positions و close با `order_close` برای SL/TP/max hold؛ برای partial/closed، حجم/قیمت/کمینه/swap/commission را از deal/position بخوان و پوزشن داخلی را بهروز کن (فرمول بازسازی نکن).
- **3.3** گیت هر cycle/order: kill switch، demo-only، approval، سقف حجم/پوزیشن/زیان روزانه، session/short/stop-validation. دلیل رد را log/metric.
- **3.4** CLI: `--once` برای smoke، `--interval`، `--lock-key live-runtime`، `--max-open-positions`، `--max-volume`؛ لاگ JSON و بدون نوشتن جدول paper.
- **3.5** تستها: sizing با equity کم/سقف، رد بدون approval، kill switch، و اینکه cycle live هیچ نوشتنی در paper tables نکند (spy/assert).

### فاز ۴ — تأیید (approval) (حدود ۴۵ دقیقه)

- **4.1** `connection_fingerprint` پایدار (مسیر ترمینال/login/server/معرف نصب) در adapter/settings؛ همان مقدار در `ExecutionContext`/`LiveApproval`.
- **4.2** `scripts/approve_live.py` (یا endpoint ادمین): حساب/سرور/connection/policy را چاپ کند، سقفها را نشان دهد، سپس تأیید تایپی `DEMO-LIVE` و `save_approval` + `LiveApprovalEvent` (actor/reason). برای سرور غیردمو، بدون یک flag صریح رد شود.
- **4.3** چرخهٔ revoke/rotate: revoke موجود؛ هر تغییر معنادار پالیسی → policy hash جدید → approval قبلی غیرفعال/اعتبارسنجی نشود؛ مستندسازی مرحلهٔ تجدید تأیید.
- **4.4** تستها: connection/server/policy نادرست رد؛ تکراری save no-op و بدون رویداد تکراری؛ رویداد audit وجود دارد.

### فاز ۵ — همترازی/نامشخص (تکمیل شد)

- **5.1** resolution job: lookup بروکر بر اساس magic/comment/زمان/نماد؛ یک deal/order → bind ticket/deal و filled/rejected/cancelled؛ چند نتیجه → ambiguous/unknown؛ هیچ چیزی را حدس نزن. **تکمیل شد:** `app/services/live_resolution.py` با `resolve_live_order`/`resolve_live_trade`/`resolve_live_state`؛ position/deal، pending order، ambiguous، partial و no-fill را تفکیک میکند.
- **5.2** timeout/خطای شبکه → `unknown` + block retry برای symbol/strategy تا manual/자동 resolve؛ CLI resolution با دلیل و actor. **تکمیل شد:** `scripts/resolve_live.py --all/--order-id/--trade-id` (فقط خواندن/بهروزرسانی دفتر، بدون send) و فراخوانی هر cycle پیش از exits در `live_runtime.run_cycle`؛ `unknown`/pending/ambiguous retry را بسته میکند.
- **5.3** تستها: timeout→unknown→resolve بدون send دوباره؛ already_closed دوباره بسته نشود؛ partial fill حجم درست. **تکمیل شد:** ۸ تست `test_live_resolution.py` (fill/position+deal، partial، no-fill، pending، broker-side close، ambiguous، already_closed، full state) سبز؛ full suite/ruff/compile سبز؛ CLI smoke `--all` با 0 order/0 trade و exit 0 بدون هیچ send.
- محدودیت: فاز ۷ (پذیرش/rollout/integration سفارش زنده/دستی) باز است؛ فاز ۶ بسته؛ resolution دفتر را همتراز میکند و داشبورد از جداول live میخواند، اما پوزیشن/سفارش بروکر را به داشبورد نمیرود.

### فاز ۶ — مشاهده/داشبورد (تکمیل شد)

- **6.1** endpoint/status از جدولهای live (orders/trades/approvals/kill switch) بدون تماس مستقیم MT5 از API؛ worker snapshot/state را بنویسد. **تکمیل شد:** `GET /api/live/dashboard` فقط-read-only؛ counts/alerts/orders/trades/approvals/kill switch؛ بدون MT5/ارسال؛ ۳ تست backend.
- **6.2** کارت داشبورد با برچسب «live/demo» و تمایز از paper؛ اگر scope نشد، دستکم صفحهٔ ops/logs. **تکمیل شد:** صفحهٔ `/live-dashboard` + route/nav، برچسب live/demo، هشدارها/کارتها/جدول سفارش/معامله/تأیید و لینک به گیت زنده؛ paper جدا و صریح.
- **6.3** تست/build اگر UI تغییر کند. **تکمیل شد:** full backend suite exit 0، web 16/16 و build سبز، ruff/compile/checker سبز؛ localStorage shim در setup برای محیط تست؛ هیچ سفارش/تغییر paper نبود.
- محدودیت: فاز ۷ (پذیرش/rollout/integration سفارش زنده/دستی) باز است؛ dashboard دفتر را نشان میدهد، نه وضعیت لحظهای بروکر.

### فاز ۷ — پذیرش دمو و rollout (دستی/۲–۴ ساعت)

- **7.1 Shadow:** live worker با `shadow=true` فقط signal/order موردنظر را log کند و send نکند؛ N چرخه/۲۴ ساعت؛ مقایسه با paper؛ شاهد: هیچ order بروکر/DB live تغییری نکرده. **shadow mode پیادهسازی/تست شد:** `Settings.live_shadow`/`.env.example`/CLI `--shadow`، gate اختصاصی `shadow_mode`، حذف resolution/exits در shadow و لاگ `shadow_order_planned`؛ ۲ تست `test_runtime_live.py` (بدون send/check/ledger و gate) سبز؛ full suite/ruff/compile سبز. با این حال ۲۴ ساعت مشاهده/مقایسهٔ paper و اجرای واقعی shadow دستی/مانوال است؛ ۷.۲+ باز.
- **7.2 یک سفارش دستی:** حجم کوچک (مثلاً ۰.۰۱) با تأیید صریح؛ `order_check`/send؛ شاهد ticket/position/SL/TP در MT5 و رکورد live/trade در DB؛ سپس manual close و تأیید flat. اگر mismatch، توقف و تحقیق. **ابزار پیادهسازی شد:** `scripts/send_live_demo.py` با dry-run پیشفرض و `--send-one --confirm DEMO-LIVE`؛ گیرهٔ config `paper_only`/`live_demo`/`live_approval_enabled`/`shadow`، بررسی approval/account/server/connection/policy/kill/limits، replay بدون send جدید، بدون retry کور و بدون auto-close؛ شش تست (dry-run بدون broker، تأیید دقیق، send/replay/revoke، kill switch، connection mismatch، paper-only block) سبز. اجرای واقعی با ترمینال/دمو، ticket/position/SL/TP، manual close/flat و integration همچنان با تأیید/terminal/انسان است.
- **7.3 خودکار کوچک:** فقط یک نماد/TF، حجم ثابت کوچک، حداکثر ۱ پوزیشن، سقف زیان روزانه؛ اجرا و پایش؛ تست kill switch/revoke.
- **7.4 drills:** reject حجم نامعتبر، timeout/unknown (شبیهسازی)، revoke approval، kill switch؛ بررسی نبود send تکراری و بستن/flat در صورت نیاز. **پوشش تستی:** `test_live_execution` (duplicate/timeout/invalid volume/partial)، `test_approval_cli` revoke، `test_execution_gate`/runtime kill، و `test_live_exit_closes_trade_and_order` (fake broker close/order closed) سبز؛ close/flat واقعی با ترمینال/دمو integration/دستی باقی است.
- **7.5 acceptance:** همهٔ معیارها؛ گسترش فقط بعد از تأیید؛ اگر شک، برگشت به shadow/paper.

### فاز ۸ — مستندات/commit (۳۰ دقیقه)

- **8.1** ADR/runbook/rollback/approval checklist؛ plan/lesson بهروز؛ commit جدا برای adapter/execution/worker/config/docs. ADR/rollback/approval: `docs/live-rollout-and-rollback.md` اضافه شد؛ plan/lesson/runbook بهروز میشد؛ commit.
- **8.2** `git status` تمیز، suite/ruff/build سبز، و یادداشت اینکه live demo فقط با approval فعال و سقفها اجرا میشود. **تکمیل شد:** commit `760af27`؛ status تمیز؛ full non-integration exit 0؛ ruff/compile/checker سبز؛ web build/test 16/16 سبز؛ live demo فقط با approval فعال/terminal/limits و تأیید صریح.

## ۵) دستورات تأیید (model commands)

```
cd "D:/Nojom mali/robat metatreder5/AI Smart Tred MT5"
.venv/Scripts/python.exe -m pytest backend/tests -m "not integration" -q
ruff check ml backend/app backend/tests backend/migrations scoring.py scoring_separation.py
.venv/Scripts/python.exe -m compileall -q backend backend/workers
cd backend && ..\.venv\Scripts\python.exe -m alembic -c alembic.ini upgrade head && ..\.venv\Scripts\python.exe -m alembic -c alembic.ini current
cd .. && npm run build --prefix web && npm test --prefix web
.venv/Scripts/python.exe -m pytest backend/tests/test_live_resolution.py -q
.venv/Scripts/python.exe -m pytest backend/tests/test_live_dashboard.py -q
.venv/Scripts/python.exe -m pytest backend/tests/test_runtime_live.py -q
.venv/Scripts/python.exe scripts/resolve_live.py --all --actor desk --reason "smoke"
npm test --prefix web
npm run build --prefix web
```
Expected: exit 0؛ تستهای جدید سبز؛ alembic head؛ build/test سبز. برای integration دمو، اسکریپت جدا با `--dry-run` اول و `--send-one` با `--confirm DEMO-LIVE`؛ خروجی باید ticket/volume/SL/TP/position و status DB را نشان دهد.

## ۶) معیارهای پذیرش (demo)

- یک order market با حجم کوچک در MT5 دمو ساخته میشود و ticket/deal در DB/تسویه بسته میشود؛ SL/TP در ترمینال دیده میشود.
- پوزیشن/سفارش live در داشبورد/ops با برچسب live/demo دیده میشود؛ paper دستنخورده میماند.
- بدون approval/kill switch/policy mismatch → سفارش ارسال نمیشود و attempt denied ثبت میشود.
- timeout/ambiguity → unknown و retry بسته؛ resolution بدون send دوباره؛ already-closed دوباره بسته نمیشود.
- revoke approval → سفارش جدید رد؛ kill switch → همهٔ مسیرهای live بسته.
- shadow → هیچ send/رکورد live؛ یک سفارش دستی؛ سپس خودکار کوچک؛ همه با لاگ/شاهد.
- rollback: revoke + kill switch + stop worker + بستن پوزیشنهای دستی/برنامهنویسیشده؛ بدون اثر جانبی روی paper/DB اصلی (بکاپ).

## ۷) ریسکها/محدودیتها و سؤالهای باز

- **Netting/hedging:** حالت حساب را بررسی کن؛ فاز ۱ برای netting (یک پوزیشن به ازای نماد) طراحی شود؛ hedging/چند پوزیشن بعدی. اگر دمو hedging است، مدل پوزیشن/تسویه باید تغییر کند.
- **Market فقط:** فاز ۱ limit/both/pending را پشتیبانی نمیکند؛ این را صریح رد/محدود کن. pending/ expiry/ cancel فاز بعد.
- **Partial/requote/slippage/commission/swap:** sizing محافظهکارانه، deviation محدود، ثبت costهای بروکر؛ فرض full fill نکن.
- **مالکیت ترمینال:** یک پروسهٔ owner؛ برای دمو live، worker paper را متوقف/بدون sync؛ API نباید MT5 order/account صدا بزند.
- **Comment/magic:** magic ثابت + comment کوتاه/یکتا؛ محدودیت طول comment و جستوجو؛ جلوگیری از کلید تکراری.
- **Policy hash:** افزودن فیلد/سقفها hash را عوض میکند؛ approval تجدید لازم است؛ مستند کن.
- **Migration/backfill:** جدولهای جدید بدون اثر روی paper؛ downgrade ایمن؛ بکاپ.
- **تستهای استواب:** رفتار fake را به real/adapter-injected تغییر بده؛ تستهای واقعی ترمینال opt-in/دستی، نه در suite پیشفرض.
- **دمو ≠ لایو:** هیچ مسیری برای سرور غیردمو بدون تأیید صریح/allowlist؛ این پلان تولید/سرپروری را پوشش نمیدهد.
- **سقفها:** مقادیر حجم/زیان روزانه/پوزیشن با کاربر/ops تأیید شود؛ پیشنهاد اولیه ۰.۰۱/۱٪/۱.
- **دوسطحی/ترتیب:** rollout shadow → manual → tiny auto؛ هر مرحله قفل acceptance.
- **دو worker فعلی:** پیش از live یکی را حذف/مالک را یکدست کن؛ وگرنه همپوشانی sync/lock.

## ۸) غیرهدفها

حساب لایو/سرپروری، limit/pending orders، hedging چندپوزیشنی، تغییر استراتژی/ML، افزایش خودکار سرمایه، و اجرای خودکار بدون تأیید/سقف.

## ۹) ترتیب پیشنهادی اجرا

فاز ۰ → ۱ → ۲ → ۳ → ۴ → ۵ → ۶ → ۷ (shadow/manual/tiny) → ۸. فازهای ۱–۵ کد/تست دارند؛ ۷ مستلزم تأیید دستی و محیط دمو است. هیچ مرحلهٔ live واقعی قبل از acceptance فاز ۷ و approval فعال شروع نشود.