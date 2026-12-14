---
name: mt5-backup-ops-logs
description: بکاپ، رستور، لاگ و عملیات پروژه.
version: 0.1.0
author: Mehdi Karimiyan, Hermes Agent
license: MIT
platforms: [windows]
metadata:
  hermes:
    tags: [mt5, backup, restore, logging, runbook]
---

# بکاپ، رستور، لاگ و عملیات

## When to Use

- فاز P9: بکاپ full/section/manifest/checksum، retention، رستور staging/production، لاگ ساختارمند/رویدادها، viewer/retention/runbook.
- هر تغییر بکاپ/رستور/لاگ/تنظیمات عملیاتی/alerting.
- **Not for:** منطق ریسک/اجرا (اسکیل `mt5-risk-execution`)؛ فقط پشتیبان/بازیابی/مستند عملیات را.

## Prerequisites / Read First

- پلن/ADR، مدل `backups`/`audit_logs`/جداول رویداد، تنظیمات retention/مسیرها، Fake/DB موقت.
- Baseline تست/build و شکستهای پیشین. رستور production فقط با staging/تأیید/انسان.

## Procedure

1. **بکاپ:** full (`pg_dump -Fc`) و section (schema/core، استراتژی/کد، ML artifacts، uploads، config غیرراز). manifest: نسخهٔ app، Alembic head، تعداد جدولها، checksum، زمان، scope. artifactها در مسیر قابل بکاپ/نسخهدار با checksum. backup ناموفق/خالی manifest کامل نساز.
2. **Retention:** تابع مشترک `prune_backups(keep_days, keep_count)` برای manual و scheduled؛ دستی نباید trim را دور بزند. تست با mtimes صریح: جدید میماند/قدیمی میرود/keep_count رعایت. دو مسیر از یک تعریف.
3. **رستور:** `POST /api/backups/{id}/restore` با mode `staging` پیشفرض؛ DB/مخزن موقت، restore، validate (schema head/شمارش کلیدی/checksum artifact)؛ بعد switch/apply production با تأیید صریح/audit. رستور production بدون تأیید/staging رد. خطا = production دستنخورده. idempotent/retry امن.
4. **لاگ:** structlog JSON با rotation؛ فیلدها: `correlation_id`, `symbol`, `timeframe`, `bar_time`, `strategy_id/version`, `params`, `decision`, `risk`, `order_request_id`, `broker_response`, `reconciliation`. جداول `signal_events`/`order_events`/`decision_events` برای جستجو/داشبورد. بدون راز/API key/کد امنیتی/اطلاعات کارت؛ mask. retention قابل تنظیم.
5. **Viewer/عملیات:** API/UI فیلتر/جستجو/صفحهبندی/CSV؛ retention/پاکسازی؛ `runbook.md` با start/stop/backup/restore/rotate/logs/عیبیابی. متریک/هشدار: تازگی داده، صف/job، دیسک، سن بکاپ/restore. مستندات بهروز.
6. **Verify:** backup manifest/checksum، retention با mtimes، restore staging/validate، production gate، لاگ JSON/بدون راز، viewer API، build web.

## Invariants

- manual و scheduled از یک تابع retention استفاده کنند؛ دستی نباید trim را دور بزند.
- رستور production فقط بعد از staging/validate/تأیید/ audit؛ در غیر این صورت رد.
- خطای restore نباید production را تغییر دهد؛ idempotent/retry امن.
- بکاپ شامل کد/artifact/تنظیمات غیرراز/دیتابیس باشد؛ راز/کد امنیتی در بکاپ/لاگ/archive کافی نیست.
- لاگ بدون راز/اطلاعات حساس؛ retention/حذف با policy/تأیید.
- بکاپ روی همان هاست کافی نیست؛ محل/offsite/رمزنگاری/restore تستشده تصمیم جدا.

## Verification

- `pytest backend/tests/test_backup_manifest.py backend/tests/test_backup_retention.py backend/tests/test_backup_restore.py backend/tests/test_logging.py backend/tests/test_logs_api.py -q` (نامها مطابق پروژه)؛ `npm run build --prefix web` اگر UI/logs تغییر کرده.
- شاهد command→output؛ manifest/checksum/restore staging/production gate؛ اگر production restore اجرا نشد، skip/block با دلیل.
- تغییر ساختار/import: suite/build کامل; گزارش: بکاپ/رستور/لاگ/هشدار، ناتیفای.