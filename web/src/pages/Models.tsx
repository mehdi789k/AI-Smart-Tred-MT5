import { useEffect, useState } from "react";
import { apiFetch } from "../api/client";
import { Card, EmptyState, ErrorState } from "../components/ui";
import { useI18n } from "../i18n";

type Metadata = {
  data?: {
    source?: string;
    rows?: number;
    bars_start_utc?: string | null;
    bars_end_utc?: string | null;
    trades_start_utc?: string | null;
    trades_end_utc?: string | null;
    fingerprint?: string;
  };
  split?: {
    train?: [number, number];
    val?: [number, number];
    test?: [number, number];
    n_train?: number;
    n_val?: number;
    n_test?: number;
    purge?: number;
    embargo?: number;
    gap?: number;
  };
  leakage?: {
    pass?: boolean;
    causal_features?: boolean;
    test_after_val?: boolean;
    checks?: string[];
  };
  provenance?: {
    trained_at?: string;
    trained_by?: string;
    libraries?: Record<string, string>;
  };
};

type Model = {
  id: number;
  symbol: string;
  timeframe: string;
  version: number;
  model_type: string;
  status: string;
  is_active: boolean;
  metrics: Record<string, number>;
  metadata: Metadata;
};

type Run = {
  id: number;
  symbol: string;
  timeframe: string;
  model_type: string;
  status: string;
  metrics: Record<string, number>;
  metadata: Metadata;
};

