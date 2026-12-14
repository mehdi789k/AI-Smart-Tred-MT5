# اکوسیستم اسکیل/اجنت و یادگیری مستمر

این سند نقشهٔ عملیاتی است. اسکیلها «روش/قاعده» هستند، کارت اجنتها «نقش/دامنه/محدودیت» هستند، `.hermes/learning` «حافظهٔ تجربه» است، و `scripts/check_hermes_project.py` «نگهبان سازگاری» است.

## ۱. اصول

- **اسکیل** = رویهٔ تخصصی برای یک دامنه/قابلیت؛ بارگذاری وقتی مرتبط است، نه برای هر کار.
- **کارت اجنت** = نقش اجرا/بازبینی/یادگیری با دامنهٔ write/guardrails؛ نه کپی اسکیل.
- **Lesson** = تجربهٔ یک task/شکست/تغییر با evidence و action؛ بدون اقدام، فقط one-off/log.
- **Checker** = frontmatter/فیلد/مرجع/مسیر ماشینمحلی/AGENTS را بررسی میکند؛ سبز شدن checker اثبات کارکرد کد نیست.
- **یادگیری = اقدام**؛ قاعده/تست/مستند/اسکیل/اجنت را بهروز کن، نه فقط یادداشت.
- یادگیری نباید gate/تست/امنیت/ریسک را ضعیف کند.

## ۲. اسکیلهای پروژه

| اسکیل | زمان/دامنه | خروجی/محل |
|---|---|---|
| `project-evolution-loop` | چرخهٔ یادگیری، ترویج/retire، checker | `.hermes/skills/project-evolution-loop/` |
| `project-file-organization` | دستهبندی/جابهجایی/مرجع فایل در هر task/فاز/پروژه | `.hermes/skills/project-file-organization/` |
| `mt5-data-ingest` | adapter/time/UTC/fetch/upsert/watermark/freshness/کیفیت داده | `.hermes/skills/mt5-data-ingest/` |
| `mt5-strategy-backtest` | registry/بدون look-ahead/هزینه/contract size/metrics/optimizer/apply/scoring | `.hermes/skills/mt5-strategy-backtest/` |
| `mt5-ml-provenance` | features/labels/split/artifact/registry/schedule/provenance/OOS | `.hermes/skills/mt5-ml-provenance/` |
| `mt5-risk-execution` | sizing/reset/settings/paper/live gate/kill switch/reconcile/E2E | `.hermes/skills/mt5-risk-execution/` |
| `mt5-dashboard-i18n` | صفحات/فرم/API client/build/tsc/smoke/fa-en/RTL | `.hermes/skills/mt5-dashboard-i18n/` |
| `mt5-backup-ops-logs` | backup/manifest/retention/staging restore/logs/runbook | `.hermes/skills/mt5-backup-ops-logs/` |

> اسکیلها project-local هستند (`<project>/.hermes/skills`) و در session جدید داخل repo لود میشوند. `hermes skills list` profile ممکن است نشان ندهند؛ trust پروژه و وجود فایل مرجع است.

## ۳. کارتهای اجنت

| کارت | نقش | دامنه/موارد | محدودیت |
|---|---|---|---|
| `orchestrator` | برنامه/کارت task/واگذاری/یکپارچهسازی/گزارش | فاز/scope/تعارض/مسیر | کد/تست/تصمیم مالی-امنیت |
| `implementer` | اجرای یک تکه با TDD/کمینه/commit | کد/تست/مستند مالک task | gate/تست/امنیت/ریسک را تغییر نمیدهد |
| `verifier` | baseline/suite/build/acceptance/شاهد/gate-removal | بازبینی اجرا | کد تولیدی/gate بدون درخواست |
| `security-risk-reviewer` | بازبینی read-only امنیت/ریسک | راز/auth/SQL/gate/کد آزاد/test integrity | ویرایش فقط با درخواست |
| `mt5-domain` | دامنهٔ MT5: adapter/ingest/strategy/backtest/ML | کد/تست/مستند فنی | live/gate/امنیت؛ integration honest |
| `dashboard-ops` | dashboard/i18n/RTL + backup/ops/logs/runbook | web/ترجمه/مستند عملیات | restore production بدون تأیید |
| `learner` | تجمیع/ترویج/retire دانش/بهروزرسانی map/checker | learning/docs/skills/AGENTS/plan | کد/گیت/تست بدون تأیید |

## ۴. چگونگی ترکیب

1. **orchestrator** کارت task/معیار پذیرش/اجانت/اسکیل/مالکیت فایل/بحرانها را تعیین میکند.
2. **implementer** با اسکیل دامنه + کارت implementer کد/تست/مستند را میسازد (TDD برای رفتار).
3. **verifier** baseline/suite/build/acceptance/شاهد را بررسی میکند؛ اگر gate/تست/امنیت مشکوک است، به **security-risk-reviewer** میدهد.
4. **learner** پس از task/فاز lessonها را تجمیع/ترویج/retire میکند و checker را اجرا میکند.
5. **orchestrator** یکپارچه/گزارش/بلوک وضعیت (paper/live، armed، sync، پوزیشن، بکاپ، تست/build، blockers).

