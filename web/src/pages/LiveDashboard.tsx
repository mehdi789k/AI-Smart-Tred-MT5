import { useEffect, useState } from "react";
import { apiFetch } from "../api/client";
import { Card, EmptyState, ErrorState, Loading } from "../components/ui";
import { useI18n } from "../i18n";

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
  const { tx } = useI18n();
  const [data, setData] = useState<LiveDashboard | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = async () => {
    setBusy(true);
    setError(null);
    try {
      setData(await apiFetch<LiveDashboard>("/api/live/dashboard"));
    } catch (err) {
      setError(err instanceof Error ? err.message : tx("خطای دریافت داشبورد زنده", "Failed to load live dashboard"));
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
          <h1 className="text-2xl font-semibold">{tx("داشبورد زنده/دمو", "Live/demo dashboard")}</h1>
          <p className="text-sm text-slate-400">
            {tx(
              "داده از جداول live است؛ paper دستنخورده میماند. این صفحه فقط قرائت است و سفارش نمیفرستد.",
              "Data comes from live tables; paper stays untouched. This page is read-only and sends no orders.",
            )}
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
            {busy ? tx("در حال به‌روزرسانی…", "Refreshing…") : tx("به‌روزرسانی", "Refresh")}
          </button>
        </div>
      </div>

      {error ? <ErrorState message={error} /> : null}
      {!data && !error ? <Loading /> : null}

      {data ? (
        <>
          <div className="grid gap-3 md:grid-cols-4">
            <Card title={tx("سفارش‌ها", "Orders")}>
                          <p className="text-2xl font-semibold">{data.counts.orders}</p>
                          <p className="text-xs text-slate-400">
                            {data.counts.filled_orders} {tx("filled", "filled")} ·{" "}
                            {data.counts.unknown_orders} {tx("unknown", "unknown")}
                          </p>
                        </Card>
                        <Card title={tx("معاملات", "Trades")}>
                          <p className="text-2xl font-semibold">
                            {data.counts.open_trades} {tx("open", "open")} /{" "}
                            {data.counts.closed_trades} {tx("closed", "closed")}
                          </p>
                          <p className="text-xs text-slate-400">
                            {data.counts.ambiguous_reconciliations}{" "}
                            {tx("همترازی نامشخص", "ambiguous reconciliations")}
                          </p>
                        </Card>
                        <Card title={tx("تأییدها", "Approvals")}>
                          <p className="text-2xl font-semibold">{data.counts.active_approvals}</p>
                          <p className="text-xs text-slate-400">{tx("تأیید فعال", "Active approvals")}</p>
                        </Card>
                        <Card title={tx("Kill switch", "Kill switch")}>
                          <p
                            className={
                              data.counts.kill_switch_active
                                ? "text-2xl font-semibold text-rose-300"
                                : "text-2xl font-semibold text-emerald-300"
                            }
                          >
                            {data.counts.kill_switch_active
                              ? tx("فعال", "Active")
                              : tx("خاموش", "Off")}
                          </p>
                          <p className="text-xs text-slate-400">
                            {tx("آخرین به‌روزرسانی:", "Last update:")}{" "}
                            {time(data.kill_switch.updated_at)}
                          </p>
                        </Card>
                      </div>

                      <Card title={tx("Broker snapshot", "Broker snapshot")}>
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
                  {tx("وضعیت:", "Status:")} {data.broker_snapshot.status} ·{" "}
                  {data.broker_snapshot.age_seconds}s
                </p>
                <p className="text-xs text-slate-400">
                  {data.broker_snapshot.positions.length}{" "}
                  {tx("position", "positions")} /{" "}
                  {data.broker_snapshot.orders.length}{" "}
                  {tx("pending order", "pending orders")}
                </p>
                <p className="text-xs">
                  {tx("Equity", "Equity")} {data.broker_snapshot.equity ?? "—"} /{" "}
                  {tx("Balance", "Balance")}{" "}
                  {data.broker_snapshot.balance ?? "—"}
                </p>
                <p className="text-xs text-slate-400">
                  {tx("Captured", "Captured")} {time(data.broker_snapshot.captured_at)} ·{" "}
                  {data.broker_snapshot.source}
                </p>
                {data.broker_snapshot.error ? (
                  <p className="text-xs text-amber-300">{data.broker_snapshot.error}</p>
                ) : null}
              </>
            ) : (
              <EmptyState title={tx("broker snapshot وجود ندارد", "No broker snapshot")} />
            )}
          </Card>

          <Card title={tx("هشدارها", "Alerts")}>
            {data.alerts.length === 0 ? (
              <p className="text-sm text-emerald-300">{tx("بدون هشدار زنده", "No live alerts")}</p>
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

          <Card title={tx("آخرین سفارش‌های live", "Latest live orders")}>
            {data.orders.length === 0 ? (
              <EmptyState title={tx("سفارشی وجود ندارد", "No orders")} />
            ) : (
              <table className="w-full text-sm">
                <thead>
                  <tr className="text-slate-400">
                    <th className="text-start">#</th>
                    <th className="text-start">{tx("نماد", "Symbol")}</th>
                    <th className="text-start">{tx("وضعیت", "Status")}</th>
                    <th className="text-end">{tx("حجم / درخواستی", "Volume / requested")}</th>
                    <th className="text-start">{tx("ticket", "ticket")}</th>
                    <th className="text-start">{tx("ساخته شده", "Created")}</th>
                    <th className="text-start">{tx("خطای آخر", "Last error")}</th>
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

          <Card title={tx("آخرین معاملات live", "Latest live trades")}>
            {data.trades.length === 0 ? (
              <EmptyState title={tx("معامله‌ای وجود ندارد", "No trades")} />
            ) : (
              <table className="w-full text-sm">
                <thead>
                  <tr className="text-slate-400">
                    <th className="text-start">#</th>
                    <th className="text-start">{tx("نماد", "Symbol")}</th>
                    <th className="text-start">{tx("وضعیت", "Status")}</th>
                    <th className="text-end">{tx("حجم", "Volume")}</th>
                    <th className="text-end">{tx("PnL خالص", "Net PnL")}</th>
                    <th className="text-start">{tx("خروج", "Exit")}</th>
                    <th className="text-start">{tx("ورود", "Entry")}</th>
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

          <Card title={tx("تأییدها و kill switch", "Approvals and kill switch")}>
            <div className="grid gap-3 md:grid-cols-2">
              <div>
                <p className="mb-2 text-sm text-slate-400">
                  {tx("تأییدهای فعال/باطل", "Active/revoked approvals")}
                </p>
                {data.approvals.length === 0 ? (
                  <EmptyState title={tx("تأییدی وجود ندارد", "No approvals")} />
                ) : (
                  <ul className="space-y-1 text-sm">
                    {data.approvals.map((approval) => (
                      <li key={approval.id}>
                        {approval.account} / {approval.server} —{" "}
                        {approval.active ? tx("فعال", "Active") : tx("باطل", "Revoked")}
                      </li>
                    ))}
                  </ul>
                )}
              </div>
              <div>
                <p className="mb-2 text-sm text-slate-400">
                  {tx("kill switch", "Kill switch")}
                </p>
                <p className="text-sm">
                  {data.kill_switch.active
                    ? tx("فعال", "Active")
                    : tx("خاموش", "Off")}{" "}
                  — {data.kill_switch.reason || "—"} ({" "}
                  {tx("actor:", "Actor:")} {data.kill_switch.actor || "—"})
                </p>
              </div>
            </div>
            <p className="mt-3 text-xs text-slate-400">
              {tx(
                "برای تأییدها/باطل‌کردن و kill switch به گیت زنده بروید.",
                "For approvals/revocation and the kill switch, go to the live gate.",
              )}{" "}
              <a className="text-sky-300" href="/live">
                {tx("گیت زنده", "Live gate")}
              </a>
              .
            </p>
          </Card>
        </>
      ) : null}
    </div>
  );
}