import type { ReactNode } from "react";
import { useI18n } from "../i18n";

export function Card({
  title,
  children,
  className = "",
}: {
  title: string;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section
      className={`rounded-xl border border-slate-700 bg-slate-900 p-5 ${className}`}
    >
      <h2 className="mb-3 text-sm font-semibold text-slate-300">{title}</h2>
      {children}
    </section>
  );
}

const POSITIVE = new Set(["ok", "filled", "closed", "open", "active", "running", "positive"]);
const NEGATIVE = new Set(["rejected", "error", "failed", "denied", "revoked"]);
const WARNING = new Set([
  "sent",
  "partial",
  "warning",
  "stale",
  "filtered",
  "evaluating",
  "unknown",
  "ambiguous",
  "n/a",
]);

const toneClass = (tone: string) =>
  ({
    positive: "border-emerald-700/60 bg-emerald-500/10 text-emerald-300",
    negative: "border-rose-700/60 bg-rose-500/10 text-rose-300",
    warning: "border-amber-700/60 bg-amber-500/10 text-amber-300",
  })[tone] ?? "border-slate-700 bg-slate-800/40 text-slate-300";

export function StatusBadge({
  value,
  className = "",
}: {
  value: string;
  className?: string;
}) {
  const key = value.toLowerCase();
  const tone = POSITIVE.has(key)
    ? "positive"
    : NEGATIVE.has(key)
      ? "negative"
      : WARNING.has(key)
        ? "warning"
        : "neutral";
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2 py-0.5 text-xs ${toneClass(tone)} ${className}`}
    >
      {value}
    </span>
  );
}

export function Loading({ label }: { label?: string }) {
  const { tx } = useI18n();
  return (
    <p role="status" className="text-sm text-slate-400">
      {label ?? tx("در حال بارگذاری…", "Loading…")}
    </p>
  );
}

export function ErrorState({
  message,
  onRetry,
}: {
  message: string;
  onRetry?: () => void;
}) {
  const { tx } = useI18n();
  return (
    <div role="alert" className="text-sm text-rose-300">
      <p>{message}</p>
      {onRetry ? (
        <button
          type="button"
          onClick={onRetry}
          className="mt-2 rounded-md bg-rose-500/10 px-3 py-1 text-rose-200"
        >
          {tx("تلاش دوباره", "Retry")}
        </button>
      ) : null}
    </div>
  );
}

export function EmptyState({
  title,
  detail,
}: {
  title: string;
  detail?: string;
}) {
  return (
    <div className="rounded-lg border border-dashed border-slate-700 p-4 text-sm text-slate-400">
      <p className="font-medium text-slate-300">{title}</p>
      {detail ? <p className="mt-1">{detail}</p> : null}
    </div>
  );
}