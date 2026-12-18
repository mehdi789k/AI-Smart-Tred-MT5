import { useEffect, useState } from "react";
import { apiFetch } from "../api/client";
import { Card, EmptyState, ErrorState, Loading } from "../components/ui";

type LiveOrder = {
  id: number;
  symbol: string;
  status: string;
  volume_requested: number;
  volume_filled: number | null;
  broker_ticket: string | null;
  last_error: string;
  created_at: string;
};

type LiveTrade = {
  id: number;
  symbol: string;
  status: string;
  volume: number;
  net_pnl: number;
  exit_price: number | null;
  entry_time: string;
};

type LiveApproval = {
  id: number;
  account: string;
  server: string;
  active: boolean;
};

type LiveBrokerSnapshot = {
  id: number;
  account: string;
  server: string;
  connection_id: string;
  captured_at: string;
  source: string;
  status: string;
  equity: number | null;
  balance: number | null;
  positions: Array<Record<string, unknown>>;
  orders: Array<Record<string, unknown>>;
  error: string | null;
  age_seconds: number;
  is_stale: boolean;
};

type LiveDashboard = {
  scope: string;
  generated_at: string;
  counts: {
    orders: number;
    filled_orders: number;
    unknown_orders: number;
    ambiguous_reconciliations: number;
    open_trades: number;
    closed_trades: number;
    active_approvals: number;
    kill_switch_active: boolean;
  };
  orders: LiveOrder[];
  trades: LiveTrade[];
  approvals: LiveApproval[];
  kill_switch: {
    active: boolean;
    reason: string;
    actor: string;
    updated_at: string;
  };
  broker_snapshot: LiveBrokerSnapshot | null;
  alerts: Array<{ code: string; message: string; count: number }>;
};

function time(value: string): string {
  return value.replace("T", " ").slice(0, 16);
}

function badge(value: string): string {
  if (value === "filled" || value === "closed" || value === "open") {
    return "text-emerald-300";
  }
  if (value === "unknown" || value === "ambiguous" || value === "sent") {
    return "text-amber-300";
  }
  return "text-slate-300";
}

