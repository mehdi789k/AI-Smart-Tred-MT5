import { useEffect, useState } from "react";
import { apiFetch } from "../api/client";
import { Card, EmptyState, ErrorState, Loading } from "../components/ui";

type Model = Record<string, unknown>;

export default function Models() {
  const [models, setModels] = useState<Model[]>([]);
  const [runs, setRuns] = useState<Model[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<number | null>(null);

  useEffect(() => {
    let alive = true;
    apiFetch<Model[]>("/api/ml/models")
      .then((rows) => {
        if (alive) setModels(rows);
      })
      .catch(() => {
        if (alive) setError("خطای دریافت مدل‌ها");
      });
    apiFetch<Model[]>("/api/ml/training/runs")
      .then((rows) => {
        if (alive) setRuns(rows);
      })
      .catch(() => {
        if (alive) setError((current) => current ?? "خطای اجرای آموزش");
      });
    return () => {
      alive = false;
    };
  }, []);

  async function promote(modelId: number) {
    setBusyId(modelId);
    setError(null);
    setMessage(null);
    try {
      await apiFetch<Model>(`/api/ml/models/${modelId}/promote`, { method: "POST" });
      setMessage("مدل به فعال/تأییدشده ارتقا یافت");
      const rows = await apiFetch<Model[]>("/api/ml/models");
      setModels(rows);
    } catch (err) {
      setError(err instanceof Error ? err.message : "promote ناموفق بود");
    } finally {
      setBusyId(null);
    }
  }

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold">مدل‌ها و آموزش</h1>

      <Card title="مدل‌های ثبت‌شده">
        {error ? <ErrorState message={error} /> : models.length === 0 ? (
          <EmptyState title="مدلی ثبت نشده" />
        ) : (
          <ul className="divide-y divide-slate-800 text-sm">
            {models.map((model) => (
              <li key={String(model.id)} className="flex flex-wrap items-center justify-between gap-2 py-2">
                <span>
                  {String(model.name ?? model.id)} — {String(model.status ?? "unknown")}
                  {model.metrics ? (
                    <code className="ms-2 text-slate-400">{JSON.stringify(model.metrics)}</code>
                  ) : null}
                </span>
                <button
                  type="button"
                  disabled={busyId === Number(model.id)}
                  onClick={() => void promote(Number(model.id))}
                  className="rounded-md border border-slate-700 px-3 py-1"
                >
                  {busyId === Number(model.id) ? "در حال ارتقا…" : "promote"}
                </button>
              </li>
            ))}
          </ul>
        )}
      </Card>

      <Card title="اجراهای آموزش">
        {runs.length === 0 ? (
          <EmptyState title="اجرا‌ای وجود ندارد" />
        ) : (
          <ul className="divide-y divide-slate-800 text-sm">
            {runs.map((run) => (
              <li key={String(run.id)} className="py-2">
                {String(run.symbol ?? "—")} / {String(run.model_type ?? "—")} —{" "}
                {String(run.status ?? "unknown")}
                {run.metrics ? (
                  <code className="ms-2 text-slate-400">{JSON.stringify(run.metrics)}</code>
                ) : null}
              </li>
            ))}
          </ul>
        )}
      </Card>

      {message ? <p role="status" className="text-sm text-emerald-300">{message}</p> : null}
    </div>
  );
}