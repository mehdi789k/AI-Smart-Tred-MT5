import { useEffect, useMemo, useState } from "react";
import type { Candle } from "../components/Charts";
import { apiFetch } from "../api/client";
import { CandleChart, EquityCurve, type EquityPoint } from "../components/Charts";
import { Card, EmptyState, ErrorState, Loading } from "../components/ui";
import { useI18n } from "../i18n";

type Equity = {
  day_start_total: number;
  daily_peak_max: number;
  total_peak_max: number;
  open_positions: number;
  closed_pnl_total: number;
  equity_curve: EquityPoint[];
  as_of: string;
};

type Position = {
  trade_id: number;
  symbol: string;
  side: string;
  volume: number;
  entry_price: number;
  entry_time: string | null;
  bars_held: number | null;
  status: string;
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

function useApi<T>(path: string, intervalMs: number | undefined, unknownError: string) {
  const [data, setData] = useState<T | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reload, setReload] = useState(0);

  useEffect(() => {
    let alive = true;
    const load = async () => {
      try {
        const payload = await apiFetch<T>(path);
        if (alive) {
          setData(payload);
          setError(null);
        }
      } catch (err) {
        if (alive) setError(err instanceof Error ? err.message : unknownError);
      } finally {
        if (alive) setLoading(false);
      }
    };

    void load();
    if (!intervalMs) return () => {
      alive = false;
    };
    const timer = setInterval(() => {
      void load();
    }, intervalMs);
    return () => {
      alive = false;
      clearInterval(timer);
    };
  }, [path, reload, intervalMs]);

  return { data, loading, error, reload: () => setReload((value) => value + 1) };
}

function formatTime(value: string | null): string {
  if (!value) return "—";
  return value.slice(0, 16).replace("T", " ");
}

