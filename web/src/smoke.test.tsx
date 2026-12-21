import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { AuthProvider } from "./auth/AuthContext";
import { AppRoutes } from "./App";
import { setToken } from "./api/client";

const apiFetchPage = vi.hoisted(() =>
  vi.fn(
    async (path: string): Promise<{ items: unknown[]; total: number }> => ({
      items: [],
      total: 0,
    }),
  ),
);

const apiFetch = vi.hoisted(() =>
  vi.fn(async (path: string, init?: RequestInit) => {
    const method = init?.method ?? "GET";
    if (method === "PATCH" && path.startsWith("/api/symbols/") && path.endsWith("/settings")) {
      return JSON.parse(String(init?.body ?? "{}"));
    }
    if (path === "/api/symbols" && method === "POST") {
      return { id: 2, symbol: "TESTUSD_l", display_name: "TESTUSD_l", is_tradeable: true, is_whitelist: true };
    }
    if (path.startsWith("/api/symbols/") && method === "DELETE") return undefined;
    if (path === "/auth/login") {
      return { token: "test-token", user: { username: "demo", role: "admin" } };
    }
    if (path === "/auth/me") return { username: "demo", role: "admin" };
    if (path === "/api/equity") {
      return {
        day_start_total: 10_000,
        daily_peak_max: 10_100,
        total_peak_max: 10_200,
        open_positions: 2,
        closed_pnl_total: 35,
        equity_curve: [{ time: "2026-12-16T09:00:00+00:00", equity: 0 }],
        as_of: "2026-12-16T10:00:00+00:00",
      };
    }
    if (path === "/api/ops/status") {
      return {
        generated_at: "2026-12-21T00:00:00+00:00",
        worker: {
          status: "ok",
          stale: false,
          errors: 0,
          started_at: "2026-12-21T00:00:00+00:00",
          finished_at: "2026-12-21T00:00:00+00:00",
          next_run_at: null,
          exit_code: 0,
        },
        data: [
          {
            symbol: "EURUSD",
            timeframe: "M1",
            last_success_at: "2026-12-21T00:00:00+00:00",
            last_utc: "2026-12-21T00:00:00+00:00",
            age_seconds: 45,
            stale: false,
            status: "ok",
            error: null,
          },
          {
            symbol: "GBPUSD",
            timeframe: "H1",
            last_success_at: "2026-12-20T22:00:00+00:00",
            last_utc: "2026-12-20T22:00:00+00:00",
            age_seconds: 900,
            stale: true,
            status: "stale",
            error: null,
          },
        ],
        disk: { used_percent: 42.5, ok: true },
        backup: {
          latest_id: "b1",
          latest_created_at: "2026-12-21T00:00:00+00:00",
          age_seconds: 3600,
          count: 3,
          ok: true,
        },
        api_errors: { last_hour: 0, total: 0, ok: true },
        mt5_terminal: { running: true, ok: true },
        alerts: [],
      };
    }
    if (path === "/api/positions") {
      return [
        {
          trade_id: 1,
          symbol: "EURUSD",
          side: "buy",
          volume: 0.5,
          entry_price: 1.1,
          entry_time: "2026-12-16T09:00:00+00:00",
          bars_held: 5,
          status: "open",
        },
        {
          trade_id: 2,
          symbol: "GBPUSD",
          side: "sell",
          volume: 0.2,
          entry_price: 1.27,
          entry_time: "2026-12-16T09:05:00+00:00",
          bars_held: 2,
          status: "open",
        },
      ];
    }
    if (path.startsWith("/api/bars")) {
      return [
        { time: "2026-12-16T09:00:00+00:00", open: 1.1, high: 1.11, low: 1.09, close: 1.105, volume: 10 },
        { time: "2026-12-16T09:01:00+00:00", open: 1.105, high: 1.12, low: 1.10, close: 1.115, volume: 10 },
      ];
    }
    if (path === "/api/strategies") {
          return [
            {
              id: 1,
              name: "sma-opt",
              type: "sma",
              symbol: "EURUSD",
              timeframe: "M1",
              parameters: { fast: 5, slow: 10, allow_short: true },
              enabled: true,
              version: 1,
            },
          ];
        }
        if (path.startsWith("/api/strategies/") && path.includes("/versions/") && path.endsWith("/code")) {
          return { code: "" };
        }
        if (path.startsWith("/api/strategies/") && path.includes("/versions")) {
          return [];
        }
    if (path === "/api/symbols") {
          return [
            { id: 1, symbol: "EURUSD", display_name: "EURUSD" },
            { id: 2, symbol: "TESTUSD_l", display_name: "TESTUSD_l" },
          ];
        }
    if (path.startsWith("/api/symbols/EURUSD/settings")) {
          return {
            symbol: "EURUSD",
            is_enabled: true,
            fixed_volume: 0.5,
            risk_percent: 1,
            order_type: "market",
            timeout_seconds: null,
            break_even_trigger: null,
            break_even_amount: null,
            session_start: "09:00",
            session_end: "17:00",
            session_overnight: false,
            weekdays: [0, 1, 2, 3, 4, 5],
            max_hold_seconds: null,
            allow_short: true,
            contract_size: 100,
            volume_min: 0.01,
            volume_max: 100,
            volume_step: 0.01,
                      };
                    }
                if (path === "/api/logs/decisions") return [];
                if (path === "/api/logs/execution") return [];
                if (path.startsWith("/api/scores?")) {
      return [
        {
          id: 1,
          symbol: "EURUSD",
          timeframe: "M1",
          strategy_score: 0.6,
          ml_score: 0.7,
          score_total: 0.65,
          components: { strategy: 0.6, ml: 0.7 },
          created_at: "2026-12-16T10:00:00+00:00",
        },
      ];
    }
    if (path === "/api/scores/weights") {
      return {
        strategy_total: 1,
        ml_total: 1,
        flat_weights: { strategy: 0.6, ml: 0.4 },
        last_change: { reason: "initial" },
      };
    }
    if (path === "/api/live/approvals") {
      return [
        {
          id: 1,
          account: "ACC-1",
          server: "SRV-1",
          connection_id: "conn-1",
          policy_hash: "a".repeat(64),
          active: true,
          revoked_at: null,
        },
      ];
    }
    if (path === "/api/live/kill-switch") {
      return {
        active: false,
        reason: "",
        actor: "",
        updated_at: "2026-12-16T10:00:00+00:00",
      };
    }
    if (path === "/api/live/attempts") {
          return [
        {
          id: 1,
          account: "ACC-1",
          server: "SRV-1",
          connection_id: "conn-1",
          symbol: "EURUSD",
          strategy_id: 1,
          volume: 0.1,
          decision: "denied",
          code: "kill_switch_active",
          created_at: "2026-12-16T10:00:00+00:00",
        },
          ];
      }
    if (path === "/api/live/dashboard") {
      return {
        scope: "live/demo",
        generated_at: "2026-12-18T12:00:00+00:00",
        counts: {
          orders: 2,
          filled_orders: 1,
          unknown_orders: 1,
          ambiguous_reconciliations: 1,
          open_trades: 1,
          closed_trades: 1,
          active_approvals: 1,
          kill_switch_active: true,
        },
        orders: [
          {
            id: 1,
            symbol: "XAUUSD_l",
            status: "unknown",
            volume_requested: 0.02,
            volume_filled: 0.01,
            broker_ticket: null,
            last_error: "timeout",
            created_at: "2026-12-18T11:50:00+00:00",
          },
          {
            id: 2,
            symbol: "XAUUSD_l",
            status: "filled",
            volume_requested: 0.01,
            volume_filled: 0.01,
            broker_ticket: "5001",
            last_error: "",
            created_at: "2026-12-18T11:40:00+00:00",
          },
        ],
        trades: [
          {
            id: 1,
            symbol: "XAUUSD_l",
            status: "open",
            volume: 0.01,
            net_pnl: 0,
            exit_price: null,
            entry_time: "2026-12-18T11:40:00+00:00",
          },
          {
            id: 2,
            symbol: "XAUUSD_l",
            status: "closed",
            volume: 0.01,
            net_pnl: 9.3,
            exit_price: 2010,
            entry_time: "2026-12-18T10:00:00+00:00",
          },
        ],
        approvals: [
          {
            id: 1,
            account: "ACC-1",
            server: "SRV-1",
            active: true,
          },
        ],
        kill_switch: {
                  active: true,
                  reason: "test",
                  actor: "test",
                  updated_at: "2026-12-18T11:55:00+00:00",
                },
                broker_snapshot: {
                  id: 1,
                  account: "ACC-1",
                  server: "SRV-1",
                  connection_id: "conn-1",
                  captured_at: "2026-12-18T11:58:00+00:00",
                  source: "mt5",
                  status: "ok",
                  equity: 10001.5,
                  balance: 10000,
                  positions: [
                    {
                      ticket: 7001,
                      symbol: "XAUUSD_l",
                      type: 0,
                      volume: 0.01,
                      open_price: 2000,
                      current_price: 2001,
                      profit: 10,
                      swap: 0,
                      commission: 0,
                      magic: 1,
                      comment: "test",
                    },
                  ],
                  orders: [],
                  error: null,
                  age_seconds: 120,
                  is_stale: false,
                },
                alerts: [
          {
            code: "live_unknown_orders",
            message: "سفارشهای unknown/sent/partial نیازمند بررسی یا resolution هستند",
            count: 1,
          },
          {
            code: "live_ambiguous_reconciliations",
            message: "روشهای همترازی ambiguous/incomplete_history نیازمند تصمیم دستی هستند",
            count: 1,
          },
          {
            code: "kill_switch_active",
            message: "kill switch فعال است؛ سفارشهای live مسدود هستند",
            count: 1,
          },
        ],
      };
    }
    if (path === "/api/backups/offsite") {
      return [];
    }
    if (path === "/api/backups") {
      return [
        {
          id: "b1",
          created_at: "2026-12-16T10:00:00+00:00",
          source: "/tmp/source.sqlite",
          file: "b1.sqlite",
          sha256: "abcdef",
          size_bytes: 123,
        },
      ];
    }
    if (path === "/api/backup") {
      return {
        id: "b2",
        created_at: "2026-12-16T10:05:00+00:00",
        source: "/tmp/source.sqlite",
        file: "b2.sqlite",
        sha256: "abcdef2",
        size_bytes: 124,
      };
    }
    if (path === "/api/restore") {
      return {
        backup: {
          id: "b1",
          created_at: "2026-12-16T10:00:00+00:00",
          source: "/tmp/source.sqlite",
          file: "restored-b1.sqlite",
          sha256: "abcdef",
          size_bytes: 123,
        },
        staging_path: "/tmp/backups/staging/restored-b1.sqlite",
        warning: "staging_only",
      };
    }
    if (path === "/api/backtests") return [];
    if (path.startsWith("/api/risk/state")) {
      return {
        id: 1,
        strategy_id: 1,
        day_key: "2026-12-16",
        day_start_equity: 10000,
        daily_peak_equity: 10100,
        total_peak_equity: 10200,
        reset_count: 0,
      };
    }
    if (path.startsWith("/api/ml/models")) {
          return [
            {
              id: 1,
              symbol: "XRPUSD_l",
              timeframe: "M15",
              version: 2,
              model_type: "gradient_boosting",
              status: "candidate",
              is_active: false,
              metrics: {
                accuracy: 0.9,
                test_accuracy: 0.9023,
                test_precision: 0.9355,
                test_recall: 0.7342,
                test_f1: 0.8227,
                n_test: 256,
                test_baseline_accuracy: 0.6914,
                test_overfit_gap: 0.2109,
              },
              metadata: {
                data: {
                  source: "trades",
                  rows: 1296,
                  bars_start_utc: "2026-10-28T12:45:00Z",
                  bars_end_utc: "2026-12-20T00:00:00Z",
                  trades_start_utc: "2026-10-29T01:15:00Z",
                  trades_end_utc: "2026-12-19T19:00:00Z",
                  fingerprint: "de4f6d41a36d6603aceb399f1faf7ebfcf59cb6b70e2a25efabe97f057973087",
                },
                split: {
                  train: [0, 777],
                  val: [779, 1038],
                  test: [1040, 1296],
                  purge: 1,
                  embargo: 1,
                  gap: 2,
                  n_train: 777,
                  n_val: 259,
                  n_test: 256,
                },
                leakage: {
                  pass: true,
                  causal_features: true,
                  test_after_val: true,
                  checks: [
                    "future_shuffle_past_features",
                    "labels_use_future_only",
                    "purge_embargo_between_splits",
                  ],
                },
                provenance: {
                  trained_at: "2026-12-20T03:37:08Z",
                  trained_by: "api",
                  libraries: { sklearn: "1.10.0" },
                },
              },
            },
          ];
        }
        if (path.startsWith("/api/ml/training/runs")) {
          return [
            {
              id: 1,
              symbol: "XRPUSD_l",
              timeframe: "M15",
              model_type: "gradient_boosting",
              status: "completed",
              metrics: {
                test_accuracy: 0.9023,
                test_precision: 0.9355,
                test_recall: 0.7342,
                test_f1: 0.8227,
                n_test: 256,
                test_baseline_accuracy: 0.6914,
                test_overfit_gap: 0.2109,
              },
              metadata: {
                data: { source: "trades", rows: 1296, fingerprint: "de4f6d41" },
                split: { train: [0, 777], val: [779, 1038], test: [1040, 1296], gap: 2 },
                leakage: { pass: true, causal_features: true },
                provenance: { trained_at: "2026-12-20T03:37:08Z", trained_by: "api" },
              },
            },
          ];
        }
    if (path.startsWith("/api/optimize")) {
      return {
        best_params: { fast: 5, slow: 20, allow_short: true },
        best_metric: 0.5,
        windows: 2,
        out_of_sample_metrics: [0.4, 0.6],
        window_results: [
          { window_index: 1, best_params: { fast: 5, slow: 20 }, best_metric: 0.5 },
        ],
      };
    }
    if (path.startsWith("/api/orders")) {
      return [
        {
          order_id: 1,
          symbol: "EURUSD",
          side: "buy",
          volume: 0.5,
          status: "filled",
          created_at: "2026-12-16T09:00:00+00:00",
          reject_reason: null,
        },
        {
          order_id: 2,
          symbol: "GBPUSD",
          side: "sell",
          volume: 0.2,
          status: "rejected",
          created_at: "2026-12-16T09:05:00+00:00",
          reject_reason: "session",
        },
      ];
    }
    if (path === "/api/settings/inventory") {
          return [
            {
              id: "symbols",
              title_key: "settings.inventory.symbols",
              path: "/api/symbols",
              editable: true,
              audit: true,
            },
            {
              id: "risk",
              title_key: "settings.inventory.risk",
              path: "/api/risk",
              editable: true,
              audit: false,
            },
          ];
        }
        return {};
      }),
    );

