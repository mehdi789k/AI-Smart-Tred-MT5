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