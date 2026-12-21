import { useEffect, useMemo, useState } from "react";
import { apiFetch, apiFetchPage } from "../api/client";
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

type LogMeta = {
  retention: {
    days: number;
    max_rows: number;
    max_rows_per_table: number;
    purge_enabled: boolean;
    purge_mode: string;
    last_purged_at: string | null;
    note: string;
  };
  redaction: {
    fields: string[];
    secret_fields: string[];
    patterns: string[];
    ui_truncates: string[];
    note: string;
  };
  pagination: { default_limit: number; max_limit: number };
  counts: { decisions: number; execution: number };
};

type DecisionFilters = {
  symbol: string;
  timeframe: string;
  ml_evaluated: string;
};

type ExecutionFilters = {
  strategy_id: string;
  allowed: string;
};

type OrdersFilters = {
  symbol: string;
  status: string;
};

type TabId = "backtests" | "orders" | "decisions" | "execution";

const TABS: Array<{ id: TabId; key: string }> = [
  { id: "backtests", key: "logs.tab_backtests" },
  { id: "orders", key: "logs.tab_orders" },
  { id: "decisions", key: "logs.tab_decisions" },
  { id: "execution", key: "logs.tab_execution" },
];

const PAGE_SIZE_OPTIONS = [25, 50, 100];

function formatTime(value: string | null): string {
  if (!value) return "—";
  return value.slice(0, 16).replace("T", " ");
}

