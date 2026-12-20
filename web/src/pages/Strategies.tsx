import { useEffect, useState } from "react";
import { apiFetch } from "../api/client";
import { Card, EmptyState, ErrorState, Loading } from "../components/ui";
import { useI18n } from "../i18n";

type Strategy = {
  id: number;
  name: string;
  type: string;
  symbol: string;
  timeframe: string;
  parameters: Record<string, unknown>;
  enabled: boolean;
  version: number;
};

type Version = {
  id: number;
  version: number;
  parameters: Record<string, unknown>;
  created_at: string;
};

type BacktestTrade = {
  side: string;
  entry_time: string;
  entry_price: number;
  exit_time: string;
  exit_price: number;
  bars_held: number;
  gross_pnl: number;
  contract_size: number;
  costs: number;
  net_pnl: number;
};

type BacktestDetail = {
  id: number;
  strategy_id: number;
  symbol: string;
  timeframe: string;
  start_time: string;
  end_time: string;
  status: string;
  final_equity: number | null;
  trade_count: number;
  win_rate: number | null;
  net_profit: number | null;
  trades: BacktestTrade[];
  equity_curve: Array<{ time: string; equity: number }>;
};

const emptyForm = {
  name: "",
  type: "sma",
  symbol: "EURUSD",
  timeframe: "M1",
  enabled: true,
  parameters: '{\n  "fast": 5,\n  "slow": 10,\n  "allow_short": true\n}',
};

