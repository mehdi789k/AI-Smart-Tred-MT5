import { useEffect, useState } from "react";
import { apiFetch, apiFetchPage } from "../api/client";
import { Card, EmptyState, ErrorState, Loading } from "../components/ui";
import { useI18n } from "../i18n";

type SymbolRow = {
  id: number;
  symbol: string;
  display_name?: string;
  is_whitelist?: boolean;
};

type OrderType = "market" | "limit" | "both";

type SymbolSettings = {
  symbol: string;
  is_enabled: boolean;
  fixed_volume: number | null;
  risk_percent: number | null;
  order_type: OrderType;
  timeout_seconds: number | null;
  break_even_trigger: number | null;
  break_even_amount: number | null;
  session_start: string;
  session_end: string;
  session_overnight: boolean;
  weekdays: number[];
  max_hold_seconds: number | null;
  allow_short: boolean;
  contract_size: number;
  volume_min: number;
  volume_max: number;
  volume_step: number;
};

type SettingsInventoryGroup = {
  id: string;
  title_key: string;
  path: string;
  editable: boolean;
  audit: boolean;
};

type SettingsAuditRow = {
  id: number;
  created_at: string;
  action: string;
  symbol: string;
  actor_id: number | null;
  actor_username: string | null;
  changes: Record<string, unknown> | unknown[] | null;
  detail: string | null;
};

const WEEKDAYS = [0, 1, 2, 3, 4, 5, 6];

function changesSummary(changes: SettingsAuditRow["changes"]): string {
  if (!changes) return "—";
  if (Array.isArray(changes)) return JSON.stringify(changes);
  if ("values" in changes) return JSON.stringify(changes.values);
  return JSON.stringify(changes);
}

function nullableNumber(value: string): number | null {
  return value.trim() === "" ? null : Number(value);
}

function requiredNumber(value: string): number {
  return value.trim() === "" ? 0 : Number(value);
}