function num(metrics: Record<string, number>, key: string): number | null {
  const value = metrics[key];
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

function fmt(value: number | null, digits = 4): string {
  return value === null ? "—" : value.toFixed(digits);
}

function shortHash(value?: string): string {
  return value ? value.slice(0, 12) : "—";
}

function iso(value?: string | null): string {
  return value ? value.replace("T", " ").slice(0, 19) : "—";
}

function range(start?: string | null, end?: string | null): string {
  return start && end ? `${iso(start)} → ${iso(end)}` : "—";
}

function sliceLabel(slice?: [number, number]): string {
  return slice ? `${slice[0]}–${slice[1]}` : "—";
}

function leakageLabel(metadata: Metadata, tx: (fa: string, en: string) => string): string {
  if (!metadata.leakage) return tx("نامعلوم", "Unknown");
  return metadata.leakage.pass === true ? tx("پاس", "Pass") : tx("شکست", "Fail");
}

function OosBlock({
  metrics,
  metadata,
  tx,
}: {
  metrics: Record<string, number>;
  metadata: Metadata;
  tx: (fa: string, en: string) => string;
}) {
  return (
    <div className="mt-2 grid gap-1 text-xs text-slate-300 sm:grid-cols-2">
      <span>
        {tx("دقت OOS:", "OOS accuracy:")} <b>{fmt(num(metrics, "test_accuracy"))}</b> —{" "}
        {tx("خط پایه:", "Baseline:")}{" "}
        {fmt(num(metrics, "test_baseline_accuracy"))} — {tx("فاصله:", "Gap:")}{" "}
        {fmt(num(metrics, "test_overfit_gap"))}
      </span>
      <span>
        {tx("دقت/بازیابی/F1 OOS:", "OOS precision/recall/F1:")}{" "}
        {fmt(num(metrics, "test_precision"))} /{" "}
        {fmt(num(metrics, "test_recall"))} / {fmt(num(metrics, "test_f1"))}
      </span>
      <span>
        {tx("تعداد تست:", "Test samples:")} {fmt(num(metrics, "n_test"), 0)} —{" "}
        {tx("نرخ مثبت:", "Positive rate:")}{" "}
        {fmt(num(metrics, "test_positive_rate"))}
      </span>
      <span>
        Leakage: <b>{leakageLabel(metadata, tx)}</b>
        {metadata.leakage?.causal_features === false
          ? tx(" — هشدار: ویژگی آینده‌نگر", " — warning: lookahead feature")
          : ""}
      </span>
    </div>
  );
}

function ProvenanceBlock({
  metadata,
  tx,
}: {
  metadata: Metadata;
  tx: (fa: string, en: string) => string;
}) {
  const data = metadata.data;
  const split = metadata.split;
  return (
    <details className="mt-2 text-xs text-slate-400">
      <summary className="cursor-pointer">
        {tx("منبع داده و پروونانس", "Data source and provenance")}
      </summary>
      <div className="mt-1 grid gap-1 sm:grid-cols-2">
        <span>
          {tx("منبع:", "Source:")} {data?.source ?? "—"} — {tx("ردیف‌ها:", "Rows:")}{" "}
          {fmt(data?.rows ?? null, 0)}
        </span>
        <span>{tx("دستهٔ زمانی:", "Bars:")} {range(data?.bars_start_utc, data?.bars_end_utc)}</span>
        <span>{tx("تریدها:", "Trades:")} {range(data?.trades_start_utc, data?.trades_end_utc)}</span>
        <span>
          fingerprint: <code className="text-slate-300">{shortHash(data?.fingerprint)}</code>
        </span>
        <span>
          {tx("split train/val/test:", "Split train/val/test:")}{" "}
          {sliceLabel(split?.train)} / {sliceLabel(split?.val)} / {sliceLabel(split?.test)}
        </span>
        <span>
          {tx("purge/embargo:", "Purge/embargo:")} {split?.purge ?? "—"} /{" "}
          {split?.embargo ?? "—"} ({tx("gap", "gap")} {split?.gap ?? "—"})
        </span>
        <span>
          {tx("trained_at:", "Trained at:")} {iso(metadata.provenance?.trained_at)} —{" "}
          {tx("by:", "By:")} {metadata.provenance?.trained_by ?? "—"}
        </span>
        <span>
          sklearn: {metadata.provenance?.libraries?.sklearn ?? "—"}
        </span>
      </div>
    </details>
  );
}

export default function Models() {
  const { tx } = useI18n();
  const [models, setModels] = useState<Model[]>([]);
  const [runs, setRuns] = useState<Run[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<number | null>(null);
  const [registeringId, setRegisteringId] = useState<number | null>(null);
  const [tradeSymbol, setTradeSymbol] = useState("EURUSD");
  const [tradeTimeframe, setTradeTimeframe] = useState("M1");
  const [tradeModel, setTradeModel] = useState("logistic_regression");
  const [tradeBusy, setTradeBusy] = useState(false);

  useEffect(() => {
    let alive = true;
    apiFetch<Model[]>("/api/ml/models")
      .then((rows) => {
        if (alive) setModels(rows);
      })
      .catch(() => {
        if (alive) setError(tx("خطای دریافت مدل‌ها", "Failed to load models"));
      });
    apiFetch<Run[]>("/api/ml/training/runs")
      .then((rows) => {
        if (alive) setRuns(rows);
      })
      .catch(() => {
        if (alive) setError((current) => current ?? tx("خطای اجرای آموزش", "Training run failed"));
      });
    return () => {
      alive = false;
    };
  }, []);

  async function refresh() {
    const [modelRows, runRows] = await Promise.all([
      apiFetch<Model[]>("/api/ml/models"),
      apiFetch<Run[]>("/api/ml/training/runs"),
    ]);
    setModels(modelRows);
    setRuns(runRows);
  }

  async function trainFromTrades() {
    setTradeBusy(true);
    setError(null);
    setMessage(null);
    try {
      await apiFetch<Model>("/api/ml/training/runs/from-trades", {
        method: "POST",
        body: JSON.stringify({
          symbol: tradeSymbol,
          timeframe: tradeTimeframe,
          model_type: tradeModel,
        }),
      });
      setMessage(tx("مدل از تریدهای تکمیلشده ساخته شد", "Model built from completed trades"));
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : tx("آموزش از تریدها ناموفق بود", "Training from trades failed"));
    } finally {
      setTradeBusy(false);
    }
  }

  async function registerRun(runId: number) {
    setRegisteringId(runId);
    setError(null);
    setMessage(null);
    try {
      await apiFetch<Model>("/api/ml/models", {
        method: "POST",
        body: JSON.stringify({ run_id: runId }),
      });
      setMessage(tx("اجرا به عنوان مدل ثبت شد", "Run registered as model"));
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : tx("ثبت مدل ناموفق بود", "Register model failed"));
    } finally {
      setRegisteringId(null);
    }
  }

  async function promote(modelId: number) {
    setBusyId(modelId);
    setError(null);
    setMessage(null);
    try {
      await apiFetch<Model>(`/api/ml/models/${modelId}/promote`, { method: "POST" });
      setMessage(tx("مدل به فعال/تأییدشده ارتقا یافت", "Model promoted to active/verified"));
      const rows = await apiFetch<Model[]>("/api/ml/models");
      setModels(rows);
    } catch (err) {
      setError(err instanceof Error ? err.message : tx("promote ناموفق بود", "Promote failed"));
    } finally {
      setBusyId(null);
    }
  }

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold">{tx("مدل‌ها و آموزش", "Models and training")}</h1>

      <Card title={tx("مدل‌های ثبت‌شده", "Registered models")}>
        {error ? <ErrorState message={error} /> : models.length === 0 ? (
          <EmptyState title={tx("مدلی ثبت نشده", "No models")} />
        ) : (
          <ul className="divide-y divide-slate-800 text-sm">
            {models.map((model) => (
              <li key={String(model.id)} className="py-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span>
                    {String(model.symbol)} / {String(model.timeframe)} — v
                    {String(model.version)} — {String(model.model_type)} —{" "}
                    {String(model.status)}
                  </span>
                  <div className="flex items-center gap-2">
                    <span className="text-xs text-slate-400">
                      {model.is_active ? tx("فعال", "Active") : tx("نامفعال", "Inactive")}
                    </span>
                    <button
                      type="button"
                      disabled={busyId === Number(model.id)}
                      onClick={() => void promote(Number(model.id))}
                      className="rounded-md border border-slate-700 px-3 py-1"
                    >
                      {busyId === Number(model.id)
                        ? tx("در حال ارتقا…", "Promoting…")
                        : tx("promote", "Promote")}
                    </button>
                  </div>
                </div>
                <OosBlock metrics={model.metrics} metadata={model.metadata} tx={tx} />
                <ProvenanceBlock metadata={model.metadata} tx={tx} />
              </li>
            ))}
          </ul>
        )}
      </Card>

      <Card title={tx("آموزش از تریدهای تکمیلشده", "Train from completed trades")}>
        <div className="grid gap-2 text-sm md:grid-cols-4">
          <input
            value={tradeSymbol}
            onChange={(event) => setTradeSymbol(event.target.value)}
            placeholder={tx("نماد", "Symbol")}
            className="rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
          />
          <input
            value={tradeTimeframe}
            onChange={(event) => setTradeTimeframe(event.target.value)}
            placeholder={tx("timeframe", "timeframe")}
            className="rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
          />
          <select
            value={tradeModel}
            onChange={(event) => setTradeModel(event.target.value)}
            className="rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
          >
            <option value="logistic_regression">logistic_regression</option>
            <option value="random_forest">random_forest</option>
            <option value="gradient_boosting">gradient_boosting</option>
          </select>
          <button
            type="button"
            disabled={tradeBusy}
            onClick={() => void trainFromTrades()}
            className="rounded-md bg-emerald-600 px-3 py-1 disabled:opacity-50"
          >
            {tradeBusy ? tx("در حال آموزش…", "Training…") : tx("آموزش از تریدها", "Train from trades")}
          </button>
        </div>
        <p className="mt-2 text-xs text-slate-400">
          {tx(
            "از تریدهای بستهٔ paper/backtest همین نماد و timeframe استفاده می‌شود؛ حداقل ۱۰ ترید با هر دو نتیجه لازم است.",
            "Uses closed paper/backtest trades for the same symbol and timeframe; at least 10 trades with both outcomes are required.",
          )}
        </p>
      </Card>

      <Card title={tx("اجراهای آموزش", "Training runs")}>
        {runs.length === 0 ? (
          <EmptyState title={tx("اجرا‌ای وجود ندارد", "No runs")} />
        ) : (
          <ul className="divide-y divide-slate-800 text-sm">
            {runs.map((run) => (
              <li key={String(run.id)} className="py-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span>
                    {String(run.symbol)} / {String(run.timeframe)} —{" "}
                    {String(run.model_type)} — {String(run.status)}
                  </span>
                  <button
                    type="button"
                    disabled={registeringId === Number(run.id)}
                    onClick={() => void registerRun(Number(run.id))}
                    className="rounded-md border border-slate-700 px-3 py-1"
                  >
                    {registeringId === Number(run.id)
                      ? tx("در حال ثبت…", "Registering…")
                      : tx("ثبت به عنوان مدل", "Register as model")}
                  </button>
                </div>
                <OosBlock metrics={run.metrics} metadata={run.metadata} tx={tx} />
                <ProvenanceBlock metadata={run.metadata} tx={tx} />
              </li>
            ))}
          </ul>
        )}
      </Card>

      {message ? <p role="status" className="text-sm text-emerald-300">{message}</p> : null}
    </div>
  );
}