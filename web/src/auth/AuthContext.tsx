import {
  createContext,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";
import { apiFetch, getToken, setToken } from "../api/client";

export type User = { username: string; role: string };

type AuthResponse = { token: string; user: User };

type AuthContextValue = {
  user: User | null;
  status: "loading" | "authenticated" | "anonymous";
  login: (username: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
};

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [status, setStatus] = useState<"loading" | "authenticated" | "anonymous">(
    "loading",
  );

  useEffect(() => {
    const token = getToken();
    if (!token) {
      setStatus("anonymous");
      return;
    }
    let alive = true;
    apiFetch<User>("/auth/me")
      .then((me) => {
        if (!alive) return;
        setUser(me);
        setStatus("authenticated");
      })
      .catch(() => {
        if (!alive) return;
        setUser(null);
        setStatus("anonymous");
      });
    return () => {
      alive = false;
    };
  }, []);

  async function login(username: string, password: string): Promise<void> {
    const response = await apiFetch<AuthResponse>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    });
    setToken(response.token);
    setUser(response.user);
    setStatus("authenticated");
  }

  async function logout(): Promise<void> {
    const token = getToken();
    if (token) {
      try {
        await apiFetch("/api/auth/logout", { method: "POST" });
      } catch {
        // Local logout still wins when the server is unavailable or the token is stale.
      }
    }
    setToken(null);
    setUser(null);
    setStatus("anonymous");
  }

  return (
    <AuthContext.Provider value={{ user, status, login, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used within AuthProvider");
  return context;
}