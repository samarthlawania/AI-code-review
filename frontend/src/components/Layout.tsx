import { NavLink, Outlet } from "react-router-dom";

const NAV_ITEMS = [
  { to: "/", label: "Dashboard", end: true },
  { to: "/repositories", label: "Repositories" },
  { to: "/reviews", label: "Review history" },
  { to: "/findings", label: "Findings" },
];

export function Layout() {
  return (
    <div className="flex min-h-screen">
      <aside className="hidden w-56 shrink-0 border-r border-slate-200 bg-white md:block">
        <div className="px-5 py-5 text-sm font-semibold tracking-tight text-slate-900">
          <span className="mr-2 rounded bg-indigo-600 px-1.5 py-0.5 font-mono text-xs text-white">
            CR
          </span>
          Code Review
        </div>
        <nav aria-label="Main" className="space-y-0.5 px-3">
          {NAV_ITEMS.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              className={({ isActive }) =>
                `block rounded-md px-3 py-2 text-sm font-medium ${
                  isActive
                    ? "bg-indigo-50 text-indigo-700"
                    : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                }`
              }
            >
              {item.label}
            </NavLink>
          ))}
        </nav>
      </aside>
      <div className="min-w-0 flex-1">
        <nav aria-label="Mobile" className="flex gap-4 border-b border-slate-200 bg-white px-4 py-3 text-sm md:hidden">
          {NAV_ITEMS.map((item) => (
            <NavLink key={item.to} to={item.to} end={item.end} className="font-medium text-slate-600">
              {item.label}
            </NavLink>
          ))}
        </nav>
        <main className="mx-auto max-w-7xl px-4 py-6 sm:px-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
