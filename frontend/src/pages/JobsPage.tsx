import { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Globe2, RefreshCw, Search, Sparkles } from 'lucide-react';
import { GLOBAL_COUNTRIES, STANDARD_CATEGORIES } from '../components/GlobalConstants';
import JobCard from '../components/JobCard';
import { fetchJobs, getLocalSavedIds, loadLivePublicJobs, toggleLocalSavedJob } from '../services/api';
import type { Job } from '../types';

export default function JobsPage({ title = 'Discover Global Jobs', showNlHint = false }: { title?: string; showNlHint?: boolean }) {
  const [searchParams] = useSearchParams();
  const [jobs, setJobs] = useState<Job[]>([]);
  const [totalJobs, setTotalJobs] = useState(0);
  const [page, setPage] = useState(1);
  const pageSize = 24;
  const [loading, setLoading] = useState(true);
  const [savedIds, setSavedIds] = useState<string[]>(getLocalSavedIds());

  const [q, setQ] = useState(searchParams.get('q') || '');
  const [country, setCountry] = useState(searchParams.get('country') || '');
  const [city, setCity] = useState(searchParams.get('city') || '');
  const [category, setCategory] = useState(searchParams.get('category') || '');
  const [workMode, setWorkMode] = useState(searchParams.get('work_arrangement') || '');
  const [expLevel, setExpLevel] = useState(searchParams.get('experience_level') || '');
  const [verification, setVerification] = useState(searchParams.get('verification_status') || '');
  const [fresherOnly, setFresherOnly] = useState(searchParams.get('fresher_only') === 'true');
  const [salaryOnly, setSalaryOnly] = useState(searchParams.get('salary_disclosed') === 'true');
  const [visaOnly, setVisaOnly] = useState(searchParams.get('visa_only') === 'true');
  const [maxAgeDays, setMaxAgeDays] = useState(Number(searchParams.get('max_age_days')) || 15);
  const [sort, setSort] = useState(searchParams.get('sort') || 'fresher_first');

  const runSearch = async (targetPage = page) => {
    setLoading(true);
    try {
      const res = await fetchJobs({
        q,
        country,
        city,
        category,
        work_arrangement: workMode,
        experience_level: expLevel,
        verification_status: verification,
        fresher_only: fresherOnly,
        salary_disclosed: salaryOnly,
        visa_only: visaOnly,
        max_age_days: maxAgeDays,
        sort,
        page: targetPage,
        page_size: pageSize,
      });
      setJobs(res.items);
      setTotalJobs(res.total);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    setPage(1);
    runSearch(1);
  }, [country, city, workMode, expLevel, verification, fresherOnly, salaryOnly, visaOnly, maxAgeDays, sort, category]);

  useEffect(() => {
    runSearch(page);
  }, [page]);

  const handleToggleSave = (id: string) => {
    toggleLocalSavedJob(id);
    setSavedIds(getLocalSavedIds());
  };

  const handleForceRefresh = async () => {
    setLoading(true);
    await loadLivePublicJobs(true);
    await runSearch();
  };

  const clearFilters = () => {
    setQ('');
    setCountry('');
    setCity('');
    setCategory('');
    setWorkMode('');
    setExpLevel('');
    setVerification('');
    setFresherOnly(false);
    setSalaryOnly(false);
    setVisaOnly(false);
    setMaxAgeDays(365);
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">{title}</h1>
          <p className="text-sm text-slate-600 mt-0.5">
            Resume-independent discovery across permitted global sources •{' '}
            {maxAgeDays === 365 ? 'Showing all active dates' : `Showing last ${maxAgeDays} days`}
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
                  ? 'Search by role, skill, company, or keyword (e.g., Python, React, Marketing)...'
                  : 'Search title, skill, keyword, or company...'
              }
              className="w-full pl-10 pr-4 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500/30 focus:border-blue-400"
            />
          </div>

          <div className="relative md:w-60">
            <Globe2 className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
            <select
              value={country}
              onChange={(e) => setCountry(e.target.value)}
              aria-label="Filter by country"
              className="w-full pl-9 pr-3 py-2.5 rounded-xl border border-slate-200 bg-white text-sm text-slate-700 focus:outline-none focus:ring-2 focus:ring-blue-500/30"
            >
              {GLOBAL_COUNTRIES.map((c) => (
                <option key={c.label} value={c.value}>{c.label}</option>
              ))}
            </select>
          </div>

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
            aria-label="Filter by category"
            className="px-3 py-1.5 rounded-lg border border-slate-200 bg-white text-slate-700"
          >
            <option value="">All Categories</option>
            {STANDARD_CATEGORIES.map((cat) => (
              <option key={cat} value={cat}>{cat}</option>
            ))}
          </select>

          <select
            value={workMode}
            onChange={(e) => setWorkMode(e.target.value)}
            aria-label="Filter by work mode"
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
            aria-label="Filter by posting age"
            className="px-3 py-1.5 rounded-lg border border-slate-200 bg-white text-slate-700"
          >
            <option value={10}>Last 10 days</option>
            <option value={15}>Last 15 days (default)</option>
            <option value={20}>Last 20 days</option>
            <option value={30}>Last 30 days</option>
            <option value={365}>All active dates</option>
          </select>

          <select
            value={expLevel}
            onChange={(e) => setExpLevel(e.target.value)}
            aria-label="Filter by experience level"
            className="px-3 py-1.5 rounded-lg border border-slate-200 bg-white text-slate-700"
          >
            <option value="">All Experience Levels</option>
            <option value="FRESHER">Fresher / No Experience</option>
            <option value="INTERNSHIP">Internship</option>
            <option value="GRADUATE_TRAINEE">Graduate / Trainee</option>
            <option value="ENTRY_LEVEL">Entry Level</option>
            <option value="0_1_YEARS">0–1 Years</option>
            <option value="1_2_YEARS">1–2 Years</option>
            <option value="2_3_YEARS">2–3 Years</option>
            <option value="3_5_YEARS">3–5 Years</option>
            <option value="5_PLUS_YEARS">5+ Years</option>
          </select>

          <select
            value={sort}
            onChange={(e) => setSort(e.target.value)}
            aria-label="Sort results"
            className="px-3 py-1.5 rounded-lg border border-slate-200 bg-white text-slate-700"
          >
            <option value="fresher_first">Sort: Fresher & India First</option>
            <option value="india_first">Sort: India & Tamil Nadu First</option>
            <option value="recent">Sort: Most Recent</option>
            <option value="match">Sort: Resume Skill Match</option>
          </select>

          <label className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-emerald-200 bg-emerald-50/70 text-emerald-800 font-medium cursor-pointer">
            <input
              type="checkbox"
              checked={fresherOnly}
              onChange={(e) => setFresherOnly(e.target.checked)}
              className="rounded text-emerald-600"
            />
            Fresher Eligible Only
          </label>

          <label className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-200 bg-white cursor-pointer">
            <input
              type="checkbox"
              checked={salaryOnly}
              onChange={(e) => setSalaryOnly(e.target.checked)}
              className="rounded text-blue-600"
            />
            Salary Disclosed
          </label>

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

      <div className="flex items-center justify-between text-xs font-medium text-slate-500">
        <span>
          Showing <span className="text-slate-900 font-semibold">{jobs.length}</span> of{' '}
          <span className="text-slate-900 font-semibold">{totalJobs}</span> active job(s)
          {country ? ` in ${country}` : ''}
        </span>
        {(q || country || category || workMode || visaOnly) && (
          <button onClick={clearFilters} className="text-blue-600 hover:underline font-semibold">
            Clear all filters
          </button>
        )}
      </div>

      {loading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="h-44 rounded-2xl bg-white/70 animate-pulse" />
          ))}
        </div>
      ) : jobs.length === 0 ? (
        <div className="glass-card rounded-2xl p-10 text-center space-y-3">
          <p className="font-semibold text-slate-900">
            No matching listings found{country ? ` for ${country}` : ''}
          </p>
          <p className="text-sm text-slate-500 max-w-xl mx-auto">
            Results depend strictly on the permitted job sources currently connected (Remotive, Arbeitnow, Jobicy) and the selected freshness window. No fake jobs are generated to fill empty country searches.
          </p>
          <div className="flex flex-wrap justify-center gap-2 pt-1">
            {maxAgeDays < 365 && (
              <button
                onClick={() => setMaxAgeDays(365)}
                className="px-4 py-2 rounded-xl bg-white border border-slate-200 text-xs font-semibold text-slate-700 hover:bg-slate-50"
              >
                Expand to All Active Dates
              </button>
            )}
            {country && country !== 'Global' && (
              <button
                onClick={() => setCountry('Global')}
                className="px-4 py-2 rounded-xl gradient-brand text-white text-xs font-semibold"
              >
                Show Global / Remote Jobs
              </button>
            )}
            <button
              onClick={clearFilters}
              className="px-4 py-2 rounded-xl bg-slate-100 text-slate-700 text-xs font-semibold hover:bg-slate-200"
            >
              Reset All Filters
            </button>
          </div>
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

      {totalJobs > pageSize && (
        <div className="flex items-center justify-center gap-3 pt-2">
          <button
            disabled={page <= 1 || loading}
            onClick={() => setPage((p) => Math.max(1, p - 1))}
            className="px-4 py-2 rounded-xl bg-white border border-slate-200 text-xs font-semibold text-slate-700 disabled:opacity-40 hover:bg-slate-50"
          >
            ← Previous
          </button>
          <span className="text-xs text-slate-600 font-medium">
            Page <strong>{page}</strong> of <strong>{Math.ceil(totalJobs / pageSize)}</strong>
          </span>
          <button
            disabled={page >= Math.ceil(totalJobs / pageSize) || loading}
            onClick={() => setPage((p) => p + 1)}
            className="px-4 py-2 rounded-xl bg-white border border-slate-200 text-xs font-semibold text-slate-700 disabled:opacity-40 hover:bg-slate-50"
          >
            Next →
          </button>
        </div>
      )}
    </div>
  );
}
