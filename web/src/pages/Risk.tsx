import { useEffect, useState } from "react";
import { apiFetch } from "../api/client";
import { Card, EmptyState, ErrorState, Loading } from "../components/ui";
import { useI18n } from "../i18n";

type Strategy = { id: number; name: string };

type RiskState = {
  id: number;
  strategy_id: number;
  day_key: string;
  day_start_equity: number;
  daily_peak_equity: number;
  total_peak_equity: number;
  reset_count: number;
};

type ResetResult = {
  accepted: boolean;
  warning: boolean;
  locked: boolean;
  state: RiskState;
  event: { reason: string; actor: string } | null;
};

export default function Risk() {
  const { tx } = useI18n();
  const [strategies, setStrategies] = useState<Strategy[]>([]);
  const [strategyId, setStrategyId] = useState("");
  const [state, setState] = useState<RiskState | null>(null);
  const [mode, setMode] = useState("daily");
  const [dayKey, setDayKey] = useState(() => new Date().toISOString().slice(0, 10));
  const [equity, setEquity] = useState("10000");
  const [reason, setReason] = useState("");
  const [actor, setActor] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const canSubmit = reason.trim().length > 0 && actor.trim().length > 0 && Number(equity) > 0;

  useEffect(() => {
    let alive = true;
    apiFetch<Strategy[]>("/api/strategies")
      .then((rows) => {
        if (!alive) return;
        setStrategies(rows);
        if (rows.length > 0) setStrategyId(String(rows[0].id));
      })
      .catch(() => {
        if (alive) setStrategies([]);
      });
    return () => {
      alive = false;
    };
  }, []);

  useEffect(() => {
    if (strategyId === "") {
      setState(null);
      return;
    }
    let alive = true;
    apiFetch<RiskState>(`/api/risk/state?strategy_id=${strategyId}`)
      .then((payload) => {
        if (alive) setState(payload);
      })
      .catch(() => {
        if (alive) setState(null);
      });
    return () => {
      alive = false;
    };
  }, [strategyId]);

  async function reset() {
    if (!canSubmit || strategyId === "") return;
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      const result = await apiFetch<ResetResult>("/api/risk/reset", {
        method: "POST",
        body: JSON.stringify({
          strategy_id: Number(strategyId),
          mode,
          day_key: dayKey,
          equity: Number(equity),
          reason,
          actor,
        }),
      });
      setState(result.state);
      setMessage(
        result.warning
          ? tx("ریزش انجام شد (هشدار)", "Reset applied (warning)")
          : tx("ریزش انجام شد", "Reset applied"),
      );
      setReason("");
      setActor("");
    } catch (err) {
      setError(err instanceof Error ? err.message : tx("ریزش ناموفق بود", "Reset failed"));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold">{tx("ریسک و سرمایه", "Risk and capital")}</h1>

      <Card title={tx("وضعیت ریسک", "Risk status")}>
        {strategyId === "" ? (
          <EmptyState
            title={tx("استراتژی‌ای برای نمایش وجود ندارد", "No strategy to display")}
          />
        ) : state ? (
          <dl className="grid grid-cols-2 gap-2 text-sm">
            <div>
              <dt>{tx("ارزش پایه روز", "Daily starting equity")}</dt>
              <dd>{state.day_start_equity}</dd>
            </div>
            <div>
              <dt>{tx("سقف روز", "Daily cap")}</dt>
              <dd>{state.daily_peak_equity}</dd>
            </div>
            <div>
              <dt>{tx("سقف کل", "Total cap")}</dt>
              <dd>{state.total_peak_equity}</dd>
            </div>
            <div>
              <dt>{tx("تعداد ریزش", "Reset count")}</dt>
              <dd>{state.reset_count}</dd>
            </div>
          </dl>
        ) : (
          <Loading />
        )}
      </Card>

      <Card title={tx("ریزش دستی", "Manual reset")}>
        <form
          onSubmit={(event) => {
            event.preventDefault();
            void reset();
          }}
          className="grid grid-cols-2 gap-2 text-sm"
        >
          <select
            value={strategyId}
            onChange={(event) => setStrategyId(event.target.value)}
            className="rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
          >
            <option value="">
              {tx("انتخاب استراتژی", "Select strategy")}
            </option>
            {strategies.map((strategy) => (
              <option key={strategy.id} value={strategy.id}>
                {strategy.name}
              </option>
            ))}
          </select>
          <select
            value={mode}
            onChange={(event) => setMode(event.target.value)}
            className="rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
          >
            <option value="daily">{tx("روزانه", "Daily")}</option>
            <option value="total">{tx("کل", "Total")}</option>
          </select>
          <input
            value={dayKey}
            onChange={(event) => setDayKey(event.target.value)}
            placeholder={tx("day_key", "day_key")}
            className="rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
          />
          <input
            value={equity}
            onChange={(event) => setEquity(event.target.value)}
            placeholder={tx("equity", "equity")}
            className="rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
          />
          <input
            value={reason}
            onChange={(event) => setReason(event.target.value)}
            placeholder={tx("دلیل (اجباری)", "Reason (required)")}
            className="col-span-2 rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
          />
          <input
            value={actor}
            onChange={(event) => setActor(event.target.value)}
            placeholder={tx("actor (اجباری)", "Actor (required)")}
            className="col-span-2 rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
          />
          <button
            type="submit"
            disabled={busy || !canSubmit}
            className="col-span-2 rounded-md bg-rose-600 px-3 py-1 disabled:opacity-50"
          >
            {busy ? tx("در حال ریزش…", "Resetting…") : tx("ریزش", "Reset")}
          </button>
        </form>
        <p className="mt-2 text-xs text-slate-400">
          {tx(
            "بدون دلیل/actor دکمه غیرفعال است؛ سقفهای ۶۰ ثانیهای سمت پشتیبان اعمال میشود.",
            "The button is disabled without reason/actor; 60-second caps are enforced server-side.",
          )}
        </p>
      </Card>

      {error ? <ErrorState message={error} /> : null}
      {message ? <p role="status" className="text-sm text-emerald-300">{message}</p> : null}
    </div>
  );
}