vi.mock("./api/client", async (importOriginal) => {
  const actual = await importOriginal<typeof import("./api/client")>();
  return { ...actual, apiFetch, apiFetchPage };
});

function renderApp(entry: string) {
  return render(
    <MemoryRouter initialEntries={[entry]}>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </MemoryRouter>,
  );
}

beforeEach(() => {
  localStorage.clear();
    apiFetch.mockClear();
    apiFetchPage.mockClear();
});

describe("dashboard smoke", () => {
  it("shows login and then overview after submitting", async () => {
    const user = userEvent.setup();
    renderApp("/login");
    expect(screen.getByRole("heading", { name: "ورود" })).toBeInTheDocument();

    await user.type(screen.getByLabelText("کاربری"), "demo");
    await user.type(screen.getByLabelText("رمز"), "secret");
    await user.click(screen.getByRole("button", { name: "ورود" }));

    expect(
      await screen.findByRole("heading", { name: "نمای کلی" }),
    ).toBeInTheDocument();
    expect((await screen.findAllByText("EURUSD")).length).toBeGreaterThan(0);
  });

  it("renders overview with an existing token", async () => {
    setToken("existing-token");
    renderApp("/overview");
    expect(
      await screen.findByRole("heading", { name: "نمای کلی" }),
    ).toBeInTheDocument();
    expect((await screen.findAllByText("GBPUSD")).length).toBeGreaterThan(0);
    expect(await screen.findByTestId("candle-chart")).toBeInTheDocument();
    expect(await screen.findByTestId("equity-chart")).toBeInTheDocument();
    expect(
      await screen.findByRole("heading", { name: "سلامت داده و عملیات" }),
    ).toBeInTheDocument();
    expect((await screen.findAllByText("stale")).length).toBeGreaterThan(0);
  });

  it("opens the mobile navigation drawer", async () => {
    const user = userEvent.setup();
    setToken("existing-token");
    renderApp("/overview");
    expect(
      screen.queryByRole("button", { name: "بستن منو" }),
    ).not.toBeInTheDocument();
    await user.click(await screen.findByRole("button", { name: "منوی" }));
    expect(
      screen.getByRole("button", { name: "بستن منو" }),
    ).toBeInTheDocument();
    expect(
      screen.getAllByRole("link", { name: "استراتژیها" }).length,
    ).toBeGreaterThan(1);
  });

  it("shows the optimization form with strategies", async () => {
    setToken("existing-token");
    renderApp("/optimization");
    expect(await screen.findByRole("heading", { name: /بهینه/ })).toBeInTheDocument();
    expect(await screen.findByText("sma-opt")).toBeInTheDocument();
  });

  it("requires reason and actor before a risk reset", async () => {
    const user = userEvent.setup();
    setToken("existing-token");
    renderApp("/risk");
    const submit = await screen.findByRole("button", { name: "ریزش" });
    expect(submit).toBeDisabled();

    await user.type(screen.getByPlaceholderText("دلیل (اجباری)"), "manual check");
    await user.type(screen.getByPlaceholderText("actor (اجباری)"), "desk");
    expect(submit).toBeEnabled();
  });

  it("shows settings and log pages", async () => {
      setToken("existing-token");
      renderApp("/settings");
      expect(await screen.findByRole("heading", { name: "تنظیمات" })).toBeInTheDocument();
      expect(await screen.findByText("EURUSD")).toBeInTheDocument();

      renderApp("/logs");
      expect(await screen.findByRole("heading", { name: "لاگ‌ها" })).toBeInTheDocument();
    });

    it("shows OOS and provenance on the models page", async () => {
      setToken("existing-token");
      renderApp("/models");
      expect(
        await screen.findByRole("heading", { name: /مدل‌ها و آموزش/ }),
      ).toBeInTheDocument();
      expect((await screen.findAllByText(/دقت OOS/)).length).toBeGreaterThan(0);
      expect((await screen.findAllByText("0.9023")).length).toBeGreaterThan(0);
      expect(
        (await screen.findAllByText(/منبع داده و پروونانس/)).length,
      ).toBeGreaterThan(0);
    });

  it("shows backups and restores to staging", async () => {
    const user = userEvent.setup();
    vi.stubGlobal("confirm", () => true);
    setToken("existing-token");
    renderApp("/backups");
    expect(await screen.findByText("b1.sqlite")).toBeInTheDocument();

    await user.click(screen.getByLabelText("انتخاب"));
    await user.click(screen.getByRole("button", { name: "بازیابی در staging" }));
    expect(await screen.findByText(/restored-b1/)).toBeInTheDocument();
  });

  it("shows live gate approvals, kill switch, and attempts", async () => {
      setToken("existing-token");
      renderApp("/live");
      expect(await screen.findByRole("heading", { name: "گیت زنده" })).toBeInTheDocument();
      expect((await screen.findAllByText("ACC-1")).length).toBeGreaterThan(0);
    });

    it("shows live/demo dashboard counts and alerts", async () => {
      setToken("existing-token");
      renderApp("/live-dashboard");
      expect(
        await screen.findByRole("heading", { name: /داشبورد زنده/ }),
      ).toBeInTheDocument();
      expect(await screen.findByText("live_unknown_orders")).toBeInTheDocument();
                expect((await screen.findAllByText("XAUUSD_l")).length).toBeGreaterThan(0);
                expect((await screen.findAllByText(/ACC-1 \/ SRV-1/)).length).toBeGreaterThan(0);
                expect(await screen.findByText(/ok · 120s/)).toBeInTheDocument();
          });

  it("shows scoring snapshots and weights", async () => {
    setToken("existing-token");
    renderApp("/scoring");
    expect(await screen.findByRole("heading", { name: "امتیاز" })).toBeInTheDocument();
    expect(await screen.findByText("EURUSD")).toBeInTheDocument();
  });

  it("saves full symbol settings and manages the whitelist", async () => {
    const user = userEvent.setup();
    setToken("existing-token");
    renderApp("/settings");
    expect(await screen.findByRole("heading", { name: "تنظیمات" })).toBeInTheDocument();

    await screen.findByLabelText("نوع سفارش");
    await user.selectOptions(screen.getByLabelText("نوع سفارش"), "limit");
    await user.click(screen.getByRole("button", { name: /یک.{0,2}شنبه/ }));
        await user.click(screen.getByRole("button", { name: "ذخیره" }));

    await waitFor(() => {
      const patchCall = apiFetch.mock.calls.find(
        ([path, init]) =>
          String(path).includes("/settings") && init?.method === "PATCH",
      );
      expect(patchCall).toBeDefined();
      const body = JSON.parse(String(patchCall?.[1]?.body));
      expect(body.order_type).toBe("limit");
      expect(body.weekdays).toContain(6);
    });

    await user.type(
      screen.getByPlaceholderText("نام نماد جدید"),
      "TESTUSD_l",
    );
    await user.click(screen.getByRole("button", { name: "افزودن به وایت لیست" }));

    await waitFor(() => {
          const postCall = apiFetch.mock.calls.find(
            ([path, init]) => path === "/api/symbols" && init?.method === "POST",
          );
          expect(postCall).toBeDefined();
          expect(JSON.parse(String(postCall?.[1]?.body))).toEqual({
            symbol: "TESTUSD_l",
          });
        });

        const deleteButton = await screen.findByRole("button", {
          name: /حذف TESTUSD_l/,
        });
        await user.click(deleteButton);
        await waitFor(() => {
          const deleteCall = apiFetch.mock.calls.find(
            ([path, init]) =>
              path === "/api/symbols/TESTUSD_l" && init?.method === "DELETE",
          );
          expect(deleteCall).toBeDefined();
        });
      });

  it("switches the UI to English and LTR", async () => {
      const user = userEvent.setup();
      setToken("existing-token");
      renderApp("/overview");
      expect(
        await screen.findByRole("heading", { name: "نمای کلی" }),
      ).toBeInTheDocument();

      await user.selectOptions(screen.getByLabelText("زبان"), "en");

      expect(
        await screen.findByRole("heading", { name: "Overview" }),
      ).toBeInTheDocument();
      expect(document.documentElement).toHaveAttribute("lang", "en");
      expect(document.documentElement).toHaveAttribute("dir", "ltr");
    });

    it("translates the models page into English", async () => {
      const user = userEvent.setup();
      setToken("existing-token");
      renderApp("/models");
      expect(
        await screen.findByRole("heading", { name: /مدل‌ها و آموزش/ }),
      ).toBeInTheDocument();

      await user.selectOptions(screen.getByLabelText("زبان"), "en");

      expect(
        await screen.findByRole("heading", { name: "Models and training" }),
      ).toBeInTheDocument();
      expect(document.body.textContent ?? "").toContain("Test samples:");
    });

    it("translates the strategies page into English", async () => {
      const user = userEvent.setup();
      setToken("existing-token");
      renderApp("/strategies");
      expect(
        await screen.findByRole("heading", { name: /استراتژیها و بکتست/ }),
      ).toBeInTheDocument();

      await user.selectOptions(screen.getByLabelText("زبان"), "en");

      expect(
        await screen.findByRole("heading", { name: "Strategies and backtests" }),
      ).toBeInTheDocument();
      expect(await screen.findByText("Upload code")).toBeInTheDocument();
    });

  it("shows decisions and execution logs in Logs tabs", async () => {
    const user = userEvent.setup();
    setToken("existing-token");
    const original =
      apiFetch.getMockImplementation() ??
      (async (path: string, init?: RequestInit) => {
        if (path === "/api/backtests") return [];
        if (path === "/api/orders?limit=50") return [];
        if (path === "/api/logs/decisions") return [];
        if (path === "/api/logs/execution") return [];
        return {};
      });
    apiFetchPage.mockImplementation(async (path: string) => {
          if (path.startsWith("/api/logs/decisions")) {
            return {
              items: [
                {
                  id: 1,
                  strategy_id: 1,
                  symbol: "EURUSD",
                  timeframe: "M1",
                  bar_time: "2026-12-20T10:00:00+00:00",
                  strategy_side: "buy",
                  ml_side: "buy",
                  ml_score: 0.8,
                  ml_confidence: 0.7,
                  ml_reason: "test_signal",
                  ml_evaluated: true,
                  ml_filtered: false,
                  model_id: null,
                  model_version: 1,
                  created_at: "2026-12-20T10:00:00+00:00",
                },
              ],
              total: 1,
            };
          }
          if (path.startsWith("/api/logs/execution")) {
            return {
              items: [
                {
                  id: 1,
                  strategy_id: 1,
                  strategy_version: 1,
                  code_sha256: "a".repeat(64),
                  allowed: true,
                  reason: "ok",
                  created_at: "2026-12-20T10:01:00+00:00",
                },
              ],
              total: 1,
            };
          }
          return { items: [], total: 0 };
        });
        apiFetch.mockImplementation(async (path: string, init?: RequestInit) => {
          if (path === "/api/backtests") return [];
          if (path === "/api/orders?limit=50") return [];
          if (path === "/api/logs/meta") {
            return {
              retention: {
                              days: 30,
                              max_rows: 200_000,
                              max_rows_per_table: 200_000,
                              purge_enabled: true,
                              purge_mode: "manual",
                              last_purged_at: null,
                              note: "policy enabled; purge runs only via explicit maintenance/CLI",
                            },
              redaction: {
                fields: ["ml_reason", "reason"],
                secret_fields: ["api_key", "token", "secret", "password"],
                patterns: ["credential assignments"],
                ui_truncates: ["code_sha256"],
                note: "test",
              },
              pagination: { default_limit: 50, max_limit: 200 },
              counts: { decisions: 1, execution: 1 },
            };
          }
          if (path === "/api/logs/decisions") return [];
          if (path === "/api/logs/execution") return [];
          return original(path, init);
        });

    renderApp("/logs");
    expect(
      await screen.findByRole("heading", { name: /لاگ.{0,2}ها/ }),
    ).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /تصمیم/ }));
        expect(await screen.findByText("test_signal")).toBeInTheDocument();

        await user.click(screen.getByRole("button", { name: /^اجرا$/ }));
        expect(await screen.findByText("ok")).toBeInTheDocument();

    apiFetch.mockImplementation(original);
  });

  it("filters positions and orders by symbol", async () => {
    const user = userEvent.setup();
    setToken("existing-token");
    renderApp("/overview");
    expect((await screen.findAllByText("EURUSD")).length).toBeGreaterThan(0);

    await user.selectOptions(screen.getByLabelText("نماد"), "GBPUSD");
    expect(screen.queryByText("filled")).not.toBeInTheDocument();
    expect(screen.getByText("rejected")).toBeInTheDocument();
    expect(screen.getByText("— session")).toBeInTheDocument();
  });
});