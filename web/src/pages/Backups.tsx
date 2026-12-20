import { useEffect, useState } from "react";
import { apiFetch } from "../api/client";
import { Card, EmptyState, ErrorState, Loading } from "../components/ui";

type BackupManifest = {
  id: string;
  created_at: string;
  source: string;
  file: string;
  sha256: string;
  size_bytes: number;
};

type RestoreResponse = {
  backup: BackupManifest;
  staging_path: string;
  warning: string;
};

type OffsiteManifest = BackupManifest & {
  encrypted: boolean;
  offsite: boolean;
  plaintext_sha256?: string | null;
};

export default function Backups() {
  const [backups, setBackups] = useState<BackupManifest[]>([]);
  const [selected, setSelected] = useState("");
  const [restoreResult, setRestoreResult] = useState<RestoreResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [offsiteBackups, setOffsiteBackups] = useState<OffsiteManifest[]>([]);
  const [offsiteError, setOffsiteError] = useState<string | null>(null);
  const [offsiteMessage, setOffsiteMessage] = useState<string | null>(null);
  const [offsiteBusy, setOffsiteBusy] = useState(false);

  const load = async () => {
    setBusy(true);
    setError(null);
    try {
      setBackups(await apiFetch<BackupManifest[]>("/api/backups"));
    } catch (err) {
      setError(err instanceof Error ? err.message : "خطای دریافت بکاپ‌ها");
    } finally {
      setBusy(false);
    }
  };

  const loadOffsite = async () => {
    setOffsiteBusy(true);
    setOffsiteError(null);
    try {
      setOffsiteBackups(await apiFetch<OffsiteManifest[]>("/api/backups/offsite"));
    } catch (err) {
      setOffsiteError(err instanceof Error ? err.message : "خطای دریافت بکاپ آفلاین");
    } finally {
      setOffsiteBusy(false);
    }
  };

  useEffect(() => {
    void load();
    void loadOffsite();
  }, []);

  async function createOffsite() {
    setOffsiteBusy(true);
    setOffsiteError(null);
    setOffsiteMessage(null);
    try {
      await apiFetch<OffsiteManifest>("/api/backup/offsite", {
        method: "POST",
        body: JSON.stringify({}),
      });
      setOffsiteMessage("بکاپ آفلاین رمزگذاری‌شده ساخته شد");
      await loadOffsite();
    } catch (err) {
      setOffsiteError(err instanceof Error ? err.message : "ساخت بکاپ آفلاین ناموفق بود");
    } finally {
      setOffsiteBusy(false);
    }
  }

  async function restoreOffsite(backup: OffsiteManifest) {
    if (!window.confirm("بازیابی آفلاین به staging انجام میشود. ادامه؟")) return;
    setOffsiteBusy(true);
    setOffsiteError(null);
    setOffsiteMessage(null);
    try {
      await apiFetch<RestoreResponse>("/api/restore/offsite", {
        method: "POST",
        body: JSON.stringify({ backup_id: backup.id }),
      });
      setOffsiteMessage("بازیابی آفلاین در staging انجام شد");
      await load();
    } catch (err) {
      setOffsiteError(err instanceof Error ? err.message : "بازیابی آفلاین ناموفق بود");
    } finally {
      setOffsiteBusy(false);
    }
  }

  async function create() {
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      await apiFetch<BackupManifest>("/api/backup", { method: "POST" });
      setMessage("بکاپ جدید ساخته شد (staging/دیتابیس محلی)");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "ساخت بکاپ ناموفق بود");
    } finally {
      setBusy(false);
    }
  }

  async function restore() {
    if (!selected) return;
    if (!window.confirm("بازیابی به مسیر staging انجام میشود. ادامه؟")) return;
    setBusy(true);
    setError(null);
    setMessage(null);
    setRestoreResult(null);
    try {
      const result = await apiFetch<RestoreResponse>("/api/restore", {
        method: "POST",
        body: JSON.stringify({ backup_id: selected }),
      });
      setRestoreResult(result);
      setMessage("بازیابی در staging انجام شد");
    } catch (err) {
      setError(err instanceof Error ? err.message : "بازیابی ناموفق بود");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold">بکاپ و بازیابی</h1>

      <Card title="اکشن">
        <div className="flex flex-wrap gap-2 text-sm">
          <button
            type="button"
            disabled={busy}
            onClick={() => void create()}
            className="rounded-md bg-sky-600 px-3 py-1 disabled:opacity-50"
          >
            {busy ? "در حال اجرا…" : "بکاپ جدید"}
          </button>
          <button
            type="button"
            disabled={busy || !selected}
            onClick={() => void restore()}
            className="rounded-md border border-rose-700 px-3 py-1 text-rose-300 disabled:opacity-50"
          >
            بازیابی در staging
          </button>
        </div>
        <p className="mt-2 text-xs text-slate-400">
          فقط SQLite و محیط staging؛ بازیابی به production ممنوع است.
        </p>
      </Card>

      <Card title="بکاپ آفلاین/رمزگذاری">
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            disabled={offsiteBusy}
            onClick={() => void createOffsite()}
            className="rounded-md bg-sky-600 px-3 py-1 disabled:opacity-50"
          >
            {offsiteBusy ? "در حال اجرا…" : "بکاپ آفلاین رمزگذاری‌شده"}
          </button>
          <button
            type="button"
            disabled={offsiteBusy}
            onClick={() => void loadOffsite()}
            className="rounded-md border border-slate-700 px-3 py-1 disabled:opacity-50"
          >
            به‌روزرسانی فهرست
          </button>
        </div>
        {offsiteError ? <ErrorState message={offsiteError} /> : null}
        {offsiteMessage ? (
          <p role="status" className="mt-2 text-sm text-emerald-300">
            {offsiteMessage}
          </p>
        ) : null}
        {offsiteBusy && offsiteBackups.length === 0 ? (
          <Loading />
        ) : offsiteBackups.length === 0 ? (
          <EmptyState title="بکاپ آفلاین‌ای وجود ندارد" />
        ) : (
          <ul className="mt-3 divide-y divide-slate-800 text-sm">
            {offsiteBackups.map((backup) => (
              <li
                key={backup.id}
                className="flex flex-wrap items-center justify-between gap-2 py-2"
              >
                <span>
                  {backup.file}
                  <code className="ms-2 text-xs text-slate-400">
                    {backup.encrypted ? "رمز‌گذاری‌شده" : "plaintext"} ·{" "}
                    {backup.size_bytes} bytes
                  </code>
                </span>
                <button
                  type="button"
                  disabled={offsiteBusy}
                  onClick={() => void restoreOffsite(backup)}
                  className="rounded-md border border-rose-700 px-2 py-1 text-rose-300 disabled:opacity-50"
                >
                  بازیابی در staging
                </button>
              </li>
            ))}
          </ul>
        )}
      </Card>

      {error ? <ErrorState message={error} /> : null}
      {message ? <p role="status" className="text-sm text-emerald-300">{message}</p> : null}

      <Card title="لیست بکاپ‌ها">
        {busy && backups.length === 0 ? <Loading /> : backups.length === 0 ? (
          <EmptyState title="بکاپ‌ای وجود ندارد" />
        ) : (
          <ul className="divide-y divide-slate-800 text-sm">
            {backups.map((backup) => (
              <li key={backup.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
                <span>
                  {backup.file}
                  <code className="ms-2 text-xs text-slate-400">
                    {backup.sha256.slice(0, 12)}… · {backup.size_bytes} bytes
                  </code>
                </span>
                <label className="flex items-center gap-2">
                  <input
                    type="radio"
                    name="backup"
                    checked={selected === backup.id}
                    onChange={() => setSelected(backup.id)}
                  />
                  انتخاب
                </label>
              </li>
            ))}
          </ul>
        )}
      </Card>

      {restoreResult ? (
        <Card title="نتیجهٔ بازیابی">
          <p className="text-sm">مسیر staging: <code>{restoreResult.staging_path}</code></p>
          <p className="text-sm">هشدار: {restoreResult.warning}</p>
          <p className="text-xs text-slate-400">
            sha256: {restoreResult.backup.sha256}
          </p>
        </Card>
      ) : null}
    </div>
  );
}