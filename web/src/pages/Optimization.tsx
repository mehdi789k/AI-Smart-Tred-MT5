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
};

type OptimizeResult = {
  best_params: Record<string, unknown>;
  best_metric: number;
  windows: number;
  out_of_sample_metrics: number[];
  window_results: Array<{
    window_index: number;
    best_params: Record<string, unknown>;
    best_metric: number;
  }>;
};

const emptyForm = {
  strategy_id: "1",
  symbol: "EURUSD",
  timeframe: "M1",
  start: "",
  end: "",
  parameter_grid: '{\n  "fast": [3, 5],\n  "slow": [10, 20],\n  "allow_short": [true]\n}',
  in_sample_size: "40",
  out_of_sample_size: "30",
  step: "1",
};

export default function Optimization() {
  const { tx } = useI18n();
  const [strategies, setStrategies] = useState<Strategy[]>([]);
  const [form, setForm] = useState(emptyForm);
  const [result, setResult] = useState<OptimizeResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let alive = true;
    apiFetch<Strategy[]>("/api/strategies")
      .then((rows) => {
        if (alive) setStrategies(rows);
      })
      .catch(() => {
        if (alive) setStrategies([]);
      });
    return () => {
      alive = false;
    };
  }, []);

  async function run() {
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      const payload = await apiFetch<OptimizeResult>("/api/optimize", {
        method: "POST",
        body: JSON.stringify({
          strategy_id: Number(form.strategy_id),
          symbol: form.symbol,
          timeframe: form.timeframe,
          start_time: new Date(form.start).toISOString(),
          end_time: new Date(form.end).toISOString(),
          parameter_grid: JSON.parse(form.parameter_grid) as Record<string, unknown[]>,
          in_sample_size: Number(form.in_sample_size),
          out_of_sample_size: Number(form.out_of_sample_size),
          step: Number(form.step),
        }),
      });
      setResult(payload);
      setMessage(tx("پیش‌نمایش بهینه‌سازی آماده است", "Optimization preview is ready"));
    } catch (err) {
      setError(err instanceof Error ? err.message : tx("بهینه‌سازی ناموفق بود", "Optimization failed"));
    } finally {
      setBusy(false);
    }
  }

  async function apply() {
    if (!result) return;
    setBusy(true);
    setError(null);
    try {
      const strategy = strategies.find((item) => item.id === Number(form.strategy_id));
      if (!strategy) throw new Error("strategy_not_found");
      await apiFetch<Strategy>(`/api/strategies/${strategy.id}`, {
        method: "PATCH",
        body: JSON.stringify({
          name: strategy.name,
          type: strategy.type,
          symbol: strategy.symbol,
          timeframe: strategy.timeframe,
          parameters: result.best_params,
          enabled: strategy.enabled,
          allow_python_execution: false,
        }),
      });
      setMessage(tx("پارامترهای بهینه روی استراتژی اعمال شد", "Optimized parameters applied to strategy"));
    } catch (err) {
      setError(err instanceof Error ? err.message : tx("اعمال ناموفق بود", "Apply failed"));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold">{tx("بهینه‌سازی", "Optimization")}</h1>

      <Card title={tx("پیکربندی", "Configuration")}>
        <form
          onSubmit={(event) => {
            event.preventDefault();
            void run();
          }}
          className="grid grid-cols-2 gap-2 text-sm"
        >
          <select
            value={form.strategy_id}
            onChange={(event) => setForm({ ...form, strategy_id: event.target.value })}
            className="rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
          >
            {strategies.map((strategy) => (
              <option key={strategy.id} value={strategy.id}>
                {strategy.name}
              </option>
            ))}
          </select>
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
          <input
            type="datetime-local"
            value={form.start}
            onChange={(event) => setForm({ ...form, start: event.target.value })}
            className="rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
          />
          <input
            type="datetime-local"
            value={form.end}
            onChange={(event) => setForm({ ...form, end: event.target.value })}
            className="rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
          />
          <input
            value={form.in_sample_size}
            onChange={(event) => setForm({ ...form, in_sample_size: event.target.value })}
            placeholder={tx("in-sample", "in-sample")}
            className="rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
          />
          <input
            value={form.out_of_sample_size}
            onChange={(event) => setForm({ ...form, out_of_sample_size: event.target.value })}
            placeholder={tx("out-of-sample", "out-of-sample")}
            className="rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
          />
          <input
            value={form.step}
            onChange={(event) => setForm({ ...form, step: event.target.value })}
            placeholder={tx("step", "step")}
            className="rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
          />
          <textarea
            value={form.parameter_grid}
            onChange={(event) => setForm({ ...form, parameter_grid: event.target.value })}
            rows={6}
            className="col-span-2 rounded-md border border-slate-700 bg-slate-950 px-2 py-1 font-mono"
          />
          <button
            type="submit"
            disabled={busy || !form.start || !form.end}
            className="col-span-2 rounded-md bg-sky-600 px-3 py-1 disabled:opacity-50"
          >
            {busy ? tx("در حال اجرا…", "Running…") : tx("اجرا", "Run")}
          </button>
        </form>
      </Card>

      {error ? <ErrorState message={error} /> : null}
      {message ? <p role="status" className="text-sm text-emerald-300">{message}</p> : null}

      <Card title={tx("نتیجه", "Result")}>
        {busy ? <Loading /> : result ? (
          <div className="space-y-2 text-sm">
            <p>
              {tx("بهترین پارامترها:", "Best parameters:")}{" "}
              <code>{JSON.stringify(result.best_params)}</code> —{" "}
              {tx("امتیاز:", "Score:")} {result.best_metric} —{" "}
              {tx("پنجره‌ها:", "Windows:")} {result.windows}
            </p>
            {result.out_of_sample_metrics.length > 0 ? (
              <p>OOS: {result.out_of_sample_metrics.join(", ")}</p>
            ) : null}
            <button
              type="button"
              onClick={() => void apply()}
              disabled={busy}
              className="rounded-md bg-emerald-600 px-3 py-1 disabled:opacity-50"
            >
              {tx("اعمال روی استراتژی", "Apply to strategy")}
            </button>
          </div>
        ) : (
          <EmptyState
            title={tx("نتیجه‌ای بهینه‌سازی نشده", "No optimization result")}
          />
        )}
      </Card>
    </div>
  );
}