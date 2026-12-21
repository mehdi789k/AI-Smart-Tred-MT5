import { useI18n } from "../i18n";
import { Card, EmptyState, ErrorState, Loading, StatusBadge } from "./ui";

export type OpsDataRow = {
  symbol: string;
  timeframe: string;
  last_success_at: string | null;
  last_utc: string | null;
  age_seconds: number | null;
  stale: boolean;
  status: string;
  error: string | null;
};

export type OpsStatus = {
  generated_at: string;
  worker: {
    status: string;
    stale: boolean;
    errors: number;
    started_at: string;
    finished_at: string | null;
    next_run_at: string | null;
    exit_code: number | null;
  } | null;
  data: OpsDataRow[];
  disk: { used_percent: number; ok: boolean };
  backup: {
    latest_id: string | null;
    latest_created_at: string | null;
    age_seconds: number | null;
    count: number;
    ok: boolean;
  };
  api_errors: { last_hour: number; total: number; ok: boolean };
  mt5_terminal: { running: boolean; ok: boolean };
  alerts: Array<{ level: string; code: string; message: string }>;
};

export function summarizeOps(data: OpsStatus | null) {
  const rows = data?.data ?? [];
  const stale = rows.filter((row) => row.stale);
  const worst = rows.reduce((max, row) => Math.max(max, row.age_seconds ?? 0), 0);
  return { rows, stale, worst };
}

function formatAge(
  seconds: number | null,
  tx: (fa: string, en: string) => string,
): string {
  if (seconds === null || seconds === undefined) return "—";
  if (seconds < 60) return tx(`${seconds} ثانیه`, `${seconds}s`);
  if (seconds < 3600)
    return tx(`${Math.floor(seconds / 60)} دقیقه`, `${Math.floor(seconds / 60)}m`);
  return tx(`${Math.floor(seconds / 3600)} ساعت`, `${Math.floor(seconds / 3600)}h`);
}

function formatTime(value: string | null): string {
  if (!value) return "—";
  return value.replace("T", " ").slice(0, 16);
}

