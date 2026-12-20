import { useEffect, useMemo, useState } from "react";
import { apiFetch } from "../api/client";
import { Card, EmptyState, ErrorState, Loading } from "../components/ui";
import { useI18n } from "../i18n";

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

type Decision = {
  id: number;
  strategy_id: number;
  symbol: string;
  timeframe: string;
  bar_time: string | null;
  strategy_side: string;
  ml_side: string | null;
  ml_score: number | null;
  ml_confidence: number | null;
  ml_reason: string;
  ml_evaluated: boolean;
  ml_filtered: boolean;
  model_id: number | null;
  model_version: number | null;
  created_at: string | null;
};

type ExecutionLog = {
  id: number;
  strategy_id: number;
  strategy_version: number;
  code_sha256: string;
  allowed: boolean;
  reason: string;
  created_at: string | null;
};

type TabId = "backtests" | "orders" | "decisions" | "execution";

const TABS: Array<{ id: TabId; key: string }> = [
  { id: "backtests", key: "logs.tab_backtests" },
  { id: "orders", key: "logs.tab_orders" },
  { id: "decisions", key: "logs.tab_decisions" },
  { id: "execution", key: "logs.tab_execution" },
];

function formatTime(value: string | null): string {
  if (!value) return "—";
  return value.slice(0, 16).replace("T", " ");
}

