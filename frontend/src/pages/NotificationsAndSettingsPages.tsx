import { useEffect, useState } from 'react';
import { Bell, CheckCircle2, Database } from 'lucide-react';
import {
  fetchSources,
  getNotifications,
  markAllNotificationsRead,
} from '../services/api';
import type { AppNotification } from '../services/api';
import type { SourceConnector } from '../types';

export function NotificationsPage() {
  const [items, setItems] = useState<AppNotification[]>(getNotifications());
  const [filter, setFilter] = useState<'unread' | 'all' | 'read'>('unread');
  const [newIndiaJobs, setNewIndiaJobs] = useState<{ id: string; title: string; company: string; location: string; salary_display?: string | null }[]>([]);

  useEffect(() => {
    const apiBase = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/$/, '') || '';
    if (!apiBase) return;
    fetch(`${apiBase}/jobs?country=India&max_age_days=1&page_size=12&sort=recent`)
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => {
        if (d?.items) setNewIndiaJobs(d.items);
      })
      .catch(() => null);
  }, []);

  const markAll = () => setItems(markAllNotificationsRead());
  const filtered = items.filter((n) => (filter === 'all' ? true : filter === 'unread' ? !n.is_read : n.is_read));
  const unreadCount = items.filter((n) => !n.is_read).length;

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Notifications & Job Alerts</h1>
          <p className="text-sm text-slate-600 mt-0.5">
            {unreadCount} unread activity alert(s) • {newIndiaJobs.length} India fresher job(s) discovered in the last 24 hours.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <div className="flex bg-white border border-slate-200 rounded-xl p-1 text-xs">
            {(['unread', 'all', 'read'] as const).map((tab) => (
              <button
                key={tab}
                onClick={() => setFilter(tab)}
                className={`px-3 py-1 rounded-lg font-semibold capitalize ${filter === tab ? 'gradient-brand text-white' : 'text-slate-600'}`}
              >
                {tab}
              </button>
            ))}
          </div>
          {unreadCount > 0 && (
            <button
              onClick={markAll}
              className="px-3.5 py-2 rounded-xl bg-white border border-slate-200 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              Mark all read
            </button>
          )}
        </div>
      </div>

      {newIndiaJobs.length > 0 && (
        <div className="glass-card rounded-2xl p-5 space-y-3 border-emerald-200">
          <h2 className="font-semibold text-slate-900 text-sm">Newly Discovered India Fresher Jobs (Last 24 Hours)</h2>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
            {newIndiaJobs.map((j) => (
              <a
                key={j.id}
                href={`/jobs/${encodeURIComponent(j.id)}`}
                className="p-3 rounded-xl bg-slate-50 border border-slate-200 hover:border-blue-300 transition-colors text-xs space-y-0.5"
              >
                <div className="font-semibold text-slate-900">{j.title}</div>
                <div className="text-slate-600">
                  {j.company} • {j.location}
                  {j.salary_display ? <span className="text-emerald-700 font-semibold"> • {j.salary_display}</span> : ''}
                </div>
              </a>
            ))}
          </div>
        </div>
      )}

      {filtered.length === 0 ? (
        <div className="glass-card rounded-2xl p-10 text-center text-slate-500 text-sm">
          <Bell className="w-6 h-6 mx-auto mb-2 text-slate-400" />
          {filter === 'unread' ? 'All caught up! No unread activity notifications.' : 'No notifications in this view yet.'}
        </div>
      ) : (
        <div className="space-y-2.5">
          {filtered.map((n) => (
            <div
              key={n.id}
              className={`glass-card rounded-2xl p-4 flex items-start justify-between gap-3 ${!n.is_read ? 'border-blue-300 bg-blue-50/30' : ''}`}
            >
              <div>
                <div className="font-semibold text-sm text-slate-900">{n.title}</div>
                <div className="text-xs text-slate-600 mt-0.5">{n.message}</div>
              </div>
              <span className="text-[11px] text-slate-400 shrink-0">
                {new Date(n.created_at).toLocaleDateString()}
              </span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export function SettingsPage() {
  const [sources, setSources] = useState<SourceConnector[]>([]);
  const [coverage, setCoverage] = useState<
    {
      name: string;
      status: string;
      active_fresher_jobs: number;
      expired_fresher_jobs: number;
      last_run_fetched: number;
      last_run_created: number;
      last_run_consolidated: number;
      last_run_summary?: string | null;
      last_successful_collection?: string | null;
    }[]
  >([]);

  const [portalMatrix, setPortalMatrix] = useState<
    {
      portal_name: string;
      source_url: string;
      access_method: string;
      robots_policy: string;
      http_status: number | null;
      status: string;
      error_details: string;
      next_permitted_action: string;
    }[]
  >([]);

  useEffect(() => {
    fetchSources().then(setSources);
    const apiBase = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/$/, '') || '';
    if (apiBase) {
      fetch(`${apiBase}/sources/coverage`)
        .then((r) => (r.ok ? r.json() : null))
        .then((d) => {
          if (d?.sources) setCoverage(d.sources);
        })
        .catch(() => null);
      fetch(`${apiBase}/sources/portal-matrix`)
        .then((r) => (r.ok ? r.json() : null))
        .then((d) => {
          if (d?.portals) setPortalMatrix(d.portals);
        })
        .catch(() => null);
    }
  }, []);

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Source Coverage & Settings</h1>
        <p className="text-sm text-slate-600 mt-0.5">
          Transparent fresher-only ingestion audit: fetched, accepted, consolidated, and rejected counts per source.
        </p>
      </div>

      {coverage.length > 0 && (
        <div className="glass-card rounded-2xl p-5 space-y-3 overflow-x-auto">
          <h2 className="font-semibold text-slate-900 text-sm">Live Source Coverage & Pre-Insertion Rejection Audit</h2>
          <table className="w-full text-xs text-left min-w-[640px]">
            <thead className="text-slate-500 border-b border-slate-200">
              <tr>
                <th className="py-2 pr-3">Source</th>
                <th className="py-2 pr-3">Status</th>
                <th className="py-2 pr-3">Active Fresher</th>
                <th className="py-2 pr-3">Expired</th>
                <th className="py-2 pr-3">Last Fetched</th>
                <th className="py-2 pr-3">Accepted</th>
                <th className="py-2 pr-3">Consolidated</th>
                <th className="py-2 pr-3">Last Success</th>
                <th className="py-2">Last Audit Summary</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {coverage.map((c) => (
                <tr key={c.name}>
                  <td className="py-2.5 pr-3 font-semibold text-slate-800">{c.name}</td>
                  <td className="py-2.5 pr-3">
                    <span className={`px-2 py-0.5 rounded-full text-[10px] font-semibold ${c.status === 'ACTIVE' ? 'bg-emerald-50 text-emerald-700' : 'bg-amber-50 text-amber-700'}`}>
                      {c.status}
                    </span>
                  </td>
                  <td className="py-2.5 pr-3 font-bold text-blue-700">{c.active_fresher_jobs}</td>
                  <td className="py-2.5 pr-3 text-slate-500">{c.expired_fresher_jobs}</td>
                  <td className="py-2.5 pr-3 text-slate-700">{c.last_run_fetched}</td>
                  <td className="py-2.5 pr-3 text-emerald-700 font-medium">{c.last_run_created}</td>
                  <td className="py-2.5 pr-3 text-slate-600">{c.last_run_consolidated}</td>
                  <td className="py-2.5 pr-3 text-slate-500 whitespace-nowrap">
                    {c.last_successful_collection ? new Date(c.last_successful_collection).toLocaleString() : '—'}
                  </td>
                  <td className="py-2.5 text-slate-500">{c.last_run_summary || '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {portalMatrix.length > 0 && (
        <div className="glass-card rounded-2xl p-5 space-y-3 overflow-x-auto">
          <div>
            <h2 className="font-semibold text-slate-900 text-sm">15 Target Indian Job Portals — Investigation Matrix</h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Truthful access status from live robots.txt and HTTP checks. Restricted portals are never bypassed.
            </p>
          </div>
          <table className="w-full text-xs text-left min-w-[720px]">
            <thead className="text-slate-500 border-b border-slate-200">
              <tr>
                <th className="py-2 pr-3">Portal</th>
                <th className="py-2 pr-3">Status</th>
                <th className="py-2 pr-3">Method</th>
                <th className="py-2 pr-3">Robots / HTTP</th>
                <th className="py-2 pr-3">Finding</th>
                <th className="py-2">Next Permitted Option</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {portalMatrix.map((p) => (
                <tr key={p.portal_name}>
                  <td className="py-2 pr-3 font-semibold text-slate-800">{p.portal_name}</td>
                  <td className="py-2 pr-3">
                    <span className={`px-2 py-0.5 rounded-full text-[10px] font-semibold ${p.status === 'RESTRICTED' ? 'bg-rose-50 text-rose-700' : 'bg-amber-50 text-amber-700'}`}>
                      {p.status}
                    </span>
                  </td>
                  <td className="py-2 pr-3 text-slate-600">{p.access_method}</td>
                  <td className="py-2 pr-3 text-slate-600">{p.robots_policy} / {p.http_status ?? '—'}</td>
                  <td className="py-2 pr-3 text-slate-500">{p.error_details}</td>
                  <td className="py-2 text-slate-600">{p.next_permitted_action}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <div className="glass-card rounded-2xl p-5 space-y-3">
        <h2 className="font-semibold text-slate-900 flex items-center gap-2">
          <Database className="w-4 h-4 text-blue-600" />
          Job Source Connector Registry
        </h2>
        <div className="divide-y divide-slate-100">
          {sources.map((s) => (
            <div key={s.name} className="py-3 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
              <div>
                <div className="font-semibold text-sm text-slate-900">{s.provider_name}</div>
                <div className="text-xs text-slate-500">
                  {s.supported_scope} • Method: {s.access_method}
                </div>
              </div>
              <div className="flex items-center gap-2">
                <span className="text-xs font-medium text-slate-600">{s.total_fetched} fetched</span>
                <span
                  className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-semibold ${
                    s.status === 'ACTIVE'
                      ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                      : 'bg-amber-50 text-amber-700 border border-amber-200'
                  }`}
                >
                  <CheckCircle2 className="w-3 h-3" />
                  {s.status}
                </span>
              </div>
            </div>
          ))}
        </div>
      </div>

      <div className="glass-card rounded-2xl p-5 text-xs text-slate-600 space-y-2">
        <h3 className="font-semibold text-slate-900 text-sm">Privacy & Data Transparency</h3>
        <p>• Resume upload is optional and stored privately; deleting it never affects job discovery.</p>
        <p>• Opening an external application link never automatically marks a job as applied.</p>
        <p>• Unverified listings are not automatically labeled fake, and AI-estimated salaries are never fabricated without comparable data.</p>
      </div>
    </div>
  );
}
