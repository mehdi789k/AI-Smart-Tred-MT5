import { useEffect, useState } from "react";
import { apiFetch } from "../api/client";
import { Card, EmptyState, ErrorState, Loading } from "../components/ui";

type Snapshot = {
  id: number;
  symbol: string;
  timeframe: string;
  strategy_score: number;
  ml_score: number;
  score_total: number;
  components: Record<string, number>;
  created_at: string;
};

type Weights = {
  strategy_total: number;
  ml_total: number;
  strategy_shares: Record<string, number>;
  ml_shares: Record<string, number>;
  flat_weights: Record<string, number>;
  last_change: { reason: string | null } | null;
};

const emptyForm = {
  symbol: "EURUSD",
  timeframe: "M1",
  expectancy_r: "0.2",
  profit_factor: "1.5",
  max_drawdown_pct: "0.1",
  win_rate: "0.55",
  sharpe: "1.0",
  sortino: "1.2",
  trade_count: "40",
  cost_sensitivity: "0.1",
  freshness_days: "2",
  confidence: "0.7",
  precision: "0.65",
  recall: "0.6",
  calibration_error: "0.05",
  drift: "0.02",
  sample_size: "500",
  ml_freshness_days: "1",
  strategy_id: "",
  backtest_run_id: "",
  model_id: "",
};

