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

  const markAll = () => setItems(markAllNotificationsRead());

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Notifications</h1>
          <p className="text-sm text-slate-600 mt-0.5">
            Activity alerts and application status updates.
          </p>
        </div>
        {items.length > 0 && (
          <button
            onClick={markAll}
            className="px-3.5 py-2 rounded-xl bg-white border border-slate-200 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            Mark all read
          </button>
        )}
      </div>

      {items.length === 0 ? (
        <div className="glass-card rounded-2xl p-10 text-center text-slate-500 text-sm">
          <Bell className="w-6 h-6 mx-auto mb-2 text-slate-400" />
          No notifications yet. Updates appear when you track or update job applications.
        </div>
      ) : (
        <div className="space-y-2.5">
          {items.map((n) => (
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

  useEffect(() => {
    fetchSources().then(setSources);
  }, []);

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Sources & Settings</h1>
        <p className="text-sm text-slate-600 mt-0.5">
          Transparent status of integrated permitted job sources. No restricted portals are scraped or bypassed.
        </p>
      </div>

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
