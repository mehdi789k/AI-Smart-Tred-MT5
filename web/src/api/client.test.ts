import { beforeEach, describe, expect, it, vi } from "vitest";

import { apiFetch } from "./client";

function jsonResponse(body: unknown): Response {
  return {
    ok: true,
    status: 200,
    json: async () => body,
  } as unknown as Response;
}

describe("apiFetch URL building", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(jsonResponse({})));
  });

  it("keeps a full /api path from double-prefixing", async () => {
    await apiFetch("/api/orders");
    expect(fetch).toHaveBeenCalledWith("/api/orders", expect.anything());
  });

  it("prefixes a root-relative path with /api", async () => {
    await apiFetch("/orders");
    expect(fetch).toHaveBeenCalledWith("/api/orders", expect.anything());
  });

  it("prefixes auth paths with /api", async () => {
    await apiFetch("/auth/login", { method: "POST", body: "{}" });
    expect(fetch).toHaveBeenCalledWith("/api/auth/login", expect.anything());
  });
});