export default function Scoring() {
  const [snapshots, setSnapshots] = useState<Snapshot[]>([]);
  const [weights, setWeights] = useState<Weights | null>(null);
  const [weightForm, setWeightForm] = useState({
    strategy_total: "0.75",
    ml_total: "0.25",
    reason: "",
  });
  const [form, setForm] = useState(emptyForm);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = async () => {
    setBusy(true);
    setError(null);
    try {
      const [rows, weightRows] = await Promise.all([
        apiFetch<Snapshot[]>("/api/scores?limit=20"),
        apiFetch<Weights>("/api/scores/weights"),
      ]);
      setSnapshots(rows);
      setWeights(weightRows);
      setWeightForm({
        strategy_total: String(weightRows.strategy_total),
        ml_total: String(weightRows.ml_total),
        reason: "",
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "خطای دریافت امتیازها");
    } finally {
      setBusy(false);
    }
  };

  useEffect(() => {
    void load();
  }, []);

  async function create() {
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      const payload = {
        symbol: form.symbol,
        timeframe: form.timeframe,
        strategy: {
          expectancy_r: Number(form.expectancy_r),
          profit_factor: Number(form.profit_factor),
          max_drawdown_pct: Number(form.max_drawdown_pct),
          win_rate: Number(form.win_rate),
          sharpe: Number(form.sharpe),
          sortino: Number(form.sortino),
          trade_count: Number(form.trade_count),
          cost_sensitivity: Number(form.cost_sensitivity),
          freshness_days: Number(form.freshness_days),
        },
        ml: {
          confidence: Number(form.confidence),
          precision: Number(form.precision),
          recall: Number(form.recall),
          calibration_error: Number(form.calibration_error),
          drift: Number(form.drift),
          sample_size: Number(form.sample_size),
          freshness_days: Number(form.ml_freshness_days),
        },
        strategy_id: form.strategy_id ? Number(form.strategy_id) : null,
        backtest_run_id: form.backtest_run_id ? Number(form.backtest_run_id) : null,
        model_id: form.model_id ? Number(form.model_id) : null,
      };
      await apiFetch<Snapshot>("/api/scores", { method: "POST", body: JSON.stringify(payload) });
      setMessage("اسنپ‌شات امتیاز ساخته شد");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "ساخت امتیاز ناموفق بود");
    } finally {
      setBusy(false);
    }
  }

  async function updateWeights() {
    if (!weights) return;
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      await apiFetch<Weights>("/api/scores/weights", {
        method: "POST",
        body: JSON.stringify({
          weights: {
            strategy_total: Number(weightForm.strategy_total),
            ml_total: Number(weightForm.ml_total),
            strategy_shares: weights.strategy_shares,
            ml_shares: weights.ml_shares,
          },
          reason: weightForm.reason.trim() || "ui update",
        }),
      });
      setMessage("وزن‌های امتیاز بهروزرسانی شد");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "تغییر وزن‌ها ناموفق بود");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold">امتیاز</h1>

      <Card title="وزن‌های امتیاز">
        {weights ? (
          <div className="text-sm">
            <p>
              استراتژی: {weights.strategy_total} — ML: {weights.ml_total}
            </p>
            <ul className="mt-1 flex flex-wrap gap-2 text-xs text-slate-400">
              {Object.entries(weights.flat_weights).map(([key, value]) => (
                <li key={key} className="rounded border border-slate-700 px-2 py-1">
                  {key}: {value}
                </li>
              ))}
            </ul>
            {weights.last_change ? (
              <p className="mt-1 text-xs text-slate-400">
                آخرین تغییر: {weights.last_change.reason ?? "—"}
              </p>
            ) : null}
            <div className="mt-2 flex flex-wrap items-end gap-2">
              <label className="text-sm">
                استراتژی (مجموع)
                <input
                  value={weightForm.strategy_total}
                  onChange={(event) =>
                    setWeightForm({ ...weightForm, strategy_total: event.target.value })
                  }
                  className="mr-2 w-24 rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
                />
              </label>
              <label className="text-sm">
                ML (مجموع)
                <input
                  value={weightForm.ml_total}
                  onChange={(event) =>
                    setWeightForm({ ...weightForm, ml_total: event.target.value })
                  }
                  className="mr-2 w-24 rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
                />
              </label>
              <label className="text-sm">
                دلیل
                <input
                  value={weightForm.reason}
                  onChange={(event) => setWeightForm({ ...weightForm, reason: event.target.value })}
                  className="mr-2 w-40 rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
                />
              </label>
              <button
                type="button"
                disabled={busy}
                onClick={() => void updateWeights()}
                className="rounded-md bg-amber-600 px-3 py-1 disabled:opacity-50"
              >
                تغییر وزن‌ها
              </button>
            </div>
          </div>
        ) : (
          <Loading />
        )}
      </Card>

      <Card title="اسنپ‌شات جدید">
        <form
          onSubmit={(event) => {
            event.preventDefault();
            void create();
          }}
          className="grid grid-cols-2 gap-2 text-sm"
        >
          <input
            value={form.symbol}
            onChange={(event) => setForm({ ...form, symbol: event.target.value })}
            placeholder="نماد"
            className="rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
          />
          <input
            value={form.timeframe}
            onChange={(event) => setForm({ ...form, timeframe: event.target.value })}
            placeholder="timeframe"
            className="rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
          />
          <input
            value={form.expectancy_r}
            onChange={(event) => setForm({ ...form, expectancy_r: event.target.value })}
            placeholder="expectancy_r"
            className="rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
          />
          <input
            value={form.win_rate}
            onChange={(event) => setForm({ ...form, win_rate: event.target.value })}
            placeholder="win_rate"
            className="rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
          />
          <input
            value={form.trade_count}
            onChange={(event) => setForm({ ...form, trade_count: event.target.value })}
            placeholder="trade_count"
            className="rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
          />
          <input
            value={form.cost_sensitivity}
            onChange={(event) => setForm({ ...form, cost_sensitivity: event.target.value })}
            placeholder="cost_sensitivity"
            className="rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
          />
          <input
            value={form.confidence}
            onChange={(event) => setForm({ ...form, confidence: event.target.value })}
            placeholder="ML confidence"
            className="rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
          />
          <input
            value={form.sample_size}
            onChange={(event) => setForm({ ...form, sample_size: event.target.value })}
            placeholder="ML sample_size"
            className="rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
          />
          <input
            value={form.strategy_id}
            onChange={(event) => setForm({ ...form, strategy_id: event.target.value })}
            placeholder="strategy_id (اختیاری)"
            className="rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
          />
          <input
            value={form.model_id}
            onChange={(event) => setForm({ ...form, model_id: event.target.value })}
            placeholder="model_id (اختیاری)"
            className="rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
          />
          <button
            type="submit"
            disabled={busy}
            className="col-span-2 rounded-md bg-sky-600 px-3 py-1 disabled:opacity-50"
          >
            {busy ? "در حال اجرا…" : "ساخت امتیاز"}
          </button>
        </form>
      </Card>

      {error ? <ErrorState message={error} /> : null}
      {message ? <p role="status" className="text-sm text-emerald-300">{message}</p> : null}

      <Card title="آخرین اسنپ‌شات‌ها">
        {snapshots.length === 0 ? (
          <EmptyState title="اسنپ‌شاتی وجود ندارد" />
        ) : (
          <table className="w-full text-sm">
            <thead>
              <tr className="text-slate-400">
                <th className="text-start">نماد</th>
                <th className="text-start">تایم‌فریم</th>
                <th className="text-end">استراتژی</th>
                <th className="text-end">ML</th>
                <th className="text-end">جمع</th>
                <th className="text-start">اجزای شفاف</th>
              </tr>
            </thead>
            <tbody>
              {snapshots.map((row) => (
                <tr key={row.id} className="border-t border-slate-800">
                  <td>{row.symbol}</td>
                  <td>{row.timeframe}</td>
                  <td className="text-end">{row.strategy_score}</td>
                  <td className="text-end">{row.ml_score}</td>
                  <td className="text-end font-medium">{row.score_total}</td>
                  <td className="text-xs text-slate-400">
                    {JSON.stringify(row.components)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>
    </div>
  );
}