import { useEffect, useMemo, useState } from "react";
import type { Candle } from "../components/Charts";
import { apiFetch } from "../api/client";
import { CandleChart, EquityCurve, type EquityPoint } from "../components/Charts";
import { Card, EmptyState, ErrorState, Loading, StatusBadge } from "../components/ui";
import { KpiCard, type KpiTone } from "../components/KpiCard";
import { DataHealth, summarizeOps, type OpsStatus } from "../components/DataHealth";
import { useI18n } from "../i18n";

type Equity = {
  day_key: string;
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
  exit_time?: string | null;
  net_pnl?: number | null;
  stop_loss?: number | null;
  take_profit?: number | null;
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

function formatSigned(value: number | null | undefined): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return "—";
  return `${value >= 0 ? "+" : ""}${value.toFixed(2)}`;
}

function percentChange(current: number, previous: number): number | null {
  if (!Number.isFinite(previous) || previous === 0) return null;
  return ((current - previous) / Math.abs(previous)) * 100;
}

export default function Overview() {
  const { t } = useI18n();
  const equity = useApi<Equity>("/api/equity", 15_000, t("overview.unknown_error"));
  const positions = useApi<Position[]>("/api/positions", 15_000, t("overview.unknown_error"));
  const orders = useApi<OrderRow[]>("/api/orders?limit=20", 15_000, t("overview.unknown_error"));
  const ops = useApi<OpsStatus>("/api/ops/status", 30_000, t("overview.unknown_error"));
  const [symbol, setSymbol] = useState("all");
  const [day, setDay] = useState("");
  const [timeframe, setTimeframe] = useState("H1");

  const symbols = useMemo(() => {
    const values = new Set<string>();
    for (const position of positions.data ?? []) values.add(position.symbol);
    for (const order of orders.data ?? []) values.add(order.symbol);
    return Array.from(values).sort();
  }, [positions.data, orders.data]);
  const chartSymbol = symbol === "all" ? symbols[0] ?? "EURUSD" : symbol;
  const bars = useApi<Candle[]>(
    `/api/bars?symbol=${encodeURIComponent(chartSymbol)}&timeframe=${timeframe}&limit=100`,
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
  const opsSummary = summarizeOps(ops.data);
  const staleCount = opsSummary.stale.length;
  const dataRows = opsSummary.rows.length;
  const healthTone: KpiTone =
    ops.loading || dataRows === 0
      ? "neutral"
      : staleCount > 0
        ? "warning"
        : "positive";
  const closedPnl = equity.data?.closed_pnl_total;
  const closedTone: KpiTone =
    closedPnl === undefined
      ? "neutral"
      : closedPnl > 0
        ? "positive"
        : closedPnl < 0
          ? "negative"
          : "neutral";

  const refresh = () => {
    equity.reload();
    positions.reload();
    orders.reload();
    ops.reload();
  };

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
          <label className="text-slate-400">
            {t("overview.timeframe")}
            <select
              value={timeframe}
              onChange={(event) => setTimeframe(event.target.value)}
              className="mr-2 rounded-md border border-slate-700 bg-slate-900 px-2 py-1"
            >
              {["M1", "M5", "M15", "H1", "H4", "D1"].map((option) => (
                <option key={option} value={option}>
                  {option}
                </option>
              ))}
            </select>
          </label>
          <button
            type="button"
            onClick={refresh}
            className="rounded-md border border-slate-700 px-3 py-1 text-slate-300"
          >
            {t("overview.refresh")}
          </button>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-2 rounded-lg border border-sky-800/60 bg-sky-500/5 px-3 py-2 text-xs text-sky-200">
        <StatusBadge value="paper" />
        <span>{t("overview.paper_note")}</span>
      </div>

      {error ? <ErrorState message={error} onRetry={equity.reload} /> : null}
      {loading ? <Loading /> : null}

      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        <KpiCard
          label={t("overview.day_start")}
          value={equity.data?.day_start_total.toFixed(2) ?? "—"}
          footer={`${t("overview.state_day")}: ${equity.data?.day_key ?? "—"}`}
        />
        <KpiCard
          label={t("overview.daily_peak")}
          value={equity.data?.daily_peak_max.toFixed(2) ?? "—"}
          footer={`${t("overview.open_positions")}: ${equity.data?.open_positions ?? 0}`}
        />
        <KpiCard
          label={t("overview.total_peak")}
          value={equity.data?.total_peak_max.toFixed(2) ?? "—"}
          footer={`${t("overview.last_update")}: ${equity.data ? formatTime(equity.data.as_of) : "—"}`}
        />
        <KpiCard
          label={t("overview.open_positions")}
          value={equity.data?.open_positions ?? "—"}
          footer={`${t("overview.closed_pnl_all")}: ${closedPnl === undefined ? "—" : closedPnl.toFixed(2)}`}
        />
        <KpiCard
          label={t("overview.closed_pnl_all")}
          value={closedPnl === undefined ? "—" : closedPnl.toFixed(2)}
          footer={`${t("overview.open_positions")}: ${equity.data?.open_positions ?? 0}`}
          tone={closedTone}
        />
        <KpiCard
          label={t("overview.data_health")}
          value={ops.loading || dataRows === 0 ? "—" : staleCount}
          footer={`${t("overview.rows_total")}: ${dataRows} · ${t("overview.stale_rows")}: ${staleCount}`}
          tone={healthTone}
        />
      </div>

      <DataHealth
        data={ops.data}
        loading={ops.loading}
        error={ops.error}
        onRetry={ops.reload}
      />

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
                      <StatusBadge value={order.status} />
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
        {t("overview.last_update")}:{" "}
        {equity.data ? formatTime(equity.data.as_of) : "—"} ·{" "}
        <a className="text-sky-300" href="/live-dashboard">
          {t("nav.live_dashboard")}
        </a>
      </p>
    </div>
  );
}