export default function Overview() {
  const { t } = useI18n();
  const equity = useApi<Equity>("/api/equity", 15_000, t("overview.unknown_error"));
  const positions = useApi<Position[]>("/api/positions", 15_000, t("overview.unknown_error"));
  const orders = useApi<OrderRow[]>("/api/orders?limit=20", 15_000, t("overview.unknown_error"));
  const [symbol, setSymbol] = useState("all");
  const [day, setDay] = useState("");

  const symbols = useMemo(() => {
    const values = new Set<string>();
    for (const position of positions.data ?? []) values.add(position.symbol);
    for (const order of orders.data ?? []) values.add(order.symbol);
    return Array.from(values).sort();
  }, [positions.data, orders.data]);
  const chartSymbol = symbol === "all" ? symbols[0] ?? "EURUSD" : symbol;
  const bars = useApi<Candle[]>(
    `/api/bars?symbol=${encodeURIComponent(chartSymbol)}&timeframe=M1&limit=100`,
    15_000,
    t("overview.unknown_error"),
  );

  const filteredPositions = useMemo(
    () =>
      (positions.data ?? []).filter(
        (position) =>
          (symbol === "all" || position.symbol === symbol) &&
          (day === "" || (position.entry_time ?? "").startsWith(day)),
      ),
    [positions.data, symbol, day],
  );

  const filteredOrders = useMemo(
    () =>
      (orders.data ?? []).filter(
        (order) =>
          (symbol === "all" || order.symbol === symbol) &&
          (day === "" || (order.created_at ?? "").startsWith(day)),
      ),
    [orders.data, symbol, day],
  );

  const error = equity.error ?? positions.error ?? orders.error;
  const loading = equity.loading || positions.loading || orders.loading;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold">{t("overview.title")}</h1>
          <p className="text-sm text-slate-400">{t("overview.subtitle")}</p>
        </div>
        <div className="flex flex-wrap items-center gap-2 text-sm">
          <label className="text-slate-400">
            {t("overview.symbol")}
            <select
              value={symbol}
              onChange={(event) => setSymbol(event.target.value)}
              className="mr-2 rounded-md border border-slate-700 bg-slate-900 px-2 py-1"
            >
              <option value="all">{t("overview.all")}</option>
              {symbols.map((item) => (
                <option key={item} value={item}>
                  {item}
                </option>
              ))}
            </select>
          </label>
          <label className="text-slate-400">
            {t("overview.date")}
            <input
              type="date"
              value={day}
              onChange={(event) => setDay(event.target.value)}
              className="mr-2 rounded-md border border-slate-700 bg-slate-900 px-2 py-1"
            />
          </label>
          <button
            type="button"
            onClick={() => {
              equity.reload();
              positions.reload();
              orders.reload();
            }}
            className="rounded-md border border-slate-700 px-3 py-1 text-slate-300"
          >
            {t("overview.refresh")}
          </button>
        </div>
      </div>

      {error ? <ErrorState message={error} onRetry={equity.reload} /> : null}
      {loading ? <Loading /> : null}

      <div className="grid gap-4 md:grid-cols-4">
        <Card title={t("overview.day_start")}>
          <p className="text-2xl">{equity.data?.day_start_total.toFixed(2) ?? "—"}</p>
        </Card>
        <Card title={t("overview.daily_peak")}>
          <p className="text-2xl">{equity.data?.daily_peak_max.toFixed(2) ?? "—"}</p>
        </Card>
        <Card title={t("overview.total_peak")}>
          <p className="text-2xl">{equity.data?.total_peak_max.toFixed(2) ?? "—"}</p>
        </Card>
        <Card title={t("overview.open_positions")}>
          <p className="text-2xl">{equity.data?.open_positions ?? "—"}</p>
          <p className="mt-1 text-xs text-slate-400">
            {t("overview.closed_pnl")}: {equity.data?.closed_pnl_total.toFixed(2) ?? "—"}
          </p>
        </Card>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <Card title={t("overview.open_positions_title")}>
          {filteredPositions.length === 0 ? (
            <EmptyState title={t("overview.no_open_positions")} />
          ) : (
            <table className="w-full text-sm">
              <thead>
                <tr className="text-slate-400">
                  <th className="text-start">{t("overview.symbol")}</th>
                  <th className="text-start">{t("overview.side")}</th>
                  <th className="text-end">{t("overview.volume")}</th>
                  <th className="text-end">{t("overview.entry")}</th>
                  <th className="text-end">{t("overview.bars")}</th>
                </tr>
              </thead>
              <tbody>
                {filteredPositions.map((position) => (
                  <tr key={position.trade_id} className="border-t border-slate-800">
                    <td>{position.symbol}</td>
                    <td>{position.side}</td>
                    <td className="text-end">{position.volume}</td>
                    <td className="text-end">{position.entry_price}</td>
                    <td className="text-end">{position.bars_held ?? "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Card>

        <Card title={t("overview.recent_orders")}>
          {filteredOrders.length === 0 ? (
            <EmptyState title={t("overview.no_orders")} />
          ) : (
            <table className="w-full text-sm">
              <thead>
                <tr className="text-slate-400">
                  <th className="text-start">{t("overview.time")}</th>
                  <th className="text-start">{t("overview.symbol")}</th>
                  <th className="text-start">{t("overview.side")}</th>
                  <th className="text-end">{t("overview.volume")}</th>
                  <th className="text-start">{t("overview.status")}</th>
                </tr>
              </thead>
              <tbody>
                {filteredOrders.map((order) => (
                  <tr key={order.order_id} className="border-t border-slate-800">
                    <td>{formatTime(order.created_at)}</td>
                    <td>{order.symbol}</td>
                    <td>{order.side}</td>
                    <td className="text-end">{order.volume}</td>
                    <td className="text-start">
                      {order.status}
                      {order.reject_reason ? ` — ${order.reject_reason}` : ""}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Card>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <Card title={t("overview.candle_chart")}>
          {bars.loading ? <Loading /> : <CandleChart bars={bars.data ?? []} />}
        </Card>
        <Card title={t("overview.equity_curve")}>
          {equity.loading ? (
            <Loading />
          ) : (
            <EquityCurve points={equity.data?.equity_curve ?? []} />
          )}
        </Card>
      </div>

      <p className="text-xs text-slate-500">
        {t("overview.last_update")}: {equity.data ? formatTime(equity.data.as_of) : "—"}
      </p>
    </div>
  );
}