موازیسازی: فقط کار مستقل/بدون تغییر قرارداد/مigration مشترک؛ هر کارت مالک فایل/محیط خودش؛ یکپارچهسازی با یک مالک. اگر همپوشانی write هست، ترتیبی یا شاخه/worktree جدا.

## ۵. چرخهٔ یادگیری (خلاصه)

`Observe → Capture → Diagnose → Decide → Apply → Verify → Promote/Retire → Report`

- **Capture:** `.hermes/learning/<date>-<slug>.md` با فیلدهای `TEMPLATE.md` (date/task/outcome/evidence/root_cause/lesson/action/status/review).
- **Decide:** تکرار ~۲ بار یا impact بالا → promote؛ یکبارمصرف → log/none+one-off؛ قاعدهٔ غلط → اصلاح قاعده/اسکیل/تست.
- **Apply:** کمترین تغییر؛ اسکیل موجود > اسکیل جدید؛ تغییر رفتار task/test جدا.
- **Verify:** `python scripts/check_hermes_project.py`؛ suite/build اگر کد/مستند اجرایی.
- **Promote/Retire:** اسکیل > AGENTS > پلن/ADR > مستند > تست؛ اسکیل/کارت کهنه/بیهوده حذف/archive.
- **Report:** چه یاد گرفتیم/چه اقدام کردیم/چه چیزی ناتیفای.

**Cadence:** هر task (log کوتاه) → هر فاز (مرور/ترویج/بهروزرسانی map) → هر release/فصل (مرور اسکیل/کارت/SLO/مستند) → هر شکست بزرگ (diagnose/action).

## ۶. قواعد ترویج/retire

- تکرار ~۲ بار در فاز/پروژه یا impact بالا (مالی/ریسک/امنیت/داده/restore production) → promote.
- lesson یک‌بارمصرف/موقت → log یا one-off؛ اسکیل دائمی نساز.
- اسکیل: `description` ≤ ۶۰/نقطه، `name` با پوشه، `platforms`، بدون مسیر ماشینمحلی؛ body ~۱۰۰-۲۰۰ خط یا `references/`.
- کارت اجنت: role/scope/writes/guardrails/output؛ دامنهٔ write همپوشانی نداشته باشد.
- هر قاعده/اسکیل باید قابل راستیآزمایی باشد (command/check/test) یا صریحاً guideline.
- gate/تست/امنیت/ریسک برای یادگیری/سبز کردن حذف/ضعیف نشود.

## ۷. دستورهای عملیاتی

```bash
# بررسی سازگاری اسکیل/کارت/lesson/AGENTS
python scripts/check_hermes_project.py

# trust پروژه برای لود project skills در session جدید (اگر لازم/تغییر پیدا کرد)
hermes skills trust "D:/path/to/project"

# وضعیت git/commit فقط فایلهای task
git status --short
git diff --name-status
git diff --check
```

- `hermes skills list` profile ممکن است project skills را نشان ندهد؛ trust/وجود فایل/چکش evidence است.
- بعد از افزودن/تغییر اسکیل/کارت/lesson: checker را اجرا کن؛ اگر کد/مستند اجرایی تغییر کرده، suite/build.
- commit فقط فایلهای task؛ تغییرات بیرونی/فایل تولیدی/داده/بکاپ/راز جدا یا گزارش.

## ۸. نقشهٔ فایلها

```
.hermes/
  skills/
    project-evolution-loop/SKILL.md
    project-file-organization/SKILL.md
    mt5-data-ingest/SKILL.md
    mt5-strategy-backtest/SKILL.md
    mt5-ml-provenance/SKILL.md
    mt5-risk-execution/SKILL.md
    mt5-dashboard-i18n/SKILL.md
    mt5-backup-ops-logs/SKILL.md
  agents/
    orchestrator.md
    implementer.md
    verifier.md
    security-risk-reviewer.md
    mt5-domain.md
    dashboard-ops.md
    learner.md
  learning/
    README.md
    TEMPLATE.md
    <date>-<slug>.md
scripts/
  check_hermes_project.py
docs/
  agent-ecosystem.md
  scaling-and-agents.md
AGENTS.md
```

## ۹. تلههای رایج

- اسکیل/کارت برای هر تغییر کوچک؛ انبار بیهوده.
- lesson بدون action/تست/مستند؛ یادداشتِ بی‌فایده.
- تکرار اسکیل/کارت بهجای بهروزرسانی.
- checker سبز اما gate/تست/مستند/کد نادرست.
- project skill در session فعال دیده نشود (کش/لود)؛ با trust/سشن جدید/وجود فایل بررسی کن.
- ادعای «یاد گرفتن» بدون artifact/commit/evidence.
- تغییر رفتار/گیت/تست زیر برچسب «یادگیری».

## ۱۰. Verification

- `python scripts/check_hermes_project.py` سبز.
- هر اسکیل frontmatter/نام/توضیح/platforms معتبر؛ هر کارت اجنت headingها؛ هر lesson فیلدها/action.
- اگر کد/مستند اجرایی/تست تغییر کرده: suite/build سبز یا شکست/ناتیفای با دلیل.
- گزارش: اسکیل/کارت/lessonها/ترویج/retire/commit/ناتیفای.