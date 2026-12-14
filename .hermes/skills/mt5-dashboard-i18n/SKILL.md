---
name: mt5-dashboard-i18n
description: داشبورد وب با فارسی/انگلیسی و RTL.
version: 0.1.0
author: Mehdi Karimiyan, Hermes Agent
license: MIT
platforms: [windows]
metadata:
  hermes:
    tags: [mt5, dashboard, react, typescript, i18n, rtl]
---

# داشبورد وب و بومیسازی

## When to Use

- فاز P8: اسکلت/احراز هویت/چیدمان، overview/نمودار/پوزیشن/سفارش، استراتژی/کد/بکتست/بهینهسازی، ML/امتیاز/ریسک/سرمایه، لاگ/بکاپ/تنظیمات، fa/en/RTL.
- هر تغییر صفحه/فرم/API/client/ترجمه/جهت.
- **Not for:** منطق ریسک/اجرا/بکاپ سمت سرور (اسکیلهای مربوطه)؛ فقط اتصال/رابط را.

## Prerequisites / Read First

- پلن/architecture، API contract/OpenAPI اگر موجود، `i18n` fa/en، تم/RTL، تست build/smoke.
- Baseline `npm run build --prefix web`/tsc و تستهای API؛ شکستهای پیشین.
- بدون راز/کلید API در فرانت؛ بدون تماس مستقیم با بروکر/DB از مرورگر.

## Procedure

1. **اسکلت:** Vite+React+TS+Tailwind (یا معادل پروژه)؛ routing/layout سایدبار/نوار؛ صفحات پیشنمونه؛ auth/session/role؛ API client با خطا/بارگذاری/خالی. بدون راز در فرانت.
2. **Overview:** equity/drawdown، وضعیت ریسک/آپ/آپدیت داده، سفارشهای باز/تاریخی؛ نمودار candlestick/equity؛ بهروزرسانی زنده (SSE/polling) با حالت خطا؛ فیلتر نماد/زمان. بعد از تغییر داده، reload کامل (navigate away/back) تا view کششده دوباره بگیرد.
3. **استراتژی/کد/بکتست:** لیست/ساخت/ویرایش/نسخهها/دانلود/آپلود کد؛ Monaco/editor؛ پارامترها؛ اجرای بکتست با payload کامل (نه فیلد گمشده)؛ نتایج/معاملات/CSV/حذف؛ بهینهسازی پیشنمایش/apply. diff نسخهها. بدون اجرای کد در مرورگر.
4. **ML/امتیاز/ریسک:** لیست مدل/آموزش/متریک/پادکشن/artifact؛ صفحهٔ امتیاز با اجزای شفاف؛ ریسک/سرمایه با ریزش دستی (دلیل/actor الزامی) و سقفها؛ نمایش گیت زنده/approval/kill switch با تأیید.
5. **لاگ/بکاپ/تنظیمات:** viewer فیلتر/جستجو/CSV؛ صفحهٔ بکاپ/رستور با manifest/checksum و هشدار staging/production؛ تنظیمات سراسری/نماد/زمان/زبان از API. کلیدهای ترجمهٔ ناقص هشدار/لوگ بده، نه متن انگلیسی خالی/غلط.
6. **i18n/RTL:** پیشفرض fa، انتخاب en؛ `dir`/جایگذاری ارقام/کلیدها؛ تاریخ/عدد/پول با timezone/locale؛ تست snapshot/دستی toggle هر دو زبان و RTL.
7. **Verify:** `npm run build --prefix web`، `npx tsc --noEmit` (اگر پروژه دارد)، smoke با mocked API برای مسیرهای کلیدی؛ دکمهٔ عملیات protected با request body واقعی (interception/mock) چون UI بدون فیلد میتواند 422 بدهد. بدون click live/send/arm در QA.

## Invariants

- راز/کد امنیتی/اطلاعات کارت در فرانت/لاگ فرانت نباشد.
- فرم/بهروزرسانی payload کامل/مقصود؛ partial update نباید فیلد فعال را پاک/کوتاه کند.
- خطاها/422/empty/loading صریح؛ نه صفحهٔ خالی/اسپین بیکنتیجه.
- دادهٔ کهنه/خطا بر گردش کار زنده اثر منفی نگذار؛ وضعیت را نشان بده.
- تغییر داده: reload/full refresh؛ view کششده نه بهعنوان بهروز.
- ریزش/تأیید live/kill switch با تأیید/دلیل/actor؛ بدون آن ارسال نشود.

## Verification

- `npm run build --prefix web`؛ `npx tsc --noEmit` (اگر موجود)؛ smoke مسیرها با mocked API؛ تست RTL/fa-en.
- اگر رفتار/فرم/API تغییر کرده: API test + UI smoke؛ دکمهٔ protected با request body/interception بررسی شود.
- شاهد command→output؛ اگر مرورگر/Playwright موجود نبود، smoke mocked/دستی با «not verified» صادق.
- گزارش: صفحات/فرمها، build/tsc/smoke، ترجمه/RTL، ناتیفای.