export default function LiveDashboard() {
  const [data, setData] = useState<LiveDashboard | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = async () => {
    setBusy(true);
    setError(null);
    try {
      setData(await apiFetch<LiveDashboard>("/api/live/dashboard"));
    } catch (err) {
      setError(err instanceof Error ? err.message : "خطای دریافت داشبورد زنده");
    } finally {
      setBusy(false);
    }
  };

  useEffect(() => {
    void load();
  }, []);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold">داشبورد زنده/دمو</h1>
          <p className="text-sm text-slate-400">
            داده از جداول live است؛ paper دستنخورده میماند. این صفحه فقط قرائت است و
            سفارش نمیفرستد.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <span className="rounded-md border border-sky-700 px-2 py-1 text-xs text-sky-200">
            live/demo
          </span>
          <button
            type="button"
            onClick={() => void load()}
            disabled={busy}
            className="rounded-md border border-slate-700 px-3 py-1 text-sm disabled:opacity-50"
          >
            {busy ? "در حال بهروزرسانی…" : "بهروزرسانی"}
          </button>
        </div>
      </div>

      {error ? <ErrorState message={error} /> : null}
      {!data && !error ? <Loading /> : null}

      {data ? (
        <>
          <div className="grid gap-3 md:grid-cols-4">
            <Card title="سفارشها">
              <p className="text-2xl font-semibold">{data.counts.orders}</p>
              <p className="text-xs text-slate-400">
                {data.counts.filled_orders} filled · {data.counts.unknown_orders} unknown
              </p>
            </Card>
            <Card title="معاملات">
              <p className="text-2xl font-semibold">
                {data.counts.open_trades} open / {data.counts.closed_trades} closed
              </p>
              <p className="text-xs text-slate-400">
                {data.counts.ambiguous_reconciliations} همترازی نامشخص
              </p>
            </Card>
            <Card title="تأییدها">
              <p className="text-2xl font-semibold">{data.counts.active_approvals}</p>
              <p className="text-xs text-slate-400">تأیید فعال</p>
            </Card>
            <Card title="Kill switch">
              <p
                className={
                  data.counts.kill_switch_active
                    ? "text-2xl font-semibold text-rose-300"
                    : "text-2xl font-semibold text-emerald-300"
                }
              >
                {data.counts.kill_switch_active ? "فعال" : "خاموش"}
              </p>
              <p className="text-xs text-slate-400">آخرین بهروزرسانی: {time(data.kill_switch.updated_at)}</p>
            </Card>
          </div>

          <Card title="Broker snapshot">
            {data.broker_snapshot ? (
              <>
                <p className="text-2xl font-semibold">
                  {data.broker_snapshot.account} / {data.broker_snapshot.server}
                </p>
                <p
                  className={
                    data.broker_snapshot.is_stale || data.broker_snapshot.status !== "ok"
                      ? "text-sm text-amber-300"
                      : "text-sm text-emerald-300"
                  }
                >
                  {data.broker_snapshot.status} · {data.broker_snapshot.age_seconds}s
                </p>
                <p className="text-xs text-slate-400">
                  {data.broker_snapshot.positions.length} position /{" "}
                  {data.broker_snapshot.orders.length} pending order
                </p>
                <p className="text-xs">
                  Equity {data.broker_snapshot.equity ?? "—"} / Balance{" "}
                  {data.broker_snapshot.balance ?? "—"}
                </p>
                <p className="text-xs text-slate-400">
                  Captured {time(data.broker_snapshot.captured_at)} ·{" "}
                  {data.broker_snapshot.source}
                </p>
                {data.broker_snapshot.error ? (
                  <p className="text-xs text-amber-300">{data.broker_snapshot.error}</p>
                ) : null}
              </>
            ) : (
              <EmptyState title="broker snapshot وجود ندارد" />
            )}
          </Card>

          <Card title="هشدارها">
            {data.alerts.length === 0 ? (
              <p className="text-sm text-emerald-300">بدون هشدار زنده</p>
            ) : (
              <ul className="space-y-2 text-sm">
                {data.alerts.map((alert) => (
                  <li key={alert.code} role="status" className="text-amber-200">
                    <span className="font-mono text-xs">{alert.code}</span> ({alert.count}) —{" "}
                    {alert.message}
                  </li>
                ))}
              </ul>
            )}
          </Card>

          <Card title="آخرین سفارشهای live">
            {data.orders.length === 0 ? (
              <EmptyState title="سفارشی وجود ندارد" />
            ) : (
              <table className="w-full text-sm">
                <thead>
                  <tr className="text-slate-400">
                    <th className="text-start">#</th>
                    <th className="text-start">نماد</th>
                    <th className="text-start">وضعیت</th>
                    <th className="text-end">حجم / درخواستی</th>
                    <th className="text-start">ticket</th>
                    <th className="text-start">ساخته شده</th>
                    <th className="text-start">خطای آخر</th>
                  </tr>
                </thead>
                <tbody>
                  {data.orders.map((order) => (
                    <tr key={order.id} className="border-t border-slate-800">
                      <td>{order.id}</td>
                      <td>{order.symbol}</td>
                      <td className={badge(order.status)}>{order.status}</td>
                      <td className="text-end">
                        {order.volume_filled ?? 0} / {order.volume_requested}
                      </td>
                      <td className="font-mono text-xs">{order.broker_ticket || "—"}</td>
                      <td>{time(order.created_at)}</td>
                      <td className="text-xs text-slate-400">{order.last_error || "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </Card>

          <Card title="آخرین معاملات live">
            {data.trades.length === 0 ? (
              <EmptyState title="معامله‌ای وجود ندارد" />
            ) : (
              <table className="w-full text-sm">
                <thead>
                  <tr className="text-slate-400">
                    <th className="text-start">#</th>
                    <th className="text-start">نماد</th>
                    <th className="text-start">وضعیت</th>
                    <th className="text-end">حجم</th>
                    <th className="text-end">PnL خالص</th>
                    <th className="text-start">خروج</th>
                    <th className="text-start">ورود</th>
                  </tr>
                </thead>
                <tbody>
                  {data.trades.map((trade) => (
                    <tr key={trade.id} className="border-t border-slate-800">
                      <td>{trade.id}</td>
                      <td>{trade.symbol}</td>
                      <td className={badge(trade.status)}>{trade.status}</td>
                      <td className="text-end">{trade.volume}</td>
                      <td className="text-end">{trade.net_pnl}</td>
                      <td>{trade.exit_price ?? "—"}</td>
                      <td>{time(trade.entry_time)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </Card>

          <Card title="تأییدها و kill switch">
            <div className="grid gap-3 md:grid-cols-2">
              <div>
                <p className="mb-2 text-sm text-slate-400">تأییدهای فعال/باطل</p>
                {data.approvals.length === 0 ? (
                  <EmptyState title="تأییدی وجود ندارد" />
                ) : (
                  <ul className="space-y-1 text-sm">
                    {data.approvals.map((approval) => (
                      <li key={approval.id}>
                        {approval.account} / {approval.server} —{" "}
                        {approval.active ? "فعال" : "باطل"}
                      </li>
                    ))}
                  </ul>
                )}
              </div>
              <div>
                <p className="mb-2 text-sm text-slate-400">kill switch</p>
                <p className="text-sm">
                  {data.kill_switch.active ? "فعال" : "خاموش"} — {data.kill_switch.reason || "—"}{" "}
                  (actor: {data.kill_switch.actor || "—"})
                </p>
              </div>
            </div>
            <p className="mt-3 text-xs text-slate-400">
              برای تأییدها/باطل‌کردن و kill switch به <a className="text-sky-300" href="/live">گیت زنده</a> بروید.
            </p>
          </Card>
        </>
      ) : null}
    </div>
  );
}