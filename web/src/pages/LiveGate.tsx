import { useEffect, useState } from "react";
import { apiFetch } from "../api/client";
import { Card, EmptyState, ErrorState, Loading } from "../components/ui";
import { useI18n } from "../i18n";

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
  const { tx } = useI18n();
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
      setError(err instanceof Error ? err.message : tx("خطای دریافت وضعیت گیت", "Failed to load gate state"));
    } finally {
      setBusy(false);
    }
  };

  useEffect(() => {
    void load();
  }, []);

  async function updateKillSwitch(active: boolean) {
    if (!reason.trim() || !actor.trim()) {
      setError(tx("برای تغییر kill switch دلیل و actor الزامی است", "Kill switch changes require reason and actor"));
      return;
    }
    const confirmMessage = active
      ? tx("kill switch را فعال کن؟", "Enable kill switch?")
      : tx("kill switch را غیرفعال کن؟", "Disable kill switch?");
    if (!window.confirm(confirmMessage)) return;
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      const updated = await apiFetch<KillSwitch>("/api/live/kill-switch", {
        method: "POST",
        body: JSON.stringify({ active, reason, actor }),
      });
      setKillSwitch(updated);
      setMessage(tx("وضعیت kill switch بهروزرسانی شد", "Kill switch updated"));
      setReason("");
      setActor("");
    } catch (err) {
      setError(err instanceof Error ? err.message : tx("تغییر kill switch ناموفق بود", "Update kill switch failed"));
    } finally {
      setBusy(false);
    }
  }

  async function revoke(approval: Approval) {
    if (!window.confirm(tx(`تأیید ${approval.account} باطل شود؟`, `Revoke approval ${approval.account}?`))) return;
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      await apiFetch<Approval>(`/api/live/approvals/${approval.id}/revoke`, {
        method: "POST",
        body: JSON.stringify({ reason: "ui revocation", actor: actor || "ui" }),
      });
      setMessage(tx("تأیید باطل شد", "Approval revoked"));
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : tx("باطل‌کردن تأیید ناموفق بود", "Revoke approval failed"));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold">{tx("گیت زنده", "Live gate")}</h1>

            <Card title={tx("Kill switch", "Kill switch")}>
              {killSwitch ? (
                <div className="space-y-2 text-sm">
                  <p>
                    {tx("وضعیت:", "Status:")}{" "}
                    {killSwitch.active
                      ? tx("فعال (بلوک کامل)", "Active (full block)")
                      : tx("خاموش", "Off")}{" "}
                    — {tx("آخرین به‌روزرسانی:", "Last update:")}{" "}
                    {killSwitch.updated_at.slice(0, 16).replace("T", " ")}
                  </p>
                  <p className="text-slate-400">
                    {tx("دلیل:", "Reason:")} {killSwitch.reason || "—"} —{" "}
                    {tx("actor:", "Actor:")} {killSwitch.actor || "—"}
                  </p>
                  <div className="flex flex-wrap items-end gap-2">
                    <label className="text-sm">
                      {tx("دلیل", "Reason")}
                      <input
                        value={reason}
                        onChange={(event) => setReason(event.target.value)}
                        placeholder={tx("دلیل تغییر", "Change reason")}
                        className="mr-2 w-56 rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
                      />
                    </label>
                    <label className="text-sm">
                      {tx("actor", "Actor")}
                      <input
                        value={actor}
                        onChange={(event) => setActor(event.target.value)}
                        placeholder={tx("actor", "actor")}
                        className="mr-2 rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
                      />
                    </label>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => void updateKillSwitch(!(killSwitch?.active ?? false))}
                      className="rounded-md bg-rose-600 px-3 py-1 disabled:opacity-50"
                    >
                      {busy ? tx("در حال تغییر…", "Changing…") : tx("تنظیم kill switch", "Set kill switch")}
                    </button>
                  </div>
                </div>
              ) : (
                <Loading />
              )}
            </Card>

            {error ? <ErrorState message={error} /> : null}
            {message ? <p role="status" className="text-sm text-emerald-300">{message}</p> : null}

            <Card title={tx("تأییدهای زنده", "Live approvals")}>
              {approvals.length === 0 ? (
                <EmptyState title={tx("تأییدی وجود ندارد", "No approvals")} />
              ) : (
                <table className="w-full text-sm">
                  <thead>
                    <tr className="text-slate-400">
                      <th className="text-start">{tx("حساب", "Account")}</th>
                      <th className="text-start">{tx("سرور", "Server")}</th>
                      <th className="text-start">{tx("اتصال", "Connection")}</th>
                      <th className="text-start">{tx("hash", "hash")}</th>
                      <th className="text-start">{tx("وضعیت", "Status")}</th>
                      <th className="text-start">{tx("اقدام", "Action")}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {approvals.map((approval) => (
                      <tr key={approval.id} className="border-t border-slate-800">
                        <td>{approval.account}</td>
                        <td>{approval.server}</td>
                        <td>{approval.connection_id || "—"}</td>
                        <td className="font-mono text-xs">{approval.policy_hash.slice(0, 12)}…</td>
                        <td>{approval.active ? tx("فعال", "Active") : tx("باطل", "Revoked")}</td>
                        <td>
                          <button
                            type="button"
                            disabled={busy || !approval.active}
                            onClick={() => void revoke(approval)}
                            className="rounded-md border border-rose-700 px-2 py-1 text-rose-300 disabled:opacity-50"
                          >
                            {tx("باطل‌کردن", "Revoke")}
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </Card>

            <Card title={tx("آخرین تلاش‌های سفارش", "Latest order attempts")}>
              {attempts.length === 0 ? (
                <EmptyState title={tx("تلاشی وجود ندارد", "No attempts")} />
              ) : (
                <table className="w-full text-sm">
                  <thead>
                    <tr className="text-slate-400">
                      <th className="text-start">{tx("حساب", "Account")}</th>
                      <th className="text-start">{tx("نماد", "Symbol")}</th>
                      <th className="text-start">{tx("تصمیم", "Decision")}</th>
                      <th className="text-start">{tx("کد", "Code")}</th>
                      <th className="text-end">{tx("حجم", "Volume")}</th>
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