export default function Settings() {
  const { t } = useI18n();
  const [symbols, setSymbols] = useState<SymbolRow[]>([]);
  const [symbol, setSymbol] = useState("");
  const [form, setForm] = useState<SymbolSettings | null>(null);
  const [newSymbol, setNewSymbol] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [inventory, setInventory] = useState<SettingsInventoryGroup[]>([]);
  const [audit, setAudit] = useState<SettingsAuditRow[]>([]);
  const [auditTotal, setAuditTotal] = useState(0);
  const [auditLoading, setAuditLoading] = useState(false);
  const [auditError, setAuditError] = useState<string | null>(null);

  const patch = (changes: Partial<SymbolSettings>) =>
    setForm((current) => (current ? { ...current, ...changes } : current));

  useEffect(() => {
    let alive = true;
    apiFetch<SymbolRow[]>("/api/symbols")
      .then((rows) => {
        if (!alive) return;
        setSymbols(rows);
        if (rows.length > 0) setSymbol(rows[0].symbol);
      })
      .catch(() => {
        if (alive) setError(t("settings.symbols_error"));
      });
    return () => {
      alive = false;
    };
  }, [t]);

  useEffect(() => {
    if (symbol === "") {
      setForm(null);
      return;
    }
    let alive = true;
    apiFetch<SymbolSettings>(`/api/symbols/${encodeURIComponent(symbol)}/settings`)
      .then((payload) => {
        if (alive) {
          setForm(payload);
          setError(null);
          setMessage(null);
        }
      })
      .catch(() => {
        if (alive) setError(t("settings.load_error"));
      });
    return () => {
      alive = false;
    };
  }, [symbol, t]);

  async function refreshSymbols() {
    const rows = await apiFetch<SymbolRow[]>("/api/symbols");
    setSymbols(rows);
    setSymbol((current) => {
      if (rows.length === 0) return "";
      if (current && rows.some((row) => row.symbol === current)) return current;
      return rows[0].symbol;
    });
  }

  async function refreshAudit() {
    setAuditLoading(true);
    setAuditError(null);
    try {
      const page = await apiFetchPage<SettingsAuditRow[]>("/api/settings/audit?limit=50");
      setAudit(page.items);
      setAuditTotal(page.total);
    } catch {
      setAuditError(t("settings.audit_error"));
    } finally {
      setAuditLoading(false);
    }
  }

  useEffect(() => {
    let alive = true;
    apiFetch<SettingsInventoryGroup[]>("/api/settings/inventory")
      .then((rows) => {
        if (alive) setInventory(rows);
      })
      .catch(() => {
        if (alive) setAuditError(t("settings.audit_error"));
      });
    void refreshAudit();
    return () => {
      alive = false;
    };
  }, [t]);

  async function addSymbol() {
    if (!newSymbol.trim() || busy) return;
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      await apiFetch<SymbolRow>("/api/symbols", {
        method: "POST",
        body: JSON.stringify({ symbol: newSymbol.trim() }),
      });
      setNewSymbol("");
      setMessage(t("settings.symbol_added"));
      await refreshSymbols();
      await refreshAudit();
    } catch {
      setError(t("settings.add_error"));
    } finally {
      setBusy(false);
    }
  }

  async function removeSymbol(target: string) {
    if (!target || busy) return;
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      await apiFetch<void>(`/api/symbols/${encodeURIComponent(target)}`, {
        method: "DELETE",
      });
      if (target === symbol) setForm(null);
      setMessage(t("settings.symbol_deleted"));
      await refreshSymbols();
      await refreshAudit();
    } catch {
      setError(t("settings.delete_error"));
    } finally {
      setBusy(false);
    }
  }

  async function save() {
    if (!form || !symbol || busy) return;
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      const updated = await apiFetch<SymbolSettings>(
        `/api/symbols/${encodeURIComponent(symbol)}/settings`,
        { method: "PATCH", body: JSON.stringify(form) },
      );
      setForm(updated);
      setMessage(t("settings.saved"));
      await refreshAudit();
    } catch {
      setError(t("settings.update_error"));
    } finally {
      setBusy(false);
    }
  }

  function toggleDay(day: number) {
    if (!form) return;
    const next = form.weekdays.includes(day)
      ? form.weekdays.filter((item) => item !== day)
      : [...form.weekdays, day].sort((a, b) => a - b);
    patch({ weekdays: next });
  }

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold">{t("settings.title")}</h1>
      <p className="text-sm text-slate-400">{t("settings.language_hint")}</p>

      <Card title={t("settings.whitelist")}>
        <div className="flex flex-wrap gap-2">
          <input
            value={newSymbol}
            onChange={(event) => setNewSymbol(event.target.value)}
            placeholder={t("settings.new_symbol")}
            className="min-w-52 flex-1 rounded-md border border-slate-700 bg-slate-950 px-3 py-1"
          />
          <button
            type="button"
            disabled={busy || newSymbol.trim() === ""}
            onClick={() => void addSymbol()}
            className="rounded-md bg-sky-600 px-3 py-1 disabled:opacity-50"
          >
            {t("settings.add_symbol")}
          </button>
        </div>
        <div className="mt-3 flex flex-wrap gap-2">
          {symbols.length === 0 ? (
            <EmptyState title={t("settings.no_symbols")} />
          ) : (
            symbols.map((row) => (
              <span
                key={row.id}
                className="flex items-center gap-2 rounded-md border border-slate-700 px-2 py-1 text-sm"
              >
                <span>{row.symbol}</span>
                {row.is_whitelist ? <span className="text-emerald-300">✓</span> : null}
                <button
                  type="button"
                  aria-label={`${t("common.edit")} ${row.symbol}`}
                  onClick={() => setSymbol(row.symbol)}
                  className="text-slate-300 underline"
                >
                  {t("common.edit")}
                </button>
                <button
                  type="button"
                  disabled={busy}
                  aria-label={`${t("common.delete")} ${row.symbol}`}
                  onClick={() => void removeSymbol(row.symbol)}
                  className="text-rose-300 disabled:opacity-50"
                >
                  {t("common.delete")}
                </button>
              </span>
            ))
          )}
        </div>
      </Card>

      <Card title={t("settings.symbol")}>
        {form ? (
          <div className="grid grid-cols-1 gap-3 text-sm md:grid-cols-2">
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={form.is_enabled}
                onChange={(event) => patch({ is_enabled: event.target.checked })}
              />
              {t("settings.enabled")}
            </label>

            <label className="block">
              {t("settings.fixed_volume")}
              <input
                type="number"
                step="any"
                value={form.fixed_volume ?? ""}
                onChange={(event) =>
                  patch({ fixed_volume: nullableNumber(event.target.value) })
                }
                className="mt-1 w-full rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
              />
            </label>

            <label className="block">
              {t("settings.risk_percent")}
              <input
                type="number"
                step="any"
                value={form.risk_percent ?? ""}
                onChange={(event) =>
                  patch({ risk_percent: nullableNumber(event.target.value) })
                }
                className="mt-1 w-full rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
              />
            </label>

            <label className="block">
              {t("settings.order_type")}
              <select
                value={form.order_type}
                onChange={(event) => patch({ order_type: event.target.value as OrderType })}
                className="mt-1 w-full rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
              >
                <option value="market">{t("settings.market")}</option>
                <option value="limit">{t("settings.limit")}</option>
                <option value="both">{t("settings.both")}</option>
              </select>
            </label>

            <label className="block">
              {t("settings.timeout_seconds")}
              <input
                type="number"
                min="1"
                value={form.timeout_seconds ?? ""}
                onChange={(event) =>
                  patch({ timeout_seconds: nullableNumber(event.target.value) })
                }
                className="mt-1 w-full rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
              />
            </label>

            <label className="block">
              {t("settings.break_even_trigger")}
              <input
                type="number"
                step="any"
                value={form.break_even_trigger ?? ""}
                onChange={(event) =>
                  patch({ break_even_trigger: nullableNumber(event.target.value) })
                }
                className="mt-1 w-full rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
              />
            </label>

            <label className="block">
              {t("settings.break_even_amount")}
              <input
                type="number"
                step="any"
                value={form.break_even_amount ?? ""}
                onChange={(event) =>
                  patch({ break_even_amount: nullableNumber(event.target.value) })
                }
                className="mt-1 w-full rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
              />
            </label>

            <label className="block">
              {t("settings.session_start")}
              <input
                type="time"
                value={form.session_start}
                onChange={(event) => patch({ session_start: event.target.value })}
                className="mt-1 w-full rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
              />
            </label>

            <label className="block">
              {t("settings.session_end")}
              <input
                type="time"
                value={form.session_end}
                onChange={(event) => patch({ session_end: event.target.value })}
                className="mt-1 w-full rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
              />
            </label>

            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={form.session_overnight}
                onChange={(event) =>
                  patch({ session_overnight: event.target.checked })
                }
              />
              {t("settings.session_overnight")}
            </label>

            <label className="block">
              {t("settings.max_hold_seconds")}
              <input
                type="number"
                min="1"
                value={form.max_hold_seconds ?? ""}
                onChange={(event) =>
                  patch({ max_hold_seconds: nullableNumber(event.target.value) })
                }
                className="mt-1 w-full rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
              />
            </label>

            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={form.allow_short}
                onChange={(event) => patch({ allow_short: event.target.checked })}
              />
              {t("settings.allow_short")}
            </label>

            <label className="block">
              {t("settings.contract_size")}
              <input
                type="number"
                step="any"
                value={form.contract_size}
                onChange={(event) =>
                  patch({ contract_size: requiredNumber(event.target.value) })
                }
                className="mt-1 w-full rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
              />
            </label>

            <label className="block">
              {t("settings.volume_min")}
              <input
                type="number"
                step="any"
                value={form.volume_min}
                onChange={(event) =>
                  patch({ volume_min: requiredNumber(event.target.value) })
                }
                className="mt-1 w-full rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
              />
            </label>

            <label className="block">
              {t("settings.volume_max")}
              <input
                type="number"
                step="any"
                value={form.volume_max}
                onChange={(event) =>
                  patch({ volume_max: requiredNumber(event.target.value) })
                }
                className="mt-1 w-full rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
              />
            </label>

            <label className="block">
              {t("settings.volume_step")}
              <input
                type="number"
                step="any"
                value={form.volume_step}
                onChange={(event) =>
                  patch({ volume_step: requiredNumber(event.target.value) })
                }
                className="mt-1 w-full rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
              />
            </label>

            <div className="md:col-span-2">
              <span className="mb-2 block text-slate-400">{t("settings.weekdays")}</span>
              <div className="flex flex-wrap gap-2">
                {WEEKDAYS.map((day) => (
                  <button
                    key={day}
                    type="button"
                    aria-pressed={form.weekdays.includes(day)}
                    onClick={() => toggleDay(day)}
                    className={`rounded-md border px-2 py-1 text-xs ${
                      form.weekdays.includes(day)
                        ? "border-sky-500 bg-sky-500/15 text-sky-200"
                        : "border-slate-700 text-slate-400"
                    }`}
                  >
                    {t(`settings.weekday_${day}`)}
                  </button>
                ))}
              </div>
            </div>

            <div className="md:col-span-2 flex items-center gap-3">
              <button
                type="button"
                disabled={busy}
                onClick={() => void save()}
                className="rounded-md bg-sky-600 px-3 py-1 disabled:opacity-50"
              >
                {busy ? t("settings.saving") : t("settings.save")}
              </button>
              {message ? (
                <span role="status" className="text-sm text-emerald-300">
                  {message}
                </span>
              ) : null}
            </div>
          </div>
        ) : (
          <Loading label={t("common.loading")} />
        )}
      </Card>

      <Card title={t("settings.inventory")}>
        {inventory.length === 0 ? (
          <Loading label={t("common.loading")} />
        ) : (
          <ul className="divide-y divide-slate-800 text-sm">
            {inventory.map((group) => (
              <li key={group.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
                <span>{t(group.title_key)}</span>
                <span className="text-xs text-slate-400">{group.path}</span>
                <span className="text-xs">
                  {group.editable ? t("settings.editable") : t("settings.read_only")}
                  {" · "}
                  {group.audit ? t("settings.audit_supported") : t("settings.audit_not_supported")}
                </span>
              </li>
            ))}
          </ul>
        )}
      </Card>

      <Card title={t("settings.audit")}>
        <div className="mb-2 flex flex-wrap items-center gap-2 text-sm">
          <button
            type="button"
            onClick={() => void refreshAudit()}
            disabled={auditLoading}
            className="rounded-md border border-slate-700 px-2 py-1 disabled:opacity-40"
          >
            {t("settings.audit_refresh")}
          </button>
          <span className="text-xs text-slate-400">
            {t("settings.audit_count", { total: auditTotal })}
          </span>
          {auditLoading ? <span className="text-xs text-slate-400">{t("common.loading")}</span> : null}
        </div>
        {auditError ? (
          <ErrorState message={auditError} />
        ) : audit.length === 0 ? (
          <EmptyState title={t("settings.audit_empty")} />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="text-slate-400">
                  <th className="text-start">{t("settings.audit_time")}</th>
                  <th className="text-start">{t("settings.audit_action")}</th>
                  <th className="text-start">{t("settings.audit_symbol")}</th>
                  <th className="text-start">{t("settings.audit_actor")}</th>
                  <th className="text-start">{t("settings.audit_changes")}</th>
                </tr>
              </thead>
              <tbody>
                {audit.map((row) => (
                  <tr key={row.id} className="border-t border-slate-800 align-top">
                    <td>{row.created_at.slice(0, 16).replace("T", " ")}</td>
                    <td>{row.action}</td>
                    <td>{row.symbol}</td>
                    <td>{row.actor_username ?? "—"}</td>
                    <td className="break-all font-mono">{changesSummary(row.changes)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {error ? <ErrorState message={error} /> : null}
    </div>
  );
}