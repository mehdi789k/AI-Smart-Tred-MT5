import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { AuthProvider } from "./auth/AuthContext";
import { AppRoutes } from "./App";
import { setToken } from "./api/client";

const apiFetch = vi.hoisted(() =>
  vi.fn(async (path: string) => {
    if (path === "/auth/login") {
      return { token: "test-token", user: { username: "demo", role: "admin" } };
    }
    if (path === "/auth/me") return { username: "demo", role: "admin" };
    if (path === "/data/status") return { is_connected: true, last_sync: null, bars: 30 };
    if (path === "/meta") return { paper_only: true, strategies: 0 };
    return {};
  }),
);

vi.mock("./api/client", async (importOriginal) => {
  const actual = await importOriginal<typeof import("./api/client")>();
  return { ...actual, apiFetch };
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
  });

  it("renders overview with an existing token", async () => {
    setToken("existing-token");
    renderApp("/overview");
    expect(
      await screen.findByRole("heading", { name: "نمای کلی" }),
    ).toBeInTheDocument();
  });
});