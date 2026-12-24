import { useEffect, useState } from 'react';
import { NavLink, Outlet } from 'react-router-dom';
import {
  Bell,
  Bookmark,
  Bot,
  Briefcase,
  Building2,
  ClipboardCheck,
  FileText,
  Globe2,
  LayoutDashboard,
  Map,
  Menu,
  Moon,
  Settings,
  Sun,
  X,
} from 'lucide-react';
import { getDataMode } from '../services/api';

const NAV_ITEMS = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/jobs', label: 'Find Jobs', icon: Briefcase },
  { to: '/companies', label: 'Companies', icon: Building2 },
  { to: '/assistant', label: 'AI Career Assistant', icon: Bot },
  { to: '/resume', label: 'Resume Intelligence', icon: FileText },
  { to: '/applications', label: 'My Applications', icon: ClipboardCheck },
  { to: '/saved', label: 'Saved Jobs', icon: Bookmark },
  { to: '/roadmap', label: 'Career Roadmap', icon: Map },
  { to: '/notifications', label: 'Notifications', icon: Bell },
  { to: '/settings', label: 'Settings & Sources', icon: Settings },
];

export default function Layout() {
  const [open, setOpen] = useState(false);
  const [dark, setDark] = useState(() => localStorage.getItem('gji_theme') === 'dark');
  const mode = getDataMode();

  useEffect(() => {
    document.documentElement.classList.toggle('dark', dark);
    localStorage.setItem('gji_theme', dark ? 'dark' : 'light');
  }, [dark]);

  return (
    <div className="min-h-screen flex">
      {/* Mobile overlay */}
      {open && (
        <div
          className="fixed inset-0 z-30 bg-slate-900/40 lg:hidden"
          onClick={() => setOpen(false)}
        />
      )}

      {/* Sidebar */}
      <aside
        className={`fixed lg:sticky top-0 left-0 z-40 h-screen w-64 shrink-0 bg-white border-r border-slate-200/80 flex flex-col transition-transform duration-200 ${
          open ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'
        }`}
      >
        <div className="h-16 px-5 flex items-center justify-between border-b border-slate-100">
          <NavLink to="/" className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl gradient-brand flex items-center justify-center text-white shadow-sm">
              <Globe2 className="w-5 h-5" />
            </div>
            <div>
              <div className="font-bold text-slate-900 leading-tight">
                Global<span className="gradient-brand-text">JobIQ</span>
              </div>
              <div className="text-[10px] font-medium text-slate-500 tracking-wide uppercase">
                Fresher AI Intelligence
              </div>
            </div>
          </NavLink>
          <button
            className="lg:hidden p-1.5 rounded-lg hover:bg-slate-100"
            onClick={() => setOpen(false)}
            aria-label="Close navigation"
          >
            <X className="w-5 h-5 text-slate-600" />
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-1">
          {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === '/'}
              onClick={() => setOpen(false)}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium transition-colors ${
                  isActive
                    ? 'gradient-brand text-white shadow-sm'
                    : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
                }`
              }
            >
              <Icon className="w-4 h-4 shrink-0" />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="p-4 border-t border-slate-100 space-y-2.5">
          <button
            onClick={() => setDark((d) => !d)}
            className="w-full px-3 py-2 rounded-xl bg-slate-50 border border-slate-200/80 text-xs font-semibold text-slate-700 hover:bg-slate-100 inline-flex items-center justify-center gap-2 transition-colors"
            aria-label="Toggle color theme"
          >
            {dark ? <Sun className="w-3.5 h-3.5 text-amber-500" /> : <Moon className="w-3.5 h-3.5 text-indigo-500" />}
            {dark ? 'Switch to Light Mode' : 'Switch to Dark Mode'}
          </button>
          <div className="rounded-xl bg-slate-50 border border-slate-200/70 p-3 text-xs">
            <div className="flex items-center gap-1.5 font-semibold text-slate-700">
              <span className="w-2 h-2 rounded-full bg-emerald-500" />
              {mode === 'backend' ? 'FastAPI Backend Live' : 'Live Public Job Feeds'}
            </div>
            <p className="text-slate-500 mt-1 leading-relaxed">
              Strict fresher-only • Verified public sources.
            </p>
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 min-w-0 flex flex-col">
        <header className="lg:hidden sticky top-0 z-20 h-14 bg-white/90 backdrop-blur border-b border-slate-200 px-4 flex items-center justify-between">
          <button
            className="p-2 -ml-2 rounded-lg hover:bg-slate-100"
            onClick={() => setOpen(true)}
            aria-label="Open navigation"
          >
            <Menu className="w-5 h-5 text-slate-700" />
          </button>
          <span className="font-bold text-sm">
            Global<span className="gradient-brand-text">JobIQ</span>
          </span>
          <div className="w-8" />
        </header>

        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-7xl w-full mx-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
