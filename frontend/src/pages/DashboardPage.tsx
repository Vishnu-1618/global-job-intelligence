import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Briefcase,
  Building2,
  Globe2,
  Plane,
  RefreshCw,
  ShieldCheck,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { fetchAnalytics, loadLivePublicJobs } from '../services/api';
import type { DashboardAnalytics } from '../types';

const COLORS = ['#2563eb', '#0891b2', '#7c3aed', '#0ea5e9', '#6366f1', '#14b8a6', '#8b5cf6', '#3b82f6'];

export default function DashboardPage() {
  const [data, setData] = useState<DashboardAnalytics | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);

  const load = async (force = false) => {
    try {
      if (force) {
        setRefreshing(true);
        await loadLivePublicJobs(true);
      }
      const res = await fetchAnalytics();
      setData(res);
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  };

  useEffect(() => {
    load(false);
  }, []);

  if (loading) {
    return (
      <div className="space-y-4">
        <div className="h-28 rounded-2xl bg-white/70 animate-pulse" />
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="h-24 rounded-2xl bg-white/70 animate-pulse" />
          ))}
        </div>
      </div>
    );
  }

  const t = data?.totals;

  const stats = [
    { label: 'Active Fresher Jobs', value: t?.active_jobs ?? 0, to: '/jobs?max_age_days=365', icon: Briefcase, color: 'from-blue-600 to-cyan-500' },
    { label: 'India-Based Jobs', value: t?.india_jobs ?? 0, to: '/jobs?country=India&max_age_days=365', icon: Globe2, color: 'from-orange-500 to-amber-500' },
    { label: 'Tamil Nadu Jobs', value: t?.tamil_nadu_jobs ?? 0, to: '/jobs?country=India&city=Tamil+Nadu&max_age_days=365', icon: Globe2, color: 'from-rose-500 to-orange-500' },
    { label: 'Stipend / Salary Disclosed', value: t?.jobs_with_salary ?? 0, to: '/jobs?salary_disclosed=true&max_age_days=365', icon: Plane, color: 'from-emerald-600 to-teal-500' },
    { label: 'Added Last 24 Hours', value: (t as { jobs_24h?: number } | undefined)?.jobs_24h ?? 0, to: '/jobs?max_age_days=1', icon: ShieldCheck, color: 'from-sky-600 to-blue-500' },
    { label: 'Internships', value: t?.internships ?? 0, to: '/jobs?tab=internships&max_age_days=365', icon: Briefcase, color: 'from-violet-600 to-purple-500' },
    { label: 'Full-Time & Apprentice', value: (t as { full_time_fresher_jobs?: number } | undefined)?.full_time_fresher_jobs ?? 0, to: '/jobs?tab=fulltime&max_age_days=365', icon: Building2, color: 'from-indigo-600 to-violet-500' },
    { label: 'Multi-Source Jobs', value: (t as { multi_source_jobs?: number } | undefined)?.multi_source_jobs ?? 0, to: '/jobs?max_age_days=365', icon: Building2, color: 'from-cyan-600 to-blue-600' },
  ];

  return (
    <div className="space-y-6">
      {/* Hero Banner */}
      <div className="rounded-3xl gradient-brand p-6 sm:p-8 text-white shadow-lg flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-white/15 text-xs font-medium backdrop-blur">
            Real-Time Global Job Intelligence • No Resume Required
          </span>
          <h1 className="text-2xl sm:text-3xl font-bold mt-3">
            Discover, verify & track global opportunities in one place
          </h1>
          <p className="text-white/85 text-sm mt-2 max-w-2xl">
            Every listing below is fetched live from legitimate public job APIs with preserved original links, evidence-based verification status, and zero fabricated statistics.
          </p>
        </div>
        <div className="flex flex-wrap gap-2.5 shrink-0">
          <Link
            to="/jobs"
            className="px-4 py-2.5 rounded-xl bg-white text-blue-700 font-semibold text-sm hover:bg-blue-50 transition-colors"
          >
            Explore Jobs
          </Link>
          <button
            onClick={() => load(true)}
            disabled={refreshing}
            className="px-4 py-2.5 rounded-xl bg-white/15 hover:bg-white/25 text-white font-medium text-sm inline-flex items-center gap-1.5 transition-colors disabled:opacity-60"
          >
            <RefreshCw className={`w-4 h-4 ${refreshing ? 'animate-spin' : ''}`} />
            {refreshing ? 'Syncing...' : 'Refresh Sources'}
          </button>
        </div>
      </div>

      {/* Clickable KPI Grid */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {stats.map(({ label, value, to, icon: Icon, color }) => (
          <Link
            key={label}
            to={to}
            className="glass-card rounded-2xl p-4 flex items-center gap-3.5 hover:shadow-md hover:border-blue-300 transition-all"
          >
            <div className={`w-11 h-11 rounded-xl bg-gradient-to-br ${color} text-white flex items-center justify-center shrink-0`}>
              <Icon className="w-5 h-5" />
            </div>
            <div>
              <div className="text-2xl font-bold text-slate-900">{value}</div>
              <div className="text-xs text-slate-500 font-medium">{label}</div>
            </div>
          </Link>
        ))}
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="glass-card rounded-2xl p-5">
          <h2 className="font-semibold text-slate-900 mb-4">Jobs by Country / Region</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data?.by_country || []} margin={{ left: -12, right: 8 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} allowDecimals={false} />
                <Tooltip />
                <Bar dataKey="count" radius={[8, 8, 0, 0]} fill="#2563eb" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="glass-card rounded-2xl p-5">
          <h2 className="font-semibold text-slate-900 mb-4">Jobs by Category</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={data?.by_category || []}
                  dataKey="count"
                  nameKey="name"
                  innerRadius={52}
                  outerRadius={88}
                  paddingAngle={3}
                >
                  {(data?.by_category || []).map((_, idx) => (
                    <Cell key={idx} fill={COLORS[idx % COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          </div>
          <div className="flex flex-wrap gap-2 mt-2">
            {(data?.by_category || []).map((c, idx) => (
              <span key={c.name} className="inline-flex items-center gap-1.5 text-[11px] text-slate-600">
                <span className="w-2.5 h-2.5 rounded-full" style={{ background: COLORS[idx % COLORS.length] }} />
                {c.name} ({c.count})
              </span>
            ))}
          </div>
        </div>

        <div className="glass-card rounded-2xl p-5">
          <h2 className="font-semibold text-slate-900 mb-4">Distribution by Source</h2>
          <div className="space-y-3">
            {(data?.by_source || []).map((s) => {
              const pct = t?.total_source_records ? Math.round((s.count / t.total_source_records) * 100) : 0;
              return (
                <div key={s.name}>
                  <div className="flex justify-between text-xs font-medium text-slate-700 mb-1">
                    <span>{s.name}</span>
                    <span>{s.count} ({pct}%)</span>
                  </div>
                  <div className="h-2 rounded-full bg-slate-100 overflow-hidden">
                    <div className="h-full gradient-brand rounded-full" style={{ width: `${pct}%` }} />
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        <div className="glass-card rounded-2xl p-5">
          <h2 className="font-semibold text-slate-900 mb-4">Jobs by Experience Level</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data?.by_experience || []} margin={{ left: -12, right: 8 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="name" tick={{ fontSize: 10 }} />
                <YAxis tick={{ fontSize: 11 }} allowDecimals={false} />
                <Tooltip />
                <Bar dataKey="count" radius={[8, 8, 0, 0]} fill="#7c3aed" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="glass-card rounded-2xl p-5">
          <h2 className="font-semibold text-slate-900 mb-4">Verification Status Breakdown</h2>
          <div className="space-y-3">
            {(data?.by_verification || []).map((v) => (
              <div key={v.name} className="flex items-center justify-between text-sm py-2 border-b border-slate-100 last:border-0">
                <span className="font-medium text-slate-700">{v.name.replace('_', ' ')}</span>
                <span className="px-2.5 py-0.5 rounded-full bg-blue-50 text-blue-700 text-xs font-semibold">{v.count}</span>
              </div>
            ))}
          </div>
          <p className="text-[11px] text-slate-500 mt-3">
            Note: Listings are marked <strong>Partially Verified</strong> until directly cross-checked against official company career pages.
          </p>
        </div>
      </div>
    </div>
  );
}
