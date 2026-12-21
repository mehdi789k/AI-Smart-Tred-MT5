# Lesson: dashboard pattern pass and i18n key drift (2026-12-21)

- date: 2026-12-21
- task: dashboard refresh based on public trading-dashboard patterns; overview KPI/data-health/status UI; i18n guard
- outcome: success
- evidence: `npm test --prefix web` → 24 passed (4 files), exit 0; `npm run build --prefix web` → exit 0 (tsc + vite); real-browser walk at http://127.0.0.1:4173/overview → paper banner, 6 KPI cards, data-health panel (10/14 stale rows, 9 alerts), candle chart with 200 SVG nodes on H1, English switch shows "Data & ops health"/"paper simulation"; commit eb03fd5. No backend/live/production change.
- root_cause: the overview had no data-freshness/provenance/status layer and a dead mobile "menu" label; tsc/build do not check i18n key coverage, so a new `t("nav.ops")` in fa only produced a runtime fallback warning (missing in en) until a catalog test was added.
- lesson: for dashboard work, add a provenance banner (paper vs broker), a data/ops health panel (stale rows, worker, backup, disk, api errors, alerts), tone-coded KPI cards and status badges; fix dead navigation instead of adding a cosmetic label. Add a source-scan i18n test (or CI key check) because TypeScript/build cannot see missing dictionary keys. Keep chart/data libraries dependency-free when the project already ships custom SVG charts.
- action: added `web/src/components/KpiCard.tsx`, `DataHealth.tsx`, `StatusBadge` in `ui.tsx`, reworked `Overview.tsx` (6 KPIs, health panel, timeframe selector, badges), `Layout.tsx` (grouped nav + working drawer), `i18n.tsx` keys, `i18n.test.ts` catalog scan, smoke assertions for the health panel and drawer; docs and lesson; commits eb03fd5 (code) and the follow-up docs/lesson commit.
- status: applied
- review: self/2026-12-21; 24 web tests, production build, real-browser read-only walk (paper data, no orders), i18n catalog test. Real-browser authenticated walk for other routes not repeated; no live/order/production action.