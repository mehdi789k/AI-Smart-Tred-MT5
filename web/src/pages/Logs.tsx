import { useEffect, useMemo, useState } from "react";
import { apiFetch } from "../api/client";
import { Card, EmptyState, ErrorState, Loading } from "../components/ui";

type BacktestSummary = {
  id: number;
  symbol: string;
  timeframe: string;
  status: string;
  net_profit: number | null;
  created_at: string;
};

type OrderRow = {
  order_id: number;
  symbol: string;
  side: string;
  volume: number;
  status: string;
  created_at: string | null;
  reject_reason: string | null;
};

export default function Logs() {
  const [backtests, setBacktests] = useState<BacktestSummary[]>([]);
  const [orders, setOrders] = useState<OrderRow[]>([]);
  const [query, setQuery] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let alive = true;
    setLoading(true);
    Promise.all([
      apiFetch<BacktestSummary[]>("/api/backtests"),
      apiFetch<OrderRow[]>("/api/orders?limit=50"),
    ])
      .then(([backtestRows, orderRows]) => {
        if (!alive) return;
        setBacktests(backtestRows);
        setOrders(orderRows);
        setError(null);
      })
      .catch(() => {
        if (alive) setError("خطای دریافت لاگ‌ها");
      })
      .finally(() => {
        if (alive) setLoading(false);
      });
    return () => {
      alive = false;
    };
  }, []);

  const filteredBacktests = useMemo(
    () =>
      backtests.filter((row) =>
        JSON.stringify(row).toLowerCase().includes(query.toLowerCase()),
      ),
    [backtests, query],
  );
  const filteredOrders = useMemo(
    () =>
      orders.filter((row) =>
        JSON.stringify(row).toLowerCase().includes(query.toLowerCase()),
      ),
    [orders, query],
  );

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold">لاگ‌ها</h1>

      <Card title="جستجو">
        <input
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder="جستجو در نماد/وضعیت/مبلغ…"
          className="w-full rounded-md border border-slate-700 bg-slate-950 px-3 py-2"
        />
      </Card>

      {error ? <ErrorState message={error} /> : null}
      {loading ? <Loading /> : null}

      <div className="grid gap-4 md:grid-cols-2">
        <Card title="اجراهای بکتست">
          {filteredBacktests.length === 0 ? (
            <EmptyState title="اجرایی پیدا نشد" />
          ) : (
            <table className="w-full text-sm">
              <thead>
                <tr className="text-slate-400">
                  <th className="text-start">#</th>
                  <th className="text-start">نماد</th>
                  <th className="text-start">وضعیت</th>
                  <th className="text-end">سود خالص</th>
                </tr>
              </thead>
              <tbody>
                {filteredBacktests.map((row) => (
                  <tr key={row.id} className="border-t border-slate-800">
                    <td>{row.id}</td>
                    <td>{row.symbol}</td>
                    <td>{row.status}</td>
                    <td className="text-end">{row.net_profit ?? "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Card>

        <Card title="سفارش‌های paper">
          {filteredOrders.length === 0 ? (
            <EmptyState title="سفارشی پیدا نشد" />
          ) : (
            <table className="w-full text-sm">
              <thead>
                <tr className="text-slate-400">
                  <th className="text-start">#</th>
                  <th className="text-start">نماد</th>
                  <th className="text-start">وضعیت</th>
                  <th className="text-start">دلیل رد</th>
                </tr>
              </thead>
              <tbody>
                {filteredOrders.map((row) => (
                  <tr key={row.order_id} className="border-t border-slate-800">
                    <td>{row.order_id}</td>
                    <td>{row.symbol}</td>
                    <td>{row.status}</td>
                    <td>{row.reject_reason ?? "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Card>
      </div>
    </div>
  );
}