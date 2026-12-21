import { describe, expect, it, vi } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { I18nProvider } from "./i18n";
import Settings from "./pages/Settings";

const apiFetch = vi.hoisted(() => vi.fn());
const apiFetchPage = vi.hoisted(() => vi.fn());

vi.mock("./api/client", () => ({
  apiFetch,
  apiFetchPage,
  setToken: vi.fn(),
}));

const fullSettings = {
  symbol: "EURUSD",
  is_enabled: true,
  fixed_volume: 0.5,
  risk_percent: 0.5,
  order_type: "market",
  timeout_seconds: 30,
  break_even_trigger: 1.1,
  break_even_amount: 0.1,
  session_start: "09:00",
  session_end: "17:00",
  session_overnight: false,
  weekdays: [1, 2, 3],
  max_hold_seconds: 3600,
  allow_short: true,
  contract_size: 100,
  volume_min: 0.01,
  volume_max: 50,
  volume_step: 0.01,
};

const inventory = [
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

const auditRow = {
  id: 1,
  created_at: "2026-12-21T12:00:00Z",
  action: "settings_updated",
  symbol: "EURUSD",
  actor_id: 1,
  actor_username: "desk",
  changes: { fields: ["risk_percent"], values: { risk_percent: 0.75 } },
  detail: null,
};

function client() {
  apiFetch.mockImplementation(async (path: string, init?: RequestInit) => {
    if (path === "/api/symbols") {
      return [
        { id: 1, symbol: "EURUSD", is_whitelist: true },
        { id: 2, symbol: "TESTUSD_l", is_whitelist: true },
      ];
    }
    if (path === "/api/settings/inventory") {
      return inventory;
    }
    if (path.startsWith("/api/symbols/EURUSD/settings")) {
      if (init?.method === "PATCH") return { ...fullSettings, risk_percent: 0.75 };
      return fullSettings;
    }
    if (path.startsWith("/api/symbols/TESTUSD_l/settings")) {
      if (init?.method === "PATCH") return fullSettings;
      return fullSettings;
    }
    if (init?.method === "POST") {
      return { id: 2, symbol: "TESTUSD_l", is_whitelist: true };
    }
    if (init?.method === "DELETE") return undefined;
    throw new Error(`unexpected apiFetch ${path}`);
  });
  apiFetchPage.mockResolvedValue({ items: [auditRow], total: 1 });
}

function renderSettings() {
  return render(
    <I18nProvider>
      <MemoryRouter>
        <Settings />
      </MemoryRouter>
    </I18nProvider>,
  );
}

describe("Settings inventory/audit", () => {
  it("loads inventory and audit and saves all settings", async () => {
    client();
    renderSettings();

    expect(await screen.findByText(/حسابرسی تنظیمات/)).toBeTruthy();
    expect(screen.getByText(/تنظیمات نماد\/وایتلیست/)).toBeTruthy();
    expect(await screen.findByText(/settings_updated/)).toBeTruthy();

    await userEvent.click(screen.getByRole("button", { name: /ویرایش EURUSD/ }));
    expect(await screen.findByLabelText("نوع سفارش")).toBeTruthy();

    await userEvent.click(screen.getByRole("button", { name: /ذخیره/ }));
    await waitFor(() =>
      expect(apiFetch).toHaveBeenCalledWith(
        "/api/symbols/EURUSD/settings",
        expect.objectContaining({ method: "PATCH" }),
      ),
    );
    const call = apiFetch.mock.calls.find(
      ([path, init]) => path === "/api/symbols/EURUSD/settings" && init?.method === "PATCH",
    );
    expect(call).toBeTruthy();
    expect(JSON.parse(String(call?.[1]?.body))).toMatchObject({
      is_enabled: true,
      order_type: "market",
      weekdays: [1, 2, 3],
    });
  });

  it("adds and removes a whitelist symbol through the UI", async () => {
    client();
    renderSettings();

    await userEvent.type(screen.getByPlaceholderText(/نام نماد جدید/), "TESTUSD_l");
    await userEvent.click(screen.getByRole("button", { name: /افزودن به وایت لیست/ }));
    await waitFor(() =>
      expect(apiFetch).toHaveBeenCalledWith(
        "/api/symbols",
        expect.objectContaining({ method: "POST" }),
      ),
    );

    apiFetch.mockImplementation(async (path: string, init?: RequestInit) => {
      if (path === "/api/symbols" && !init?.method) {
        return [
          { id: 1, symbol: "EURUSD", is_whitelist: true },
          { id: 2, symbol: "TESTUSD_l", is_whitelist: true },
        ];
      }
      if (path === "/api/settings/inventory") return inventory;
      if (path.startsWith("/api/symbols/TESTUSD_l/settings")) return fullSettings;
      if (init?.method === "DELETE") return undefined;
      return undefined;
    });

    await userEvent.click(
      screen.getByRole("button", { name: /حذف TESTUSD_l/ }),
    );
    await waitFor(() =>
      expect(apiFetch).toHaveBeenCalledWith(
        "/api/symbols/TESTUSD_l",
        expect.objectContaining({ method: "DELETE" }),
      ),
    );
  });
});