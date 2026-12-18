# ADR: rollout و rollback روی حساب دمو (۲۰۲۶-۱۲-۱۸)

- وضعیت: طرح/کد برای rollout پذیرفته است؛ اجرای زندهٔ دمو با تأیید انسانی/ترمینال و approval فعال منتظر است.
- دامنه: حساب دمو `91570948` / `LiteFinance-MT5-Demo`؛ نه حساب لایو/سرپروری.
- تصمیم: `shadow` → یک سفارش دستی ۰.۰۱ → خودکار کوچک. هیچ سفارشی بدون approval فعال، kill switch خاموش و binding حساب/سرور/اتصال/policy ارسال نمیشود. paper جدا میماند.
- معیار: market-only، netting، حداکثر ۱ پوزیشن، حجم ۰.۰۱، سقف زیان روزانه ۱٪؛ limit/pending/hedging/چندپوزیشنی در این rollout پشتیبانی نمیشود. ارزش پایانی سقفها با کاربر/ops تأیید شود.
- جانشین/بزرگتر: اجرای بدون گیت، ارسال بدون approval، ترکیب paper/live، یا بازکردن pending/hedging؛ هر کدام این ADR را دور میزند.
- پیامدها: shadow بدون send/رکورد live جدید؛ manual با confirmation؛ auto فقط پس از acceptance؛ kill switch/revoke/unknown/retry کور؛ resolution از state بروکر بدون send؛ rollback با revoke+kill+stop+close/verify flat+backup.
- پذیرش: یک market order کوچک با ticket/deal/position/SL/TP در دمو و رکورد live/trade در DB، سپس close و flat؛ بدون mismatch؛ بدون approval/kill/policy mismatch ارسال نمیشود؛ shadow/unknown/duplicate/revoke/kill/invalid volume با تست/شاهد؛ paper دستنخورده.
- rollback: approval را revoke، kill switch را فعال، worker را stop، پوزیشنهای دستی/برنامهنویسیشده را با تأیید انسانی بست و flat را verify کن؛ اگر DB corrupted بود از backup تستشده/ staging restore استفاده کن؛ paper/DB اصلی را بدون برنامهنویسی تغییر نده. close/flat واقعی با ترمینال/دمو هنوز integration نشده است.
- محدودیتها: `MT5Live` در این build `order_close` ندارد و close با DEAL/position ساخته میشود؛ close/flat واقعی نیازمند integration دمو است. shadow/۲۴ ساعت و manual/tiny با تأیید/terminal مانده است. `scripts/send_live_demo.py` dry-run/one-time/replay/revoke را با fake و SL/TP الزامی/side-aware/volume policy (commit 8939f79) تست کرده و real terminal/close/flat را integration/دستی باقی میگذارد؛ auto-close/retry ندارد. دمو ≠ لایو؛ this plan production/supervision را پوشش نمیدهد.
- شاهد: full non-integration exit 0؛ shadow/resolution/dashboard/execution gate tests سبز؛ ruff/compile/checker سبز؛ migration 0021 با backup و head؛ launcher checks؛ هیچ سفارش live ارسال نشده.
- باز: ۷.۲/۷.۳ اجرا/acceptance، ۲۴ ساعت shadow/مقایسهٔ paper، تأیید نهایی سقفها، graceful shutdown/reboot/elevated و close/flat واقعی.

## Approval checklist برای یک سفارش دستی

- [ ] ترمینال/account `91570948` / `LiteFinance-MT5-Demo` روشن و owner یکی است؛ connection fingerprint ثبت شده.
- [ ] approval فعال با account/server/connection/policy دقیق؛ revoke قبلی/کالیبراسیون بررسی شده.
- [ ] kill switch خاموش؛ `PAPER_ONLY`/`LIVE_DEMO`/approvalها مطابق قصد؛ limits ۰.۰۱/۱/۱.
- [ ] حجم/سطوح SL/TP/side/strategy/magic/request-id تأییدشده؛ حجم نامعتبر/محدودیت/بالاتر از سقف رد میشود.
- [ ] بکاپ/backup قبل از تغییر DB/rollout؛ شاهد ticket/deal/position/SL/TP و رکورد DB.
- [ ] تأیید صریح operator برای این سفارش؛ بدون تأیید فقط dry-run/observation.

## Rollback عملیاتی

1. `python scripts/approve_live.py --revoke <id> --actor <operator> --reason "<reason>"` (یا revoke در API).
2. kill switch را فعال کن؛ worker را `--stop` کن؛ ترمینال/پروسهها را یکدست کن.
3. پوزیشن/سفارشهای باقیمانده را با تأیید انسانی ببند؛ flat را از MT5 و DB چک کن؛ اگر mismatch، توقف و تحقیق.
4. اگر داده/مigration آسیب دیده، از backup تستشده/ staging restore استفاده کن؛ paper را جدا نگه دار.
5. برگشت به shadow/paper؛ acceptance/rollout را از نو بررسی کن.