import { useEffect, useState } from "react";
import { apiFetch } from "../api/client";
import { Card, EmptyState, ErrorState, Loading } from "../components/ui";

type SymbolRow = { id: number; mt5_symbol: string; display_name?: string };

type SymbolSettings = {
  fixed_volume: number;
  risk_percent: number | null;
  session_start: string;
  session_end: string;
  allow_short: boolean;
  contract_size: number;
};

export default function Settings() {
  const [symbols, setSymbols] = useState<SymbolRow[]>([]);
  const [symbol, setSymbol] = useState("");
  const [settings, setSettings] = useState<SymbolSettings | null>(null);
  const [form, setForm] = useState<SymbolSettings | null>(null);
  const [language, setLanguage] = useState(
    () => localStorage.getItem("ui_language") ?? "fa",
  );
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let alive = true;
    apiFetch<SymbolRow[]>("/api/symbols")
      .then((rows) => {
        if (!alive) return;
        setSymbols(rows);
        if (rows.length > 0) setSymbol(rows[0].mt5_symbol);
      })
      .catch(() => {
        if (alive) setError("خطای دریافت نمادها");
      });
    return () => {
      alive = false;
    };
  }, []);

  useEffect(() => {
    if (symbol === "") {
      setSettings(null);
      setForm(null);
      return;
    }
    let alive = true;
    apiFetch<SymbolSettings>(`/api/symbols/${encodeURIComponent(symbol)}/settings`)
      .then((payload) => {
        if (alive) {
          setSettings(payload);
          setForm(payload);
        }
      })
      .catch(() => {
        if (alive) setError("خطای دریافت تنظیمات نماد");
      });
    return () => {
      alive = false;
    };
  }, [symbol]);

  async function save() {
    if (!form || !symbol) return;
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      const updated = await apiFetch<SymbolSettings>(
        `/api/symbols/${encodeURIComponent(symbol)}/settings`,
        { method: "PATCH", body: JSON.stringify(form) },
      );
      setSettings(updated);
      setForm(updated);
      setMessage("تنظیمات ذخیره شد");
    } catch (err) {
      setError(err instanceof Error ? err.message : "ذخیره تنظیمات ناموفق بود");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold">تنظیمات</h1>

      <Card title="زبان و نمایش">
        <label className="text-sm">
          زبان
          <select
            value={language}
            onChange={(event) => {
              setLanguage(event.target.value);
              localStorage.setItem("ui_language", event.target.value);
            }}
            className="mr-2 rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
          >
            <option value="fa">فارسی</option>
            <option value="en">English</option>
          </select>
        </label>
      </Card>

      <Card title="تنظیمات نماد">
        {symbols.length === 0 ? (
          <EmptyState title="نمادی وجود ندارد" />
        ) : (
          <div className="space-y-2 text-sm">
            <select
              value={symbol}
              onChange={(event) => setSymbol(event.target.value)}
              className="rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
            >
              {symbols.map((row) => (
                <option key={row.id} value={row.mt5_symbol}>
                  {row.mt5_symbol}
                </option>
              ))}
            </select>
            {form ? (
              <div className="grid grid-cols-2 gap-2">
                <label className="flex items-center gap-2">
                  حجم ثابت
                  <input
                    type="number"
                    step="any"
                    value={form.fixed_volume}
                    onChange={(event) =>
                      setForm({ ...form, fixed_volume: Number(event.target.value) })
                    }
                    className="w-full rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
                  />
                </label>
                <label className="flex items-center gap-2">
                  ریسک (٪)
                  <input
                    type="number"
                    step="any"
                    value={form.risk_percent ?? ""}
                    onChange={(event) =>
                      setForm({
                        ...form,
                        risk_percent:
                          event.target.value === "" ? null : Number(event.target.value),
                      })
                    }
                    className="w-full rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
                  />
                </label>
                <input
                  value={form.session_start}
                  onChange={(event) => setForm({ ...form, session_start: event.target.value })}
                  placeholder="session_start"
                  className="rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
                />
                <input
                  value={form.session_end}
                  onChange={(event) => setForm({ ...form, session_end: event.target.value })}
                  placeholder="session_end"
                  className="rounded-md border border-slate-700 bg-slate-950 px-2 py-1"
                />
                <label className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={form.allow_short}
                    onChange={(event) => setForm({ ...form, allow_short: event.target.checked })}
                  />
                  short مجاز
                </label>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => void save()}
                  className="rounded-md bg-sky-600 px-3 py-1 disabled:opacity-50"
                >
                  {busy ? "در حال ذخیره…" : "ذخیره"}
                </button>
              </div>
            ) : (
              <Loading />
            )}
          </div>
        )}
      </Card>

      {error ? <ErrorState message={error} /> : null}
      {message ? <p role="status" className="text-sm text-emerald-300">{message}</p> : null}
    </div>
  );
}