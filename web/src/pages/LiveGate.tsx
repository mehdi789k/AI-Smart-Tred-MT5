import { useEffect, useState } from "react";
import { apiFetch } from "../api/client";
import { Card, EmptyState, ErrorState, Loading } from "../components/ui";

type Approval = {
  id: number;
  account: string;
  server: string;
  connection_id: string;
  policy_hash: string;
  active: boolean;
  revoked_at: string | null;
};

type KillSwitch = {
  active: boolean;
  reason: string;
  actor: string;
  updated_at: string;
};

type Attempt = {
  id: number;
  account: string;
  symbol: string;
  strategy_id: number;
  volume: number;
  decision: string;
  code: string;
  created_at: string;
};

export default function LiveGate() {
  const [approvals, setApprovals] = useState<Approval[]>([]);
  const [killSwitch, setKillSwitch] = useState<KillSwitch | null>(null);
  const [attempts, setAttempts] = useState<Attempt[]>([]);
  const [reason, setReason] = useState("");
  const [actor, setActor] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = async () => {
    setBusy(true);
    setError(null);
    try {
      const [approvalRows, killState, attemptRows] = await Promise.all([
        apiFetch<Approval[]>("/api/live/approvals"),
        apiFetch<KillSwitch>("/api/live/kill-switch"),
        apiFetch<Attempt[]>("/api/live/attempts"),
      ]);
      setApprovals(approvalRows);
      setKillSwitch(killState);
      setAttempts(attemptRows);
    } catch (err) {
      setError(err instanceof Error ? err.message : "خطای دریافت وضعیت گیت");
    } finally {
      setBusy(false);
    }
  };

  useEffect(() => {
    void load();
  }, []);

  async function updateKillSwitch(active: boolean) {
    if (!reason.trim() || !actor.trim()) {
      setError("برای تغییر kill switch دلیل و actor الزامی است");
      return;
    }
    if (!window.confirm(`kill switch ${active ? "را فعال" : "را غیرفعال"} کن؟`)) return;
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      const updated = await apiFetch<KillSwitch>("/api/live/kill-switch", {
        method: "POST",
        body: JSON.stringify({ active, reason, actor }),
      });
      setKillSwitch(updated);
      setMessage("وضعیت kill switch بهروزرسانی شد");
      setReason("");
      setActor("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "تغییر kill switch ناموفق بود");
    } finally {
      setBusy(false);
    }
  }

  async function revoke(approval: Approval) {
    if (!window.confirm(`تأیید ${approval.account} باطل شود؟`)) return;
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      await apiFetch<Approval>(`/api/live/approvals/${approval.id}/revoke`, {
        method: "POST",
        body: JSON.stringify({ reason: "ui revocation", actor: actor || "ui" }),
      });
      setMessage("تأیید باطل شد");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "باطل‌کردن تأیید ناموفق بود");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold">گیت زنده</h1>

      <Card title="Kill switch">
        {killSwitch ? (
          <div className="space-y-2 text-sm">
            <p>
              وضعیت: {killSwitch.active ? "فعال (بلوک کامل)" : "خاموش"} — آخرین بهروزرسانی:{" "}
              {killSwitch.updated_at.slice(0, 16).replace("T", " ")}
            </p>
            <p className="text-slate-400">
              دلیل: {killSwitch.reason || "—"} — actor: {killSwitch.actor || "—"}
            </p>
            <div className="flex flex-wrap items-end gap-2">
              <label className="text-sm">
                دلیل
                <input
                  value={reason}
                  onChange={(event) => setReason(event.target.value)}
                  placeholder="دلیل تغییر"
                  className="mr-2 w-56 rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
                />
              </label>
              <label className="text-sm">
                actor
                <input
                  value={actor}
                  onChange={(event) => setActor(event.target.value)}
                  placeholder="actor"
                  className="mr-2 rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
                />
              </label>
              <button
                type="button"
                disabled={busy}
                onClick={() => void updateKillSwitch(!(killSwitch?.active ?? false))}
                className="rounded-md bg-rose-600 px-3 py-1 disabled:opacity-50"
              >
                {busy ? "در حال تغییر…" : "تنظیم kill switch"}
              </button>
            </div>
          </div>
        ) : (
          <Loading />
        )}
      </Card>

      {error ? <ErrorState message={error} /> : null}
      {message ? <p role="status" className="text-sm text-emerald-300">{message}</p> : null}

      <Card title="تأییدهای زنده">
        {approvals.length === 0 ? (
          <EmptyState title="تأییدی وجود ندارد" />
        ) : (
          <table className="w-full text-sm">
            <thead>
              <tr className="text-slate-400">
                <th className="text-start">حساب</th>
                <th className="text-start">سرور</th>
                <th className="text-start">اتصال</th>
                <th className="text-start">hash</th>
                <th className="text-start">وضعیت</th>
                <th className="text-start">اقدام</th>
              </tr>
            </thead>
            <tbody>
              {approvals.map((approval) => (
                <tr key={approval.id} className="border-t border-slate-800">
                  <td>{approval.account}</td>
                  <td>{approval.server}</td>
                  <td>{approval.connection_id || "—"}</td>
                  <td className="font-mono text-xs">{approval.policy_hash.slice(0, 12)}…</td>
                  <td>{approval.active ? "فعال" : "باطل"}</td>
                  <td>
                    <button
                      type="button"
                      disabled={busy || !approval.active}
                      onClick={() => void revoke(approval)}
                      className="rounded-md border border-rose-700 px-2 py-1 text-rose-300 disabled:opacity-50"
                    >
                      باطل‌کردن
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>

      <Card title="آخرین تلاش‌های سفارش">
        {attempts.length === 0 ? (
          <EmptyState title="تلاشی وجود ندارد" />
        ) : (
          <table className="w-full text-sm">
            <thead>
              <tr className="text-slate-400">
                <th className="text-start">حساب</th>
                <th className="text-start">نماد</th>
                <th className="text-start">تصمیم</th>
                <th className="text-start">کد</th>
                <th className="text-end">حجم</th>
              </tr>
            </thead>
            <tbody>
              {attempts.map((attempt) => (
                <tr key={attempt.id} className="border-t border-slate-800">
                  <td>{attempt.account}</td>
                  <td>{attempt.symbol}</td>
                  <td>{attempt.decision}</td>
                  <td>{attempt.code || "—"}</td>
                  <td className="text-end">{attempt.volume}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>
    </div>
  );
}