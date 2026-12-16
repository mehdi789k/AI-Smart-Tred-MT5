import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { AuthProvider, useAuth } from "./AuthContext";
import { apiFetch, getToken, setToken } from "../api/client";

vi.mock("../api/client", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../api/client")>();
  return { ...actual, apiFetch: vi.fn() };
});

const mockedApiFetch = vi.mocked(apiFetch);

function Probe() {
  const { user, status, login, logout } = useAuth();
  return (
    <>
      <span data-testid="status">{status}</span>
      <span data-testid="user">{user?.username ?? "none"}</span>
      <button
        onClick={() => {
          void login("demo", "correct horse");
        }}
      >
        login
      </button>
      <button
        onClick={() => {
          void logout();
        }}
      >
        logout
      </button>
    </>
  );
}

function renderAuth() {
  return render(
    <AuthProvider>
      <Probe />
    </AuthProvider>,
  );
}

describe("AuthProvider", () => {
  beforeEach(() => {
    localStorage.clear();
    mockedApiFetch.mockReset();
  });

  it("logs in and stores the token", async () => {
    mockedApiFetch.mockResolvedValue({
      token: "test-token",
      user: { username: "demo", role: "admin" },
    });

    renderAuth();
    await userEvent.click(screen.getByRole("button", { name: "login" }));

    await waitFor(() => expect(screen.getByTestId("user")).toHaveTextContent("demo"));
    expect(getToken()).toBe("test-token");
    expect(mockedApiFetch).toHaveBeenCalledWith(
      "/auth/login",
      expect.objectContaining({ method: "POST" }),
    );
  });

  it("calls the server logout and clears the local session", async () => {
    setToken("stale-token");
    mockedApiFetch.mockImplementation(async (path: string) => {
      if (path === "/auth/me") return { username: "demo", role: "admin" };
      return undefined;
    });

    renderAuth();
    await waitFor(() =>
      expect(screen.getByTestId("status")).toHaveTextContent("authenticated"),
    );

    await userEvent.click(screen.getByRole("button", { name: "logout" }));

    await waitFor(() =>
      expect(screen.getByTestId("status")).toHaveTextContent("anonymous"),
    );
    expect(getToken()).toBeNull();
    expect(mockedApiFetch).toHaveBeenCalledWith(
      "/api/auth/logout",
      expect.objectContaining({ method: "POST" }),
    );
  });

  it("falls back to anonymous when the stored token is rejected", async () => {
    setToken("expired-token");
    mockedApiFetch.mockImplementation(async (path: string) => {
      if (path === "/auth/me") {
        setToken(null);
        throw new Error("unauthorized");
      }
      throw new Error("unexpected");
    });

    renderAuth();

    await waitFor(() =>
      expect(screen.getByTestId("status")).toHaveTextContent("anonymous"),
    );
    expect(getToken()).toBeNull();
  });
});