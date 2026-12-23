import { useEffect, useState } from 'react';
import { RefreshCw, Search, Sparkles } from 'lucide-react';
import JobCard from '../components/JobCard';
import { fetchJobs, getLocalSavedIds, loadLivePublicJobs, toggleLocalSavedJob } from '../services/api';
import type { Job } from '../types';

export default function JobsPage({ title = 'Discover Global Jobs', showNlHint = false }: { title?: string; showNlHint?: boolean }) {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [loading, setLoading] = useState(true);
  const [savedIds, setSavedIds] = useState<string[]>(getLocalSavedIds());

  const [q, setQ] = useState('');
  const [country, setCountry] = useState('');
  const [category, setCategory] = useState('');
  const [workMode, setWorkMode] = useState('');
  const [visaOnly, setVisaOnly] = useState(false);
  const [maxAgeDays, setMaxAgeDays] = useState(15);
  const [sort, setSort] = useState('recent');

  const runSearch = async () => {
    setLoading(true);
    try {
      const res = await fetchJobs({
        q,
        country,
        category,
        work_arrangement: workMode,
        visa_only: visaOnly,
        max_age_days: maxAgeDays,
        sort,
      });
      setJobs(res.items);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    runSearch();
  }, [workMode, visaOnly, maxAgeDays, sort, category]);

  const handleToggleSave = (id: string) => {
    toggleLocalSavedJob(id);
    setSavedIds(getLocalSavedIds());
  };

  const handleForceRefresh = async () => {
    setLoading(true);
    await loadLivePublicJobs(true);
    await runSearch();
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">{title}</h1>
          <p className="text-sm text-slate-600 mt-0.5">
            Resume-independent discovery across permitted global sources • Default window: last {maxAgeDays} days
          </p>
        </div>
        <button
          onClick={handleForceRefresh}
          className="px-3.5 py-2 rounded-xl bg-white border border-slate-200 text-slate-700 text-sm font-medium hover:bg-slate-50 inline-flex items-center gap-1.5 self-start"
        >
          <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          Sync Live Feeds
        </button>
      </div>

      {/* Filter Bar */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          runSearch();
        }}
        className="glass-card rounded-2xl p-4 space-y-3"
      >
        <div className="flex flex-col md:flex-row gap-3">
          <div className="relative flex-1">
            {showNlHint ? (
              <Sparkles className="w-4 h-4 text-violet-500 absolute left-3.5 top-1/2 -translate-y-1/2" />
            ) : (
              <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
            )}
            <input
              value={q}
              onChange={(e) => setQ(e.target.value)}
              placeholder={
                showNlHint
                  ? 'Try: "python", "marketing", "data engineer", or company name...'
                  : 'Search title, skill, keyword, or company...'
              }
              className="w-full pl-10 pr-4 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500/30 focus:border-blue-400"
            />
          </div>
          <input
            value={country}
            onChange={(e) => setCountry(e.target.value)}
            placeholder="Country / region (e.g. Germany)"
            className="md:w-52 px-3.5 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500/30"
          />
          <button
            type="submit"
            className="px-5 py-2.5 rounded-xl gradient-brand text-white text-sm font-semibold shadow-sm hover:opacity-95 transition-opacity"
          >
            Search
          </button>
        </div>

        <div className="flex flex-wrap items-center gap-2.5 text-xs">
          <select
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            className="px-3 py-1.5 rounded-lg border border-slate-200 bg-white text-slate-700"
          >
            <option value="">All Categories</option>
            <option value="Software Engineering">Software Engineering</option>
            <option value="Data & AI">Data & AI</option>
            <option value="Design">Design</option>
            <option value="Product & Project">Product & Project</option>
            <option value="Marketing">Marketing</option>
            <option value="Sales">Sales</option>
            <option value="Customer Support">Customer Support</option>
            <option value="Operations & Admin">Operations & Admin</option>
          </select>

          <select
            value={workMode}
            onChange={(e) => setWorkMode(e.target.value)}
            className="px-3 py-1.5 rounded-lg border border-slate-200 bg-white text-slate-700"
          >
            <option value="">Any Work Mode</option>
            <option value="REMOTE">Remote</option>
            <option value="HYBRID">Hybrid</option>
            <option value="ONSITE">On-site</option>
          </select>

          <select
            value={maxAgeDays}
            onChange={(e) => setMaxAgeDays(Number(e.target.value))}
            className="px-3 py-1.5 rounded-lg border border-slate-200 bg-white text-slate-700"
          >
            <option value={10}>Last 10 days</option>
            <option value={15}>Last 15 days (default)</option>
            <option value={20}>Last 20 days</option>
            <option value={30}>Last 30 days</option>
            <option value={365}>All active dates</option>
          </select>

          <select
            value={sort}
            onChange={(e) => setSort(e.target.value)}
            className="px-3 py-1.5 rounded-lg border border-slate-200 bg-white text-slate-700"
          >
            <option value="recent">Sort: Most Recent</option>
            <option value="match">Sort: Resume Skill Match</option>
          </select>

          <label className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-200 bg-white cursor-pointer">
            <input
              type="checkbox"
              checked={visaOnly}
              onChange={(e) => setVisaOnly(e.target.checked)}
              className="rounded text-blue-600"
            />
            Visa sponsorship stated
          </label>
        </div>
      </form>

      <div className="text-xs font-medium text-slate-500">
        Showing <span className="text-slate-900 font-semibold">{jobs.length}</span> active job(s)
      </div>

      {loading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="h-44 rounded-2xl bg-white/70 animate-pulse" />
          ))}
        </div>
      ) : jobs.length === 0 ? (
        <div className="glass-card rounded-2xl p-10 text-center">
          <p className="font-semibold text-slate-800">No jobs matched these filters</p>
          <p className="text-sm text-slate-500 mt-1">
            Try expanding the posting date window (e.g., Last 30 days) or clearing a filter.
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {jobs.map((job) => (
            <JobCard
              key={job.id}
              job={job}
              isSaved={savedIds.includes(job.id)}
              onToggleSave={handleToggleSave}
            />
          ))}
        </div>
      )}
    </div>
  );
}
