import { NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";

const links = [
  { to: "/overview", label: "نمای کلی" },
  { to: "/strategies", label: "استراتژیها" },
  { to: "/optimization", label: "بهینه‌سازی" },
  { to: "/models", label: "مدلها" },
  { to: "/risk", label: "ریسک" },
  { to: "/logs", label: "لاگها" },
  { to: "/backups", label: "بکاپ" },
  { to: "/live", label: "گیت زنده" },
  { to: "/live-dashboard", label: "داشبورد زنده" },
  { to: "/scoring", label: "امتیاز" },
  { to: "/settings", label: "تنظیمات" },
];

export function Layout() {
  const { user, logout } = useAuth();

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
              {link.label}
            </NavLink>
          ))}
        </nav>
      </aside>
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center justify-between border-b border-slate-800 px-6 py-4">
          <div className="text-sm text-slate-400 md:hidden">منوی</div>
          <div className="flex items-center gap-3 text-sm">
            <span className="text-slate-300">
              {user?.username} <span className="text-slate-500">({user?.role})</span>
            </span>
            <button
              type="button"
              onClick={logout}
              className="rounded-md border border-slate-700 px-3 py-1 text-slate-300"
            >
              خروج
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