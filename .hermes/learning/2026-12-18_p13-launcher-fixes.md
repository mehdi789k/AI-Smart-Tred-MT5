# یادداشت: اصلاح دو باگ در اجراکنندهٔ ویندوز (پیام خروج ۵ و مسیر قدیمی plan)

- date: 2026-12-18
- task: P13 — اصلاح پیام خروج ۵ در `--install` و پویا کردن مسیر plan در `--guide`؛ بازتست گزینه‌ها
- outcome: success
- evidence: `--install` پیش‌فرض بدون elevation → exit 5 با پیام «Install/update complete, but logon registration failed/needs elevation (exit 5).» (قبلًا «Install/update failed» نشان می‌داد)؛ `--install --no-register` → exit 0؛ `--guide` → مسیر به‌روز `2026-12-18_033200-demo-live-adapter-approval.md`؛ `--check` → exit 0 (یک WARN: terminal64 اجرا نشده، چون paper-only است)؛ `--status` → exit 0 (API/web/worker)؛ `--start-live` → exit 3 (terminal64 نیست) و گیت live هم `paper_only` است؛ همه جدول‌های live صفر (بدون سفارش/تأیید/معامله). تست‌ها: ۲۴۴ تست non-integration سبز (۲۷۶ تست collected شامل integration)، ruff سبز، compileall سبز، alembic head 0021، npm test 16/16، npm build سبز، npm audit --omit=dev 0 vulnerability.
- root_cause: در `:InstallCore` خروج ۵ (نصب موفق اما ثبت logon بدون elevation ناموفق) با «failed» بیان می‌شد؛ و `--guide` مسیر یک plan قدیمی (۲۰۲۶-۱۲-۱۶) را هاردکد کرده بود.
- lesson: موفقیت نصب را از موفقیت ثبت logon جدا کن و پیام کاربر را با کد خروج هم‌تراز بگذار (۵ = نصب کامل، ثبت نیازمند elevation)؛ مسیر‌های مستندات را به‌جای هاردکد کردن، آخرین plan/فایل را پویا پیدا کن تا راهنما منسوخ نشود.
- action: fix in `run AI Smart MT5.bat` (پیام exit ۵ و انتخاب آخرین plan در `--guide`) | retested bat options؛ no runtime code change
- status: applied
- review: self/2026-12-18

## جزئیات

- چه اتفاق افتاد: نصب موفق بود اما چون shell elevated نبود، ثبت Task Scheduler با Access denied شکست خورد؛ خروج ۵ درست بود، متن «Install/update failed» گمراه‌کننده بود. همچنین `--guide` به plan قدیمی لینک می‌داد.
- چرا: `Install-Core` فقط RC=0 را موفق می‌دانست و ۵ را failure نشان می‌داد؛ plan مسیر ثابت بود.
- بررسی نشده/ناتیفای: ثبت Task Scheduler با elevation، ری‌بوتم، graceful shutdown، integration سفارش واقعی دمو/لایو (فاز ۷.۲+ به‌توجهی PAPER_ONLY=true و LIVE_DEMO=false و نبود terminal64 بسته است)، بک‌آپ/restore production.
- اقدام بعدی: برای ثبت مجدد logon با elevation اجرا کن؛ برای live دمو طبق plan فاز ۷ (shadow → دستی → خودکار کوچک) با تأیید و سقف‌ها پیش برو؛ این کار با launcher به‌تنهایی انجام نشود.
- commit: d8c7d47 (launcher fix); این یادداشت در کامیت بعدی ثبت شده است.