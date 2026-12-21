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

export function KpiCard({
  label,
  value,
  footer,
  tone = "neutral",
}: {
  label: string;
  value: ReactNode;
  footer?: ReactNode;
  tone?: KpiTone;
}) {
  return (
    <section className={`rounded-xl border bg-slate-900 p-4 ${tones[tone]}`}>
      <p className="text-xs font-medium uppercase tracking-wide text-slate-400">
        {label}
      </p>
      <div className={`mt-2 text-2xl font-semibold tabular-nums ${valueTones[tone]}`}>
        {value}
      </div>
      {footer ? <div className="mt-1 text-xs text-slate-400">{footer}</div> : null}
    </section>
  );
}