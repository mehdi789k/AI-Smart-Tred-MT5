import { useState } from "react";
import { NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { useI18n } from "../i18n";

type NavItem = { to: string; key: string };
type NavGroup = { label: string; items: NavItem[] };

const tradeItems: NavItem[] = [
  { to: "/overview", key: "nav.overview" },
  { to: "/live-dashboard", key: "nav.live_dashboard" },
  { to: "/live", key: "nav.live" },
];

const researchItems: NavItem[] = [
  { to: "/strategies", key: "nav.strategies" },
  { to: "/optimization", key: "nav.optimization" },
  { to: "/models", key: "nav.models" },
  { to: "/scoring", key: "nav.scoring" },
];

const opsItems: NavItem[] = [
  { to: "/risk", key: "nav.risk" },
  { to: "/logs", key: "nav.logs" },
  { to: "/backups", key: "nav.backups" },
  { to: "/settings", key: "nav.settings" },
];

function NavSections({
  groups,
  onNavigate,
}: {
  groups: NavGroup[];
  onNavigate?: () => void;
}) {
  const { t } = useI18n();
  return (
    <nav className="flex flex-col gap-4">
      {groups.map((group) => (
        <div key={group.label} className="flex flex-col gap-1">
          <p className="px-3 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
            {group.label}
          </p>
          {group.items.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              onClick={onNavigate}
              className={({ isActive }) =>
                `rounded-lg px-3 py-2 text-sm ${
                  isActive
                    ? "bg-sky-500/15 text-sky-200"
                    : "text-slate-300 hover:bg-slate-800"
                }`
              }
            >
              {t(item.key)}
            </NavLink>
          ))}
        </div>
      ))}
    </nav>
  );
}

export function Layout() {
  const { user, logout } = useAuth();
  const { t, locale, setLocale } = useI18n();
  const [menuOpen, setMenuOpen] = useState(false);

  const groups: NavGroup[] = [
    { label: t("nav.trade"), items: tradeItems },
    { label: t("nav.research"), items: researchItems },
    { label: t("nav.ops"), items: opsItems },
  ];

  return (
    <div className="flex min-h-screen">
      <aside className="hidden w-60 shrink-0 flex-col gap-4 border-e border-slate-800 bg-slate-900/60 p-5 md:flex">
        <div className="text-lg font-semibold">AI Smart Trade</div>
        <NavSections groups={groups} />
      </aside>

      {menuOpen ? (
        <div className="fixed inset-0 z-40 md:hidden">
          <div
            className="absolute inset-0 bg-slate-950/70"
            onClick={() => setMenuOpen(false)}
          />
          <aside className="absolute inset-y-0 right-0 flex w-64 flex-col gap-4 border-e border-slate-800 bg-slate-900 p-4">
            <div className="flex items-center justify-between">
              <div className="text-lg font-semibold">AI Smart Trade</div>
              <button
                type="button"
                onClick={() => setMenuOpen(false)}
                aria-label={t("layout.close_menu")}
                className="rounded-md border border-slate-700 px-2 py-1 text-sm"
              >
                ×
              </button>
            </div>
            <NavSections groups={groups} onNavigate={() => setMenuOpen(false)} />
          </aside>
        </div>
      ) : null}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center justify-between gap-3 border-b border-slate-800 px-4 py-4 md:px-6">
          <button
            type="button"
            onClick={() => setMenuOpen(true)}
            aria-label={t("layout.menu")}
            className="rounded-md border border-slate-700 px-2 py-1 text-sm md:hidden"
          >
            ☰
          </button>
          <div className="flex-1" />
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
        <main className="flex-1 p-4 md:p-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
}