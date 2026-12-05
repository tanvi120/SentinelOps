import { useState } from "react";
import { NavLink, Outlet } from "react-router-dom";
import { Activity, LayoutDashboard, LogOut, Menu, Server, Siren, X } from "lucide-react";
import { useAuth } from "../auth/AuthContext";
import { API_BASE_URL } from "../api/client";
import { Badge, cx } from "../components/ui";

const nav = [
  { to: "/", label: "Overview", icon: LayoutDashboard, end: true },
  { to: "/applications", label: "Applications", icon: Server },
  { to: "/incidents", label: "Incidents", icon: Siren },
];

export default function AppLayout() {
  const { role, logout } = useAuth();
  const [open, setOpen] = useState(false);

  const sidebar = (
    <div className="flex h-full flex-col bg-ink-900">
      <div className="flex items-center gap-2.5 px-5 py-5">
        <div className="flex h-8 w-8 items-center justify-center rounded-md bg-brand-600/20 text-brand-400">
          <Activity className="h-5 w-5" />
        </div>
        <div>
          <div className="text-base font-semibold leading-tight text-white">SentinelOps</div>
          <div className="text-[10px] uppercase tracking-wider text-slate-500">AI On-Call Engineer</div>
        </div>
      </div>
      <nav className="flex-1 space-y-1 px-3">
        {nav.map(({ to, label, icon: Icon, end }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            onClick={() => setOpen(false)}
            className={({ isActive }) =>
              cx(
                "flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium transition-colors",
                isActive ? "bg-ink-700 text-white" : "text-slate-400 hover:bg-ink-800 hover:text-slate-200",
              )
            }
          >
            <Icon className="h-4 w-4" />
            {label}
          </NavLink>
        ))}
      </nav>
      <div className="border-t border-ink-700 p-4 text-xs text-slate-500">
        <p className="mb-3 font-medium text-slate-400">Detect. Diagnose. Repair. Verify.</p>
        <div className="mb-3 flex items-center justify-between">
          <span>Role</span>
          <Badge tone={role === "ADMIN" ? "violet" : role === "OPERATOR" ? "blue" : "slate"}>{role}</Badge>
        </div>
        <p className="mb-3 truncate font-mono" title={API_BASE_URL}>
          {API_BASE_URL.replace(/^https?:\/\//, "")}
        </p>
        <button
          onClick={() => logout()}
          className="flex w-full items-center justify-center gap-2 rounded-md border border-ink-600 px-3 py-2 text-sm text-slate-300 hover:bg-ink-700"
        >
          <LogOut className="h-4 w-4" /> Log out
        </button>
      </div>
    </div>
  );

  return (
    <div className="flex h-full">
      <aside className="hidden w-60 shrink-0 border-r border-ink-700 lg:block">{sidebar}</aside>
      {open && (
        <div className="fixed inset-0 z-40 flex lg:hidden">
          <div className="w-64 border-r border-ink-700">{sidebar}</div>
          <button className="flex-1 bg-black/60" aria-label="Close menu" onClick={() => setOpen(false)} />
        </div>
      )}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center gap-3 border-b border-ink-700 bg-ink-900 px-4 py-3 lg:hidden">
          <button onClick={() => setOpen(!open)} aria-label="Menu" className="rounded p-1 text-slate-300">
            {open ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
          <span className="font-semibold text-white">SentinelOps</span>
        </header>
        <main className="flex-1 overflow-y-auto p-4 sm:p-6">
          <div className="mx-auto max-w-7xl">
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  );
}
