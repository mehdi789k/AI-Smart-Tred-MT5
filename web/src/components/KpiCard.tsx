import type { ReactNode } from "react";

export type KpiTone = "neutral" | "positive" | "negative" | "warning" | "info";

const tones: Record<KpiTone, string> = {
  neutral: "border-slate-700",
  positive: "border-emerald-700/60",
  negative: "border-rose-700/60",
  warning: "border-amber-700/60",
  info: "border-sky-700/60",
};

const valueTones: Record<KpiTone, string> = {
  neutral: "text-slate-100",
  positive: "text-emerald-300",
  negative: "text-rose-300",
  warning: "text-amber-300",
  info: "text-sky-300",
};

const accentBars: Record<KpiTone, string> = {
  neutral: "bg-slate-600",
  positive: "bg-emerald-400",
  negative: "bg-rose-400",
  warning: "bg-amber-400",
  info: "bg-sky-400",
};

export function KpiCard({
  label,
  value,
  footer,
  tone = "neutral",
  trend,
  spark,
}: {
  label: string;
  value: ReactNode;
  footer?: ReactNode;
  tone?: KpiTone;
  trend?: number | null;
  spark?: ReactNode;
}) {
  const trendLabel =
    trend === undefined || trend === null || !Number.isFinite(trend)
      ? null
      : `${trend >= 0 ? "▲" : "▼"} ${Math.abs(trend).toFixed(2)}%`;
  return (
    <section
      className={`relative overflow-hidden rounded-xl border bg-slate-900 p-4 ${tones[tone]}`}
    >
      <span
        aria-hidden
        className={`absolute inset-y-0 start-0 w-1 ${accentBars[tone]}`}
      />
      <div className="flex items-start justify-between gap-2">
        <p className="text-xs font-medium uppercase tracking-wide text-slate-400">
          {label}
        </p>
        {trendLabel !== null ? (
          <span
            className={`shrink-0 rounded-full px-1.5 py-0.5 text-[11px] tabular-nums ${
              trend! >= 0 ? "bg-emerald-500/10 text-emerald-300" : "bg-rose-500/10 text-rose-300"
            }`}
          >
            {trendLabel}
          </span>
        ) : null}
      </div>
      <div className={`mt-2 text-2xl font-semibold tabular-nums ${valueTones[tone]}`}>
        {value}
      </div>
      {spark ? <div className="mt-2">{spark}</div> : null}
      {footer ? <div className="mt-1 text-xs text-slate-400">{footer}</div> : null}
    </section>
  );
}