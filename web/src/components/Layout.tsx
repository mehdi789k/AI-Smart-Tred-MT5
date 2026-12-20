import { NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { useI18n } from "../i18n";

const links = [
  { to: "/overview", key: "nav.overview" },
  { to: "/strategies", key: "nav.strategies" },
  { to: "/optimization", key: "nav.optimization" },
  { to: "/models", key: "nav.models" },
  { to: "/risk", key: "nav.risk" },
  { to: "/logs", key: "nav.logs" },
  { to: "/backups", key: "nav.backups" },
  { to: "/live", key: "nav.live" },
  { to: "/live-dashboard", key: "nav.live_dashboard" },
  { to: "/scoring", key: "nav.scoring" },
  { to: "/settings", key: "nav.settings" },
];

export function Layout() {
  const { user, logout } = useAuth();
  const { t, locale, setLocale } = useI18n();

  return (
    <div className="flex min-h-screen">
      <aside className="hidden w-60 shrink-0 flex-col gap-4 border-e border-slate-800 bg-slate-900/60 p-5 md:flex">
        <div className="text-lg font-semibold">AI Smart Trade</div>
        <nav className="flex flex-col gap-1">
          {links.map((link) => (
            <NavLink
              key={link.to}
              to={link.to}
              className={({ isActive }) =>
                `rounded-lg px-3 py-2 text-sm ${
                  isActive
                    ? "bg-sky-500/15 text-sky-200"
                    : "text-slate-300 hover:bg-slate-800"
                }`
              }
            >
              {t(link.key)}
            </NavLink>
          ))}
        </nav>
      </aside>
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center justify-between border-b border-slate-800 px-6 py-4">
                  <div className="text-sm text-slate-400 md:hidden">{t("layout.menu")}</div>
                  <div className="flex items-center gap-3 text-sm">
                    <label className="flex items-center gap-1 text-slate-400">
                      <span className="sr-only">{t("settings.language")}</span>
                      <select
                        value={locale}
                        onChange={(event) => setLocale(event.target.value as "fa" | "en")}
                        className="rounded-md border border-slate-700 bg-slate-900 px-2 py-1"
                      >
                        <option value="fa">فارسی</option>
                        <option value="en">English</option>
                      </select>
                    </label>
                    <span className="text-slate-300">
                      {user?.username} <span className="text-slate-500">({user?.role})</span>
                    </span>
                    <button
                      type="button"
                      onClick={logout}
                      className="rounded-md border border-slate-700 px-3 py-1 text-slate-300"
                    >
                      {t("layout.logout")}
                    </button>
                  </div>
                </header>
        <main className="flex-1 p-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
}