function Pagination({
  page,
  total,
  pageSize,
  onPrev,
  onNext,
}: {
  page: number;
  total: number;
  pageSize: number;
  onPrev: () => void;
  onNext: () => void;
}) {
  const { t } = useI18n();
  const totalPages = Math.max(1, Math.ceil(total / pageSize));
  return (
    <div className="mt-3 flex flex-wrap items-center gap-2 text-sm">
      <button
        type="button"
        onClick={onPrev}
        disabled={page === 0}
        className="rounded-md border border-slate-700 px-2 py-1 disabled:opacity-40"
      >
        {t("logs.previous")}
      </button>
      <span aria-live="polite">
        {t("logs.page_info", { page: page + 1, total: totalPages })}
      </span>
      <button
        type="button"
        onClick={onNext}
        disabled={page >= totalPages - 1}
        className="rounded-md border border-slate-700 px-2 py-1 disabled:opacity-40"
      >
        {t("logs.next")}
      </button>
    </div>
  );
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
  const [decisionFilters, setDecisionFilters] = useState<DecisionFilters>({
    symbol: "",
    timeframe: "",
    ml_evaluated: "",
  });
  const [executionFilters, setExecutionFilters] = useState<ExecutionFilters>({
    strategy_id: "",
    allowed: "",
  });
  const [ordersFilters, setOrdersFilters] = useState<OrdersFilters>({
    symbol: "",
    status: "",
  });
  const [decisionPage, setDecisionPage] = useState(0);
  const [executionPage, setExecutionPage] = useState(0);
  const [ordersPage, setOrdersPage] = useState(0);
  const [pageSize, setPageSize] = useState(50);
  const [decisionTotal, setDecisionTotal] = useState(0);
  const [executionTotal, setExecutionTotal] = useState(0);
  const [ordersTotal, setOrdersTotal] = useState(0);
  const [meta, setMeta] = useState<LogMeta | null>(null);

  useEffect(() => {
    let alive = true;
    setLoading(true);

    const decisionParams = new URLSearchParams({
      limit: String(pageSize),
      offset: String(decisionPage * pageSize),
    });
    if (decisionFilters.symbol) {
      decisionParams.set("symbol", decisionFilters.symbol);
    }
    if (decisionFilters.timeframe) {
      decisionParams.set("timeframe", decisionFilters.timeframe);
    }
    if (decisionFilters.ml_evaluated) {
      decisionParams.set("ml_evaluated", decisionFilters.ml_evaluated);
    }

    const executionParams = new URLSearchParams({
      limit: String(pageSize),
      offset: String(executionPage * pageSize),
    });
    if (executionFilters.strategy_id) {
      executionParams.set("strategy_id", executionFilters.strategy_id);
    }
    if (executionFilters.allowed) {
      executionParams.set("allowed", executionFilters.allowed);
    }

    const ordersParams = new URLSearchParams({
      limit: String(pageSize),
      offset: String(ordersPage * pageSize),
    });
    if (ordersFilters.symbol) {
      ordersParams.set("symbol", ordersFilters.symbol);
    }
    if (ordersFilters.status) {
      ordersParams.set("status", ordersFilters.status);
    }

    Promise.all([
      apiFetch<BacktestSummary[]>("/api/backtests"),
      apiFetch<OrderRow[]>(`/api/orders?${ordersParams.toString()}`),
      apiFetch<number>(`/api/orders/count?${ordersParams.toString()}`),
      apiFetchPage<Decision[]>(`/api/logs/decisions?${decisionParams.toString()}`),
      apiFetchPage<ExecutionLog[]>(`/api/logs/execution?${executionParams.toString()}`),
      apiFetch<LogMeta>("/api/logs/meta"),
    ])
      .then(
        ([backtestRows, orderRows, orderCount, decisionPageData, executionPageData, metaData]) => {
          if (!alive) return;
          setBacktests(backtestRows);
          setOrders(orderRows);
          setOrdersTotal(orderCount);
          setDecisions(decisionPageData.items);
          setDecisionTotal(decisionPageData.total);
          setExecution(executionPageData.items);
          setExecutionTotal(executionPageData.total);
          setMeta(metaData);
          setError(null);
        },
      )
      .catch(() => {
        if (alive) setError(t("logs.load_error"));
      })
      .finally(() => {
        if (alive) setLoading(false);
      });
    return () => {
      alive = false;
    };
  }, [t, decisionPage, executionPage, ordersPage, pageSize, decisionFilters, executionFilters, ordersFilters]);

  const matches = (row: object) =>
    JSON.stringify(row).toLowerCase().includes(query.toLowerCase());

  const filteredBacktests = useMemo(
    () => backtests.filter((row) => matches(row)),
    [backtests, query],
  );
  const filteredDecisions = useMemo(
    () => decisions.filter((row) => matches(row)),
    [decisions, query],
  );
  const filteredOrders = useMemo(
    () => orders.filter((row) => matches(row)),
    [orders, query],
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

      <Card title={t("logs.filters")}>
        <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
          <label className="flex flex-col gap-1 text-xs text-slate-400">
            {t("logs.symbol_filter")}
            <input
              value={decisionFilters.symbol}
              onChange={(event) => {
                setDecisionFilters((current) => ({
                  ...current,
                  symbol: event.target.value,
                }));
                setDecisionPage(0);
              }}
              className="rounded-md border border-slate-700 bg-slate-950 px-2 py-1 text-sm"
            />
          </label>
          <label className="flex flex-col gap-1 text-xs text-slate-400">
            {t("logs.timeframe_filter")}
            <input
              value={decisionFilters.timeframe}
              onChange={(event) => {
                setDecisionFilters((current) => ({
                  ...current,
                  timeframe: event.target.value,
                }));
                setDecisionPage(0);
              }}
              className="rounded-md border border-slate-700 bg-slate-950 px-2 py-1 text-sm"
            />
          </label>
          <label className="flex flex-col gap-1 text-xs text-slate-400">
            {t("logs.evaluated_filter")}
            <select
              value={decisionFilters.ml_evaluated}
              onChange={(event) => {
                setDecisionFilters((current) => ({
                  ...current,
                  ml_evaluated: event.target.value,
                }));
                setDecisionPage(0);
              }}
              className="rounded-md border border-slate-700 bg-slate-950 px-2 py-1 text-sm"
            >
              <option value="">—</option>
              <option value="true">{t("logs.yes")}</option>
              <option value="false">{t("logs.no")}</option>
            </select>
          </label>
          <label className="flex flex-col gap-1 text-xs text-slate-400">
            {t("logs.page_size")}
            <select
              value={pageSize}
              onChange={(event) => {
                setPageSize(Number(event.target.value));
                setDecisionPage(0);
                setExecutionPage(0);
                setOrdersPage(0);
              }}
              className="rounded-md border border-slate-700 bg-slate-950 px-2 py-1 text-sm"
            >
              {PAGE_SIZE_OPTIONS.map((size) => (
                <option key={size} value={size}>
                  {size}
                </option>
              ))}
            </select>
          </label>
          {activeTab === "orders" ? (
            <>
              <label className="flex flex-col gap-1 text-xs text-slate-400">
                {t("logs.orders_symbol_filter")}
                <input
                  value={ordersFilters.symbol}
                  onChange={(event) => {
                    setOrdersFilters((current) => ({
                      ...current,
                      symbol: event.target.value,
                    }));
                    setOrdersPage(0);
                  }}
                  className="rounded-md border border-slate-700 bg-slate-950 px-2 py-1 text-sm"
                />
              </label>
              <label className="flex flex-col gap-1 text-xs text-slate-400">
                {t("logs.orders_status_filter")}
                <select
                  value={ordersFilters.status}
                  onChange={(event) => {
                    setOrdersFilters((current) => ({
                      ...current,
                      status: event.target.value,
                    }));
                    setOrdersPage(0);
                  }}
                  className="rounded-md border border-slate-700 bg-slate-950 px-2 py-1 text-sm"
                >
                  <option value="">—</option>
                  <option value="filled">{t("logs.filled")}</option>
                  <option value="rejected">{t("logs.rejected")}</option>
                  <option value="pending">{t("logs.pending")}</option>
                </select>
              </label>
            </>
          ) : null}
        </div>
        {activeTab === "execution" ? (
          <div className="mt-2 grid gap-2 sm:grid-cols-2">
            <label className="flex flex-col gap-1 text-xs text-slate-400">
              {t("logs.strategy_id_filter")}
              <input
                type="number"
                value={executionFilters.strategy_id}
                onChange={(event) => {
                  setExecutionFilters((current) => ({
                    ...current,
                    strategy_id: event.target.value,
                  }));
                  setExecutionPage(0);
                }}
                className="rounded-md border border-slate-700 bg-slate-950 px-2 py-1 text-sm"
              />
            </label>
            <label className="flex flex-col gap-1 text-xs text-slate-400">
              {t("logs.allowed_filter")}
              <select
                value={executionFilters.allowed}
                onChange={(event) => {
                  setExecutionFilters((current) => ({
                    ...current,
                    allowed: event.target.value,
                  }));
                  setExecutionPage(0);
                }}
                className="rounded-md border border-slate-700 bg-slate-950 px-2 py-1 text-sm"
              >
                <option value="">—</option>
                <option value="true">{t("logs.yes")}</option>
                <option value="false">{t("logs.no")}</option>
              </select>
            </label>
          </div>
        ) : null}
      </Card>

      <Card title={t("logs.retention")}>
        {meta && meta.retention && meta.redaction && meta.counts ? (
          <div className="grid gap-1 text-sm sm:grid-cols-2">
            <p>
              {t("logs.retention_days")}:{" "}
              <span className="font-mono">{meta.retention.days}</span>
            </p>
            <p>
              {t("logs.retention_rows")}:{" "}
              <span className="font-mono">{meta.retention.max_rows}</span>
            </p>
            <p>
              {t("logs.retention_purge")}:{" "}
              {meta.retention.purge_enabled ? t("logs.yes") : t("logs.no")}
            </p>
            <p>
              {t("logs.retention_purge_mode")}:{" "}
              {meta.retention.purge_mode === "manual"
                ? t("logs.manual")
                : meta.retention.purge_mode}
            </p>
            <p>
              {t("logs.retention_last_purge")}:{" "}
              {meta.retention.last_purged_at
                ? formatTime(meta.retention.last_purged_at)
                : "—"}
            </p>
            <p>
              {t("logs.decisions_count")}:{" "}
              <span className="font-mono">{meta.counts.decisions}</span>
            </p>
            <p>
              {t("logs.execution_count")}:{" "}
              <span className="font-mono">{meta.counts.execution}</span>
            </p>
            <p className="sm:col-span-2">
              {t("logs.redaction_fields")}:{" "}
              <span className="font-mono">
                {meta.redaction.fields.join(", ")}
              </span>
            </p>
            <p className="text-xs text-slate-400 sm:col-span-2">
              {meta.redaction.note}
            </p>
            <p className="text-xs text-slate-400 sm:col-span-2">
              {meta.retention.note}
            </p>
          </div>
        ) : (
          <EmptyState title={t("logs.retention")} />
        )}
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
        {activeTab === "decisions" && decisionTotal > 0 ? (
          <Pagination
            page={decisionPage}
            total={decisionTotal}
            pageSize={pageSize}
            onPrev={() => setDecisionPage((page) => Math.max(0, page - 1))}
            onNext={() => setDecisionPage((page) => page + 1)}
          />
        ) : null}
        {activeTab === "execution" && executionTotal > 0 ? (
          <Pagination
            page={executionPage}
            total={executionTotal}
            pageSize={pageSize}
            onPrev={() => setExecutionPage((page) => Math.max(0, page - 1))}
            onNext={() => setExecutionPage((page) => page + 1)}
          />
        ) : null}
        {activeTab === "orders" && ordersTotal > 0 ? (
          <Pagination
            page={ordersPage}
            total={ordersTotal}
            pageSize={pageSize}
            onPrev={() => setOrdersPage((page) => Math.max(0, page - 1))}
            onNext={() => setOrdersPage((page) => page + 1)}
          />
        ) : null}
      </Card>
    </div>
  );
}