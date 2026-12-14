---
name: mt5-ml-provenance
description: یادگیری ماشین leakage-safe با provenance و شواهد OOS.
version: 0.1.0
author: Mehdi Karimiyan, Hermes Agent
license: MIT
platforms: [windows]
metadata:
  hermes:
    tags: [mt5, ml, leakage, provenance, oos]
---

# یادگیری ماشین و provenance

## When to Use

- فاز P5: ویژگی/برچسب/split، آموزش، artifact، registry/promotion، آموزش زمانبندیشده، استنتاج/provenance، مقایسهٔ OOS.
- هر تغییر مدل/ویژگی/برچسب/فیلتر/متریک/artifact.
- **Not for:** منطق استراتژی/بکتست (اسکیل `mt5-strategy-backtest`)، ریسک/اجرا (اسکیل `mt5-risk-execution`).

## Prerequisites / Read First

- پلن/ADR، دادهٔ بکتست/معاملات بستهشده، مدل `ml_models`/`ml_training_runs`/`decisions`، تستهای ML.
- Fake/دادهٔ موقت؛ test به DB زنده/وام وصل نشود.
- Baseline تست/build و شکستهای پیشین.

## Procedure

1. **ویژگی/برچسب/split:** بازده/نوسان/ATR/فاصله از میانگین/سشن/اسپرد/حجم؛ برچسب با افق/هزینه. هیچ ویژگیای آینده/برچسب را نبیند. Split time-series با purge/embargo؛ scaler/انتخاب ویژگی فقط train. تست: جابهجا کردن دادهٔ آینده نباید روی train اثر بگذارد؛ future shuffle؛ purge.
2. **آموزش:** baseline (LogisticRegression/HistGradientBoosting) و در صورت نیاز LightGBM/XGBoost؛ walk-forward/purged CV؛ precision/recall/calibration و مقایسه با baseline. Artifact با metadata: symbol/TF/features/model_type/train range/metrics/schema_version/checksum. سقف حجم در `serialize_model`، نه فقط deserialize/backup؛ بزرگتر => 422 و بدون ردیف.
3. **Registry:** یک مدل فعال برای هر (symbol, timeframe)؛ تاریخچه غیرقابل تغییر؛ promotion با معیار/تأیید (manual/policy)؛ feature schema mismatch 422؛ تداخل symbol/TF رد؛ شکست آموزش نباید مدل فعال را پاک کند.
4. **زمانبندی:** شرط کفایت داده/معامله، قفل، idempotent، restart/resume، لاگ `ml_training_runs`; دو اجرا پشتسرهم فقط یک اثر/نسخه لازم؛ قفل همزمان؛ مدل فعال در شکست دستنخورده.
5. **استنتاج/provenance:** پیشبینی با نسخهٔ فعال؛ خروجی side/score/confidence/reason؛ در decisions ستونهای `ml_side/ml_reason/ml_evaluated/model_id/model_version`. بدون مدل/ناموفق: `ml_evaluated=false` و `ml_filtered` (نه `ml_disagreed`). ردیف قدیمی بدون provenance شاهد اختلاف حساب نشود.
6. **ارزش:** بکتست strategy-only vs strategy+ML با همان داده/هزینه/سیاست؛ مقایسه n/net/expectancy R/DD. اگر دقت OOS نزدیک ۵۰٪ یا بهبود نبود، ML را فیلتر تأیید نکن. گزارش sim vs live؛ ML جای ریسک را نمیگیرد.

## Invariants

- هیچ leakage/look-ahead در ویژگی/برچسب/split/scaler/انتخاب ویژگی.
- سقف حجم artifact در serialize/test؛ آموزش بزرگ بدون ردیف/مدل.
- یک مدل فعال برای هر symbol/TF؛ promotion/نسخه/تاریخچه شفاف.
- provenance روی هر تصمیم؛ بدون آن، ردیف تاریخی شاهد اختلاف نیست.
- ML فقط فیلتر/وزندهنده است؛ مدیریت ریسک/گیت زنده جدا.
- promotion با شواهد OOS/تأیید؛ بدون شواهد، فعال/ترویج نشود.

## Verification

- تستهای leakage/split/train size/registry/promotion/scheduler/provenance/value.
- `pytest backend/tests/test_ml_no_leakage.py backend/tests/test_ml_train.py backend/tests/test_ml_model_registry.py backend/tests/test_ml_scheduler.py backend/tests/test_ml_decision_provenance.py backend/tests/test_ml_value.py -q` (نامها مطابق پروژه).
- شاهد command→output؛ artifact/checksum/size؛ integration live skip با دلیل. تغییر ساختار/import: suite/build کامل.
- گزارش: مدل/نسخه/متریک/OOS/provenance، چه چیزی ترویج/رد شد، ناتیفای.