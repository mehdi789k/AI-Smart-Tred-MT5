import { useEffect, useState } from "react";
import { apiFetch } from "../api/client";
import { Card, EmptyState, ErrorState, Loading } from "../components/ui";
import { useI18n } from "../i18n";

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
  const { tx } = useI18n();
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
      setError(err instanceof Error ? err.message : tx("خطای دریافت بکاپ‌ها", "Failed to load backups"));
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
      setOffsiteError(err instanceof Error ? err.message : tx("خطای دریافت بکاپ آفلاین", "Failed to load offsite backups"));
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
      setOffsiteMessage(tx("بکاپ آفلاین رمزگذاری‌شده ساخته شد", "Encrypted offsite backup created"));
      await loadOffsite();
    } catch (err) {
      setOffsiteError(err instanceof Error ? err.message : tx("ساخت بکاپ آفلاین ناموفق بود", "Create offsite backup failed"));
    } finally {
      setOffsiteBusy(false);
    }
  }

  async function restoreOffsite(backup: OffsiteManifest) {
    if (!window.confirm(tx("بازیابی آفلاین به staging انجام میشود. ادامه؟", "Restore offsite backup to staging. Continue?"))) return;
    setOffsiteBusy(true);
    setOffsiteError(null);
    setOffsiteMessage(null);
    try {
      await apiFetch<RestoreResponse>("/api/restore/offsite", {
        method: "POST",
        body: JSON.stringify({ backup_id: backup.id }),
      });
      setOffsiteMessage(tx("بازیابی آفلاین در staging انجام شد", "Offsite restore completed in staging"));
      await load();
    } catch (err) {
      setOffsiteError(err instanceof Error ? err.message : tx("بازیابی آفلاین ناموفق بود", "Offsite restore failed"));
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
      setMessage(tx("بکاپ جدید ساخته شد (staging/دیتابیس محلی)", "New backup created (staging/local database)"));
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : tx("ساخت بکاپ ناموفق بود", "Create backup failed"));
    } finally {
      setBusy(false);
    }
  }

  async function restore() {
    if (!selected) return;
    if (!window.confirm(tx("بازیابی به مسیر staging انجام میشود. ادامه؟", "Restore to staging path. Continue?"))) return;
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
      setMessage(tx("بازیابی در staging انجام شد", "Restore completed in staging"));
    } catch (err) {
      setError(err instanceof Error ? err.message : tx("بازیابی ناموفق بود", "Restore failed"));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold">{tx("بکاپ و بازیابی", "Backups and restore")}</h1>

      <Card title={tx("اکشن", "Actions")}>
        <div className="flex flex-wrap gap-2 text-sm">
          <button
            type="button"
            disabled={busy}
            onClick={() => void create()}
            className="rounded-md bg-sky-600 px-3 py-1 disabled:opacity-50"
          >
            {busy ? tx("در حال اجرا…", "Running…") : tx("بکاپ جدید", "New backup")}
          </button>
          <button
            type="button"
            disabled={busy || !selected}
            onClick={() => void restore()}
            className="rounded-md border border-rose-700 px-3 py-1 text-rose-300 disabled:opacity-50"
          >
            {tx("بازیابی در staging", "Restore to staging")}
          </button>
        </div>
        <p className="mt-2 text-xs text-slate-400">
          {tx(
            "فقط SQLite و محیط staging؛ بازیابی به production ممنوع است.",
            "SQLite and staging only; restore to production is forbidden.",
          )}
        </p>
      </Card>

      <Card title={tx("بکاپ آفلاین/رمزگذاری", "Offsite / encryption")}>
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            disabled={offsiteBusy}
            onClick={() => void createOffsite()}
            className="rounded-md bg-sky-600 px-3 py-1 disabled:opacity-50"
          >
            {offsiteBusy ? tx("در حال اجرا…", "Running…") : tx("بکاپ آفلاین رمزگذاری‌شده", "Encrypted offsite backup")}
          </button>
          <button
            type="button"
            disabled={offsiteBusy}
            onClick={() => void loadOffsite()}
            className="rounded-md border border-slate-700 px-3 py-1 disabled:opacity-50"
          >
            {tx("به‌روزرسانی فهرست", "Refresh list")}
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
          <EmptyState title={tx("بکاپ آفلاین‌ای وجود ندارد", "No offsite backups")} />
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
                    {backup.encrypted ? tx("رمز‌گذاری‌شده", "Encrypted") : "plaintext"} ·{" "}
                    {backup.size_bytes} bytes
                  </code>
                </span>
                <button
                  type="button"
                  disabled={offsiteBusy}
                  onClick={() => void restoreOffsite(backup)}
                  className="rounded-md border border-rose-700 px-2 py-1 text-rose-300 disabled:opacity-50"
                >
                  {tx("بازیابی در staging", "Restore to staging")}
                </button>
              </li>
            ))}
          </ul>
        )}
      </Card>

      {error ? <ErrorState message={error} /> : null}
      {message ? <p role="status" className="text-sm text-emerald-300">{message}</p> : null}

      <Card title={tx("لیست بکاپ‌ها", "Backups list")}>
        {busy && backups.length === 0 ? <Loading /> : backups.length === 0 ? (
          <EmptyState title={tx("بکاپ‌ای وجود ندارد", "No backups")} />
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
                  {tx("انتخاب", "Select")}
                </label>
              </li>
            ))}
          </ul>
        )}
      </Card>

      {restoreResult ? (
        <Card title={tx("نتیجهٔ بازیابی", "Restore result")}>
          <p className="text-sm">
            {tx("مسیر staging:", "Staging path:")} <code>{restoreResult.staging_path}</code>
          </p>
          <p className="text-sm">
            {tx("هشدار:", "Warning:")} {restoreResult.warning}
          </p>
          <p className="text-xs text-slate-400">
            sha256: {restoreResult.backup.sha256}
          </p>
        </Card>
      ) : null}
    </div>
  );
}