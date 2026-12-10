import { useEffect, useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { Building2, History, LayoutDashboard, LogOut, Menu, Moon, Sun, UserCircle, Users, X, Settings2 } from "lucide-react";
import { useAuth } from "../contexts/AuthContext";
import { Badge } from "../components/ui";
import { ErrorBoundary } from "../components/ErrorBoundary";

const THEME_KEY = "nexora.theme";
function useTheme() {
  const [dark, setDark] = useState(() => localStorage.getItem(THEME_KEY) === "dark");
  useEffect(() => {
    document.documentElement.dataset.theme = dark ? "dark" : "light";
    localStorage.setItem(THEME_KEY, dark ? "dark" : "light");
  }, [dark]);
  return [dark, () => setDark((d) => !d)] as const;
}

export function AppLayout() {
  const { user, can, logout } = useAuth();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const [dark, toggleTheme] = useTheme();
  if (!user) return null;
  const isPlatform = user.role === "super_admin";

  // Navigation is derived from what the SERVER says this user may do.
  const items = [
    { to: "/", label: "Dashboard", icon: LayoutDashboard, show: true, end: true },
    { to: "/platform/companies", label: "Companies", icon: Building2, show: isPlatform },
    { to: "/users", label: "Users", icon: Users, show: can("users.view") },
    { to: "/company", label: "Company settings", icon: Settings2, show: can("company.view") },
    { to: "/audit", label: "Audit log", icon: History, show: can("audit.view") },
    { to: "/profile", label: "My account", icon: UserCircle, show: true },
  ].filter((i) => i.show);

  const nav = (
    <nav aria-label="Main" className="flex-1 space-y-0.5 px-3">
      {items.map(({ to, label, icon: Icon, end }) => (
        <NavLink key={to} to={to} end={end} onClick={() => setOpen(false)}
          className={({ isActive }) => `flex items-center gap-3 rounded px-3 py-2 text-sm transition-colors ${isActive ? "bg-white/10 font-medium text-white" : "text-nav-text hover:bg-white/5 hover:text-white"}`}>
          <Icon className="h-4 w-4" aria-hidden />{label}
        </NavLink>
      ))}
    </nav>
  );

  const sidebar = (
    <div className="flex h-full flex-col bg-nav py-5">
      <div className="mb-6 flex items-center gap-2.5 px-6 text-white"><img src="/favicon.svg" alt="" className="h-6 w-6" /><span className="font-semibold tracking-tight">NEXORA</span></div>
      <div className="mb-5 px-6">
        <p className="truncate text-sm font-medium text-white">{user.company?.name ?? "Platform administration"}</p>
        <p className="mt-0.5 text-xs text-nav-text">{user.role_display}</p>
      </div>
      {nav}
      <div className="mt-4 space-y-0.5 border-t border-white/10 px-3 pt-3">
        <button onClick={toggleTheme} className="flex w-full items-center gap-3 rounded px-3 py-2 text-sm text-nav-text hover:bg-white/5 hover:text-white">
          {dark ? <Sun className="h-4 w-4" aria-hidden /> : <Moon className="h-4 w-4" aria-hidden />}{dark ? "Light mode" : "Dark mode"}
        </button>
        <button onClick={async () => { await logout(); navigate("/login"); }} className="flex w-full items-center gap-3 rounded px-3 py-2 text-sm text-nav-text hover:bg-white/5 hover:text-white">
          <LogOut className="h-4 w-4" aria-hidden />Sign out
        </button>
      </div>
    </div>
  );

  return (
    <div className="flex h-full">
      <aside className="hidden w-64 shrink-0 lg:block">{sidebar}</aside>
      {open && (
        <div className="fixed inset-0 z-30 lg:hidden">
          <div className="absolute inset-0 bg-ink/50" onClick={() => setOpen(false)} />
          <div className="relative h-full w-64"><button aria-label="Close menu" onClick={() => setOpen(false)} className="absolute right-3 top-4 z-10 text-white"><X className="h-5 w-5" /></button>{sidebar}</div>
        </div>
      )}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center justify-between border-b border-line bg-surface px-4 py-3 lg:px-8">
          <button aria-label="Open menu" className="lg:hidden" onClick={() => setOpen(true)}><Menu className="h-5 w-5" /></button>
          <div className="hidden text-sm text-muted lg:block">{user.company ? `${user.company.currency} · ${user.company.timezone}` : "All companies"}</div>
          <div className="flex items-center gap-3"><Badge tone={isPlatform ? "signal" : "accent"}>{user.role_display}</Badge><span className="hidden text-sm sm:inline">{user.full_name}</span></div>
        </header>
        <main className="flex-1 overflow-auto px-4 py-6 lg:px-8"><div className="mx-auto max-w-6xl"><ErrorBoundary><Outlet /></ErrorBoundary></div></main>
      </div>
    </div>
  );
}
