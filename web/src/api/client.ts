const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "/api";
const TOKEN_KEY = "smart_trade_token";

/** Accept both "/orders" and "/api/orders" callers (pages historically used the latter). */
function buildUrl(path: string): string {
  if (API_BASE === "/api" && path.startsWith("/api/")) return path;
  return `${API_BASE}${path}`;
}

export class ApiError extends Error {
  readonly status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string | null): void {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_KEY);
  }
}

async function request(path: string, init: RequestInit = {}): Promise<Response> {
  const token = getToken();
  const headers = new Headers(init.headers);
  if (init.body !== undefined && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (token) headers.set("Authorization", `Bearer ${token}`);

  const response = await fetch(buildUrl(path), {
    ...init,
    headers,
    credentials: "include",
  });

  if (response.status === 401) {
    setToken(null);
    throw new ApiError("unauthorized", 401);
  }
  if (!response.ok) {
    let detail = response.statusText;
    try {
      const payload = (await response.json()) as { detail?: string };
      if (payload.detail) detail = payload.detail;
    } catch {
      // keep statusText
    }
    throw new ApiError(detail, response.status);
  }
  return response;
}

export async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const response = await request(path, init);
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

export type ApiPage<T> = { items: T; total: number };

export async function apiFetchPage<T>(
  path: string,
  init: RequestInit = {},
): Promise<ApiPage<T>> {
  const response = await request(path, init);
  if (response.status === 204) return { items: [] as T, total: 0 };
  const payload = (await response.json()) as T;
  const totalHeader = response.headers.get("X-Total-Count");
  const total = totalHeader
    ? Number(totalHeader)
    : Array.isArray(payload)
      ? payload.length
      : 0;
  return { items: payload, total };
}