export default function Strategies() {
  const { tx } = useI18n();
  const [strategies, setStrategies] = useState<Strategy[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [form, setForm] = useState(emptyForm);
  const [versions, setVersions] = useState<Version[]>([]);
  const [codeVersion, setCodeVersion] = useState(1);
  const [code, setCode] = useState("");
  const [diffFrom, setDiffFrom] = useState(1);
  const [diffTo, setDiffTo] = useState(2);
  const [diff, setDiff] = useState<unknown>(null);
  const [backtest, setBacktest] = useState({
    symbol: "EURUSD",
    timeframe: "M1",
    start: "",
    end: "",
    contract_size: "1",
    spread: "0",
    commission: "0",
    swap: "0",
    slippage: "0",
  });
  const [result, setResult] = useState<BacktestDetail | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const loadStrategies = async () => {
    const rows = await apiFetch<Strategy[]>("/api/strategies");
    setStrategies(rows);
    if (selectedId === null && rows.length > 0) setSelectedId(rows[0].id);
  };

  useEffect(() => {
    void loadStrategies();
  }, []);

  useEffect(() => {
    if (selectedId === null) {
      setVersions([]);
      return;
    }
    let alive = true;
    apiFetch<Version[]>(`/api/strategies/${selectedId}/versions`)
      .then((rows) => {
        if (alive) setVersions(rows);
      })
      .catch(() => {
        if (alive) setVersions([]);
      });
    return () => {
      alive = false;
    };
  }, [selectedId]);

  useEffect(() => {
    if (selectedId === null) return;
    let alive = true;
    apiFetch<{ code: string }>(
      `/api/strategies/${selectedId}/versions/${codeVersion}/code`,
    )
      .then((payload) => {
        if (alive) setCode(payload.code);
      })
      .catch(() => {
        if (alive) setCode("");
      });
    return () => {
      alive = false;
    };
  }, [selectedId, codeVersion]);

  const selected = strategies.find((strategy) => strategy.id === selectedId) ?? null;

  async function save(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      const payload = {
        name: form.name,
        type: form.type,
        symbol: form.symbol,
        timeframe: form.timeframe,
        parameters: JSON.parse(form.parameters) as Record<string, unknown>,
        enabled: form.enabled,
        allow_python_execution: false,
      };
      if (selectedId === null) {
        await apiFetch<Strategy>("/api/strategies", {
          method: "POST",
          body: JSON.stringify(payload),
        });
        setMessage(tx("استراتژی ساخته شد", "Strategy created"));
      } else {
        await apiFetch<Strategy>(`/api/strategies/${selectedId}`, {
          method: "PATCH",
          body: JSON.stringify(payload),
        });
        setMessage(tx("استراتژی بهروزرسانی شد", "Strategy updated"));
      }
      await loadStrategies();
    } catch (err) {
      setError(err instanceof Error ? err.message : tx("ذخیره ناموفق بود", "Save failed"));
    } finally {
      setBusy(false);
    }
  }

  async function loadBacktest() {
    if (selectedId === null) return;
    setBusy(true);
    setError(null);
    setResult(null);
    try {
      const created = await apiFetch<BacktestDetail>("/api/backtests", {
        method: "POST",
        body: JSON.stringify({
          strategy_id: selectedId,
          symbol: backtest.symbol,
          timeframe: backtest.timeframe,
          start_time: new Date(backtest.start).toISOString(),
          end_time: new Date(backtest.end).toISOString(),
          contract_size: Number(backtest.contract_size),
          spread: Number(backtest.spread),
          commission: Number(backtest.commission),
          swap: Number(backtest.swap),
          slippage: Number(backtest.slippage),
        }),
      });
      setResult(created);
      setMessage(tx("بکتست با پیش‌فرض‌ها اجرا شد", "Backtest run with defaults"));
    } catch (err) {
      setError(err instanceof Error ? err.message : tx("بکتست ناموفق بود", "Backtest failed"));
    } finally {
      setBusy(false);
    }
  }

  async function uploadCode() {
    if (selectedId === null) return;
    setBusy(true);
    setError(null);
    try {
      await apiFetch<unknown>(
        `/api/strategies/${selectedId}/versions/${codeVersion}/code?filename=strategy.py&code=${encodeURIComponent(code)}`,
        { method: "POST" },
      );
      setMessage(tx("کد آپلود شد", "Code uploaded"));
    } catch (err) {
      setError(err instanceof Error ? err.message : tx("آپلود کد ناموفق بود", "Upload code failed"));
    } finally {
      setBusy(false);
    }
  }

  async function runDiff() {
    if (selectedId === null) return;
    setError(null);
    try {
      const payload = await apiFetch<unknown>(
        `/api/strategies/${selectedId}/versions/${diffFrom}/diff/${diffTo}`,
      );
      setDiff(payload);
    } catch (err) {
      setError(err instanceof Error ? err.message : tx("diff ناموفق بود", "Diff failed"));
          }
  }

  async function runExecutionCheck() {
    if (selectedId === null) return;
    setError(null);
    try {
      const payload = await apiFetch<unknown>(
        `/api/strategies/${selectedId}/versions/${codeVersion}/execution-check?code=${encodeURIComponent(code)}`,
        { method: "POST" },
      );
      setMessage((JSON.stringify(payload) as string));
    } catch (err) {
      setError(err instanceof Error ? err.message : tx("check ناموفق بود", "Execution check failed"));
          }
  }

  async function downloadCsv() {
    if (!result) return;
    try {
      const response = await fetch(
        `/api/backtests/${result.id}/export?format=csv`,
        { headers: { Authorization: `Bearer ${localStorage.getItem("smart_trade_token") ?? ""}` } },
      );
      if (!response.ok) throw new Error("export failed");
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = `backtest-${result.id}.csv`;
      anchor.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(err instanceof Error ? err.message : tx("دانلود ناموفق بود", "Download failed"));
    }
  }

  async function deleteRun(id: number) {
    setError(null);
    try {
      await apiFetch<void>(`/api/backtests/${id}`, { method: "DELETE" });
      setResult(null);
      setMessage(tx("اجرا حذف شد", "Run deleted"));
          } catch (err) {
            setError(err instanceof Error ? err.message : tx("حذف ناموفق بود", "Delete failed"));
          }
  }

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold">{tx("استراتژیها و بکتست", "Strategies and backtests")}</h1>

            <div className="grid gap-4 md:grid-cols-2">
              <Card title={tx("لیست استراتژیها", "Strategies")}>
                {strategies.length === 0 ? (
                  <EmptyState title={tx("استراتژی‌ای وجود ندارد", "No strategies")} />
                ) : (
            <ul className="space-y-2 text-sm">
              {strategies.map((strategy) => (
                <li key={strategy.id}>
                  <button
                    type="button"
                    onClick={() => setSelectedId(strategy.id)}
                    className={`w-full rounded-md border px-3 py-2 text-start ${
                      selectedId === strategy.id
                        ? "border-sky-500 bg-sky-500/10"
                        : "border-slate-700"
                    }`}
                  >
                    {strategy.name} <span className="text-slate-400">({strategy.type})</span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </Card>

        <Card
                  title={
                    selectedId === null
                      ? tx("ساخت استراتژی", "Create strategy")
                      : tx("ویرایش استراتژی", "Edit strategy")
                  }
                >
                  <form onSubmit={save} className="space-y-2 text-sm">
                    <input
                      value={form.name}
                      onChange={(event) => setForm({ ...form, name: event.target.value })}
                      placeholder={tx("نام", "Name")}
                      className="w-full rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
                    />
                    <div className="grid grid-cols-2 gap-2">
                      <input
                        value={form.type}
                        onChange={(event) => setForm({ ...form, type: event.target.value })}
                        placeholder={tx("type", "type")}
                        className="rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
                      />
                      <input
                        value={form.symbol}
                        onChange={(event) => setForm({ ...form, symbol: event.target.value })}
                        placeholder={tx("نماد", "Symbol")}
                        className="rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
                      />
                      <input
                        value={form.timeframe}
                        onChange={(event) => setForm({ ...form, timeframe: event.target.value })}
                        placeholder={tx("timeframe", "timeframe")}
                        className="rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
                      />
                      <label className="flex items-center gap-2">
                        <input
                          type="checkbox"
                          checked={form.enabled}
                          onChange={(event) => setForm({ ...form, enabled: event.target.checked })}
                        />
                        {tx("فعال", "Enabled")}
                      </label>
                    </div>
                    <textarea
                      value={form.parameters}
                      onChange={(event) => setForm({ ...form, parameters: event.target.value })}
                      rows={5}
                      className="w-full rounded-md border border-slate-700 bg-slate-950 px-2 py-1 font-mono"
                    />
                    <button
                      type="submit"
                      disabled={busy}
                      className="rounded-md bg-sky-600 px-3 py-1 disabled:opacity-50"
                    >
                      {busy
                        ? tx("در حال ذخیره…", "Saving…")
                        : selectedId === null
                          ? tx("ساخت", "Create")
                          : tx("به‌روزرسانی", "Update")}
                    </button>
                  </form>
                </Card>
              </div>

      {error ? <ErrorState message={error} /> : null}
      {message ? <p role="status" className="text-sm text-emerald-300">{message}</p> : null}

      <div className="grid gap-4 md:grid-cols-2">
        <Card title={tx("نسخه‌ها و کد", "Versions and code")}>
          <div className="space-y-2 text-sm">
            <div className="flex flex-wrap gap-2">
              <select
                value={codeVersion}
                onChange={(event) => setCodeVersion(Number(event.target.value))}
                className="rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
              >
                {versions.map((version) => (
                  <option key={version.id} value={version.version}>
                    v{version.version}
                  </option>
                ))}
              </select>
              <button
                type="button"
                onClick={uploadCode}
                                disabled={busy}
                                className="rounded-md border border-slate-700 px-3 py-1"
                              >
                                {tx("آپلود کد", "Upload code")}
                              </button>
            </div>
            <textarea
              value={code}
              onChange={(event) => setCode(event.target.value)}
              rows={8}
              className="w-full rounded-md border border-slate-700 bg-slate-950 px-2 py-1 font-mono"
            />
            <div className="flex flex-wrap items-center gap-2">
              <input
                type="number"
                value={diffFrom}
                onChange={(event) => setDiffFrom(Number(event.target.value))}
                className="w-20 rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
              />
              <span>→</span>
              <input
                type="number"
                value={diffTo}
                onChange={(event) => setDiffTo(Number(event.target.value))}
                className="w-20 rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
              />
              <button type="button" onClick={runDiff} className="rounded-md border border-slate-700 px-3 py-1">
                              {tx("diff", "Diff")}
                            </button>
                            <button
                              type="button"
                              onClick={runExecutionCheck}
                              disabled={busy}
                              className="rounded-md border border-slate-700 px-3 py-1"
                            >
                              {tx("execution-check", "Execution check")}
                            </button>
            </div>
            {diff ? (
              <pre className="overflow-auto rounded-md bg-slate-950 p-2 text-xs">
                {JSON.stringify(diff, null, 2)}
              </pre>
            ) : null}
          </div>
        </Card>

        <Card title={tx("بکتست", "Backtest")}>
          <form
            onSubmit={(event) => {
              event.preventDefault();
              void loadBacktest();
            }}
            className="grid grid-cols-2 gap-2 text-sm"
          >
            <input
              value={backtest.symbol}
              onChange={(event) => setBacktest({ ...backtest, symbol: event.target.value })}
              placeholder={tx("نماد", "Symbol")}
                            className="rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
                          />
                          <input
                            value={backtest.timeframe}
                            onChange={(event) => setBacktest({ ...backtest, timeframe: event.target.value })}
                            placeholder={tx("timeframe", "timeframe")}
              className="rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
            />
            <input
              type="datetime-local"
              value={backtest.start}
              onChange={(event) => setBacktest({ ...backtest, start: event.target.value })}
              className="rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
            />
            <input
              type="datetime-local"
              value={backtest.end}
              onChange={(event) => setBacktest({ ...backtest, end: event.target.value })}
              className="rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
            />
            {["contract_size", "spread", "commission", "swap", "slippage"].map((key) => (
              <input
                key={key}
                value={backtest[key as keyof typeof backtest]}
                onChange={(event) =>
                  setBacktest({ ...backtest, [key]: event.target.value })
                }
                placeholder={key}
                className="rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
              />
            ))}
            <button
              type="submit"
              disabled={busy || !backtest.start || !backtest.end}
              className="col-span-2 rounded-md bg-sky-600 px-3 py-1 disabled:opacity-50"
            >
              {busy ? tx("در حال اجرا…", "Running…") : tx("اجرا", "Run")}
            </button>
          </form>

          {result ? (
            <div className="mt-3 space-y-2 text-sm">
              <p>
                {tx(
                                  "نهایی: {final_equity} — معامله: {trade_count} — سود: {net_profit} — برد: {win_rate}",
                                  "Final: {final_equity} — Trades: {trade_count} — Profit: {net_profit} — Win rate: {win_rate}",
                                )
                                  .replace("{final_equity}", String(result.final_equity ?? "—"))
                                  .replace("{trade_count}", String(result.trade_count))
                                  .replace("{net_profit}", String(result.net_profit ?? "—"))
                                  .replace("{win_rate}", String(result.win_rate ?? "—"))}
              </p>
              <div className="flex gap-2">
                <button type="button" onClick={downloadCsv} className="rounded-md border border-slate-700 px-2 py-1">
                                  {tx("دانلود CSV", "Download CSV")}
                                </button>
                                <button
                                  type="button"
                                  onClick={() => void deleteRun(result.id)}
                                  className="rounded-md border border-rose-700 px-2 py-1 text-rose-300"
                                >
                                  {tx("حذف اجرا", "Delete run")}
                                </button>
              </div>
              <svg viewBox="0 0 400 120" className="h-32 w-full" role="img" aria-label={tx("نمودار تناسب سرمایه", "Equity curve")}>
                <polyline
                  points={result.equity_curve
                    .map((point, index) => {
                      const max = Math.max(...result.equity_curve.map((item) => item.equity));
                      const min = Math.min(...result.equity_curve.map((item) => item.equity));
                      const span = max - min || 1;
                      const x = (index / Math.max(1, result.equity_curve.length - 1)) * 380 + 10;
                      const y = 100 - ((point.equity - min) / span) * 90;
                      return `${x},${y}`;
                    })
                    .join(" ")}
                  fill="none"
                  stroke="#38bdf8"
                  strokeWidth={2}
                />
              </svg>
              <table className="w-full text-xs">
                <thead>
                  <tr className="text-slate-400">
                    <th className="text-start">{tx("سمت", "Side")}</th>
                                        <th className="text-end">{tx("ورود", "Entry")}</th>
                                        <th className="text-end">{tx("خروج", "Exit")}</th>
                                        <th className="text-end">{tx("خالص", "Net")}</th>
                  </tr>
                </thead>
                <tbody>
                  {result.trades.map((trade, index) => (
                    <tr key={`${trade.entry_time}-${index}`} className="border-t border-slate-800">
                      <td>{trade.side}</td>
                      <td className="text-end">{trade.entry_price}</td>
                      <td className="text-end">{trade.exit_price}</td>
                      <td className="text-end">{trade.net_pnl}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <EmptyState title={tx("نتیجه‌ای اجرا نشده", "No result")} />
          )}
        </Card>
      </div>
    </div>
  );
}