export default function Logs() {
  const { t } = useI18n();
  const [backtests, setBacktests] = useState<BacktestSummary[]>([]);
  const [orders, setOrders] = useState<OrderRow[]>([]);
  const [decisions, setDecisions] = useState<Decision[]>([]);
  const [execution, setExecution] = useState<ExecutionLog[]>([]);
  const [activeTab, setActiveTab] = useState<TabId>("backtests");
  const [query, setQuery] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let alive = true;
    setLoading(true);
    Promise.all([
      apiFetch<BacktestSummary[]>("/api/backtests"),
      apiFetch<OrderRow[]>("/api/orders?limit=50"),
      apiFetch<Decision[]>("/api/logs/decisions"),
      apiFetch<ExecutionLog[]>("/api/logs/execution"),
    ])
      .then(([backtestRows, orderRows, decisionRows, executionRows]) => {
        if (!alive) return;
        setBacktests(backtestRows);
        setOrders(orderRows);
        setDecisions(decisionRows);
        setExecution(executionRows);
        setError(null);
      })
      .catch(() => {
        if (alive) setError(t("logs.load_error"));
      })
      .finally(() => {
        if (alive) setLoading(false);
      });
    return () => {
      alive = false;
    };
  }, [t]);

  const matches = (row: object) =>
    JSON.stringify(row).toLowerCase().includes(query.toLowerCase());

  const filteredBacktests = useMemo(
    () => backtests.filter((row) => matches(row)),
    [backtests, query],
  );
  const filteredOrders = useMemo(
    () => orders.filter((row) => matches(row)),
    [orders, query],
  );
  const filteredDecisions = useMemo(
    () => decisions.filter((row) => matches(row)),
    [decisions, query],
  );
  const filteredExecution = useMemo(
    () => execution.filter((row) => matches(row)),
    [execution, query],
  );

  const content = () => {
    switch (activeTab) {
      case "orders":
        return filteredOrders.length === 0 ? (
          <EmptyState title={t("logs.no_orders")} />
        ) : (
          <table className="w-full text-sm">
            <thead>
              <tr className="text-slate-400">
                <th className="text-start">#</th>
                <th className="text-start">{t("logs.symbol")}</th>
                <th className="text-start">{t("logs.side")}</th>
                <th className="text-end">{t("logs.volume")}</th>
                <th className="text-start">{t("logs.result")}</th>
                <th className="text-start">{t("logs.time")}</th>
                <th className="text-start">{t("logs.ml_reason")}</th>
              </tr>
            </thead>
            <tbody>
              {filteredOrders.map((row) => (
                <tr key={row.order_id} className="border-t border-slate-800">
                  <td>{row.order_id}</td>
                  <td>{row.symbol}</td>
                  <td>{row.side}</td>
                  <td className="text-end">{row.volume}</td>
                  <td>{row.status}</td>
                  <td>{formatTime(row.created_at)}</td>
                  <td>{row.reject_reason ?? "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        );
      case "decisions":
        return filteredDecisions.length === 0 ? (
          <EmptyState title={t("logs.no_decisions")} />
        ) : (
          <table className="w-full text-xs">
            <thead>
              <tr className="text-slate-400">
                <th className="text-start">#</th>
                <th className="text-start">{t("logs.symbol")}</th>
                <th className="text-start">{t("logs.timeframe")}</th>
                <th className="text-start">{t("logs.side")}</th>
                <th className="text-start">{t("logs.ml_side")}</th>
                <th className="text-end">{t("logs.ml_score")}</th>
                <th className="text-end">{t("logs.ml_confidence")}</th>
                <th className="text-start">{t("logs.ml_reason")}</th>
                <th className="text-start">{t("logs.evaluated")}</th>
                <th className="text-start">{t("logs.filtered")}</th>
              </tr>
            </thead>
            <tbody>
              {filteredDecisions.map((row) => (
                <tr key={row.id} className="border-t border-slate-800">
                  <td>{row.id}</td>
                  <td>{row.symbol}</td>
                  <td>{row.timeframe}</td>
                  <td>{row.strategy_side}</td>
                  <td>{row.ml_side ?? "—"}</td>
                  <td className="text-end">{row.ml_score ?? "—"}</td>
                  <td className="text-end">{row.ml_confidence ?? "—"}</td>
                  <td>{row.ml_reason}</td>
                  <td>{String(row.ml_evaluated)}</td>
                  <td>{String(row.ml_filtered)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        );
      case "execution":
        return filteredExecution.length === 0 ? (
          <EmptyState title={t("logs.no_execution")} />
        ) : (
          <table className="w-full text-xs">
            <thead>
              <tr className="text-slate-400">
                <th className="text-start">#</th>
                <th className="text-start">{t("logs.strategy")}</th>
                <th className="text-start">{t("logs.version")}</th>
                <th className="text-start">{t("logs.allowed")}</th>
                <th className="text-start">{t("logs.result")}</th>
                <th className="text-start">{t("logs.time")}</th>
                <th className="text-start">{t("logs.sha")}</th>
              </tr>
            </thead>
            <tbody>
              {filteredExecution.map((row) => (
                <tr key={row.id} className="border-t border-slate-800">
                  <td>{row.id}</td>
                  <td>{row.strategy_id}</td>
                  <td>{row.strategy_version}</td>
                  <td>{String(row.allowed)}</td>
                  <td>{row.reason}</td>
                  <td>{formatTime(row.created_at)}</td>
                  <td className="font-mono">{row.code_sha256.slice(0, 12)}…</td>
                </tr>
              ))}
            </tbody>
          </table>
        );
      default:
        return filteredBacktests.length === 0 ? (
          <EmptyState title={t("logs.no_backtests")} />
        ) : (
          <table className="w-full text-sm">
            <thead>
              <tr className="text-slate-400">
                <th className="text-start">#</th>
                <th className="text-start">{t("logs.symbol")}</th>
                <th className="text-start">{t("logs.timeframe")}</th>
                <th className="text-start">{t("logs.result")}</th>
                <th className="text-end">{t("logs.net_profit")}</th>
              </tr>
            </thead>
            <tbody>
              {filteredBacktests.map((row) => (
                <tr key={row.id} className="border-t border-slate-800">
                  <td>{row.id}</td>
                  <td>{row.symbol}</td>
                  <td>{row.timeframe}</td>
                  <td>{row.status}</td>
                  <td className="text-end">{row.net_profit ?? "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        );
    }
  };

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold">{t("logs.title")}</h1>

      <Card title={t("logs.search")}>
        <input
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder={t("logs.placeholder")}
          className="w-full rounded-md border border-slate-700 bg-slate-950 px-3 py-2"
        />
      </Card>

      <div className="flex flex-wrap gap-2">
        {TABS.map((tab) => (
          <button
            key={tab.id}
            type="button"
            onClick={() => setActiveTab(tab.id)}
            aria-pressed={activeTab === tab.id}
            className={`rounded-md border px-3 py-1 text-sm ${
              activeTab === tab.id
                ? "border-sky-500 bg-sky-500/15 text-sky-200"
                : "border-slate-700 text-slate-400"
            }`}
          >
            {t(tab.key)}
          </button>
        ))}
      </div>

      {error ? <ErrorState message={error} /> : null}
      {loading ? <Loading label={t("common.loading")} /> : null}

      <Card title={t(TABS.find((tab) => tab.id === activeTab)?.key ?? "logs.title")}>
        {content()}
      </Card>
    </div>
  );
}