export function DataHealth({
  data,
  loading,
  error,
  onRetry,
}: {
  data: OpsStatus | null;
  loading: boolean;
  error: string | null;
  onRetry: () => void;
}) {
  const { tx } = useI18n();
  const { rows, stale } = summarizeOps(data);
  const visible = rows.slice(0, 6);

  return (
    <section className="rounded-xl border border-slate-700 bg-slate-900 p-5">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-sm font-semibold text-slate-300">
          {tx("سلامت داده و عملیات", "Data & ops health")}
        </h2>
        <div className="flex items-center gap-2">
          {data ? (
            <StatusBadge
              value={
                stale.length > 0
                  ? "stale"
                  : data.worker?.stale
                    ? "stale"
                    : "ok"
              }
            />
          ) : null}
          <button
            type="button"
            onClick={onRetry}
            className="rounded-md border border-slate-700 px-2 py-1 text-xs text-slate-300"
          >
            {tx("به‌روزرسانی وضعیت", "Refresh status")}
          </button>
        </div>
      </div>

      {error ? <ErrorState message={error} onRetry={onRetry} /> : null}
      {loading && !data ? <Loading /> : null}
      {!data && !error && !loading ? (
        <EmptyState title={tx("وضعیت عملیات ثبت نشده", "No ops status yet")} />
      ) : null}

      {data ? (
        <div className="grid gap-4 md:grid-cols-2">
          <div>
            <p className="mb-2 text-xs font-medium text-slate-400">
              {tx("دادهٔ نماد/تایم‌فریم", "Symbol / timeframe data")}
            </p>
            {visible.length === 0 ? (
              <EmptyState
                title={tx("رکورد داده‌ای وجود ندارد", "No data rows recorded")}
              />
            ) : (
              <table className="w-full text-sm">
                <thead>
                  <tr className="text-slate-400">
                    <th className="text-start">{tx("نماد/تایم‌فریم", "Symbol/TF")}</th>
                    <th className="text-start">{tx("آخرین کندل", "Last bar")}</th>
                    <th className="text-end">{tx("عمر", "Age")}</th>
                    <th className="text-start">{tx("وضعیت", "Status")}</th>
                  </tr>
                </thead>
                <tbody>
                  {visible.map((row) => (
                    <tr
                      key={`${row.symbol}-${row.timeframe}`}
                      className="border-t border-slate-800"
                    >
                      <td>
                        {row.symbol}
                        <span className="text-slate-500"> / {row.timeframe}</span>
                      </td>
                      <td className="text-xs text-slate-400">
                        {formatTime(row.last_utc)}
                      </td>
                      <td className="text-end">{formatAge(row.age_seconds, tx)}</td>
                      <td className="text-start">
                        <StatusBadge value={row.stale ? "stale" : row.status} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
            {rows.length > visible.length ? (
              <p className="mt-2 text-xs text-slate-500">
                {tx(
                  `${rows.length - visible.length} ردیف دیگر`,
                  `${rows.length - visible.length} more rows`,
                )}
              </p>
            ) : null}
          </div>

          <div className="space-y-2 text-sm">
            <p className="text-xs font-medium text-slate-400">
              {tx("خلاصهٔ عملیات", "Ops summary")}
            </p>
            <dl className="grid gap-1 text-xs">
              <div className="flex items-center justify-between gap-2">
                <dt className="text-slate-400">
                  {tx("worker", "worker")}
                </dt>
                <dd className="flex items-center gap-2">
                  <StatusBadge
                    value={
                      data.worker?.stale
                        ? "stale"
                        : data.worker
                          ? "ok"
                          : "n/a"
                    }
                  />
                  <span>
                    {data.worker
                      ? `${tx("خطا:", "errors:")} ${data.worker.errors}`
                      : tx("ثبت نشده", "not reported")}
                  </span>
                </dd>
              </div>
              <div className="flex items-center justify-between gap-2">
                <dt className="text-slate-400">{tx("بکاپ", "backup")}</dt>
                <dd className="flex items-center gap-2">
                  <StatusBadge value={data.backup.ok ? "ok" : "error"} />
                  <span>
                    {formatAge(data.backup.age_seconds, tx)}
                    {data.backup.count ? ` · ${data.backup.count}` : ""}
                  </span>
                </dd>
              </div>
              <div className="flex items-center justify-between gap-2">
                <dt className="text-slate-400">{tx("دیسک", "disk")}</dt>
                <dd className="flex items-center gap-2">
                  <StatusBadge value={data.disk.ok ? "ok" : "error"} />
                  <span>{data.disk.used_percent.toFixed(1)}%</span>
                </dd>
              </div>
              <div className="flex items-center justify-between gap-2">
                <dt className="text-slate-400">
                  {tx("خطاهای API", "API errors")}
                </dt>
                <dd className="flex items-center gap-2">
                  <StatusBadge value={data.api_errors.ok ? "ok" : "warning"} />
                  <span>
                    {data.api_errors.last_hour} / {data.api_errors.total}
                  </span>
                </dd>
              </div>
              <div className="flex items-center justify-between gap-2">
                <dt className="text-slate-400">{tx("ترمینال MT5", "MT5 terminal")}</dt>
                <dd className="flex items-center gap-2">
                  <StatusBadge value={data.mt5_terminal.ok ? "ok" : "error"} />
                  <span>{data.mt5_terminal.running ? tx("در حال اجرا", "running") : tx("متوقف", "stopped")}</span>
                </dd>
              </div>
            </dl>

            {data.alerts.length === 0 ? (
              <p className="text-xs text-emerald-300">
                {tx("بدون هشدار", "No alerts")}
              </p>
            ) : (
              <ul className="space-y-1">
                {data.alerts.map((alert) => (
                  <li
                    key={alert.code}
                    className="text-xs text-amber-200"
                  >
                    <span className="font-mono">{alert.code}</span> — {alert.message}
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      ) : null}
    </section>
  );
}