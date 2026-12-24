import { useState } from 'react';
import { BookmarkPlus, Search, Sparkles, Trash2, X } from 'lucide-react';
import JobCard from '../components/JobCard';
import {
  addLocalSavedSearch,
  deleteLocalSavedSearch,
  fetchJobs,
  getLocalSavedIds,
  getLocalSavedSearches,
  parseNlQuery,
  toggleLocalSavedJob,
} from '../services/api';
import type { JobFilters, SavedSearchRecord } from '../services/api';
import type { Job } from '../types';

const SUGGESTIONS = [
  'Python fresher jobs in Chennai posted within 7 days',
  'AI internships in India',
  'Remote entry-level jobs with salary disclosed',
  'Data analyst jobs for graduates in Tamil Nadu',
  'Software engineer jobs with visa sponsorship',
  'Machine learning roles in Bengaluru',
];

export default function GlobalSearchPage() {
  const [query, setQuery] = useState('');
  const [interpreted, setInterpreted] = useState<JobFilters>({});
  const [jobs, setJobs] = useState<Job[]>([]);
  const [total, setTotal] = useState(0);
  const [searched, setSearched] = useState(false);
  const [loading, setLoading] = useState(false);
  const [savedIds, setSavedIds] = useState<string[]>(getLocalSavedIds());
  const [savedSearches, setSavedSearches] = useState<SavedSearchRecord[]>(getLocalSavedSearches());

  const executeNaturalSearch = async (text: string) => {
    const clean = text.trim();
    if (!clean) return;
    setQuery(clean);
    setLoading(true);
    setSearched(true);
    try {
      const parsed = (await parseNlQuery(clean)) as JobFilters;
      const merged: JobFilters = { ...parsed, max_age_days: parsed.max_age_days || 365, page: 1, page_size: 24, sort: 'fresher_first' };
      setInterpreted(merged);
      const res = await fetchJobs(merged);
      setJobs(res.items);
      setTotal(res.total);
    } finally {
      setLoading(false);
    }
  };

  const removeFilter = async (key: keyof JobFilters) => {
    const next = { ...interpreted };
    delete next[key];
    setInterpreted(next);
    setLoading(true);
    try {
      const res = await fetchJobs({ ...next, page: 1, page_size: 24 });
      setJobs(res.items);
      setTotal(res.total);
    } finally {
      setLoading(false);
    }
  };

  const saveCurrentSearch = () => {
    if (!query.trim()) return;
    setSavedSearches(addLocalSavedSearch(query.trim(), interpreted));
  };

  const chips = Object.entries(interpreted).filter(
    ([k, v]) => !['page', 'page_size', 'sort'].includes(k) && v !== undefined && v !== '' && v !== false,
  );

  return (
    <div className="space-y-6">
      <div className="rounded-3xl gradient-brand p-6 sm:p-8 text-white shadow-lg space-y-4">
        <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-white/15 text-xs font-medium">
          <Sparkles className="w-3.5 h-3.5" />
          Natural-Language Global Search Engine
        </div>
        <h1 className="text-2xl sm:text-3xl font-bold">Describe the job you want in plain English</h1>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            executeNaturalSearch(query);
          }}
          className="flex flex-col sm:flex-row gap-2.5"
        >
          <div className="relative flex-1">
            <Search className="w-4 h-4 text-slate-400 absolute left-4 top-1/2 -translate-y-1/2" />
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder='e.g. "Python fresher jobs in Chennai posted within 7 days with salary"'
              className="w-full pl-11 pr-4 py-3.5 rounded-2xl text-slate-900 text-sm focus:outline-none focus:ring-2 focus:ring-white/60 shadow-sm"
            />
          </div>
          <button
            type="submit"
            disabled={loading}
            className="px-6 py-3.5 rounded-2xl bg-slate-900 hover:bg-slate-800 text-white text-sm font-semibold transition-colors disabled:opacity-60"
          >
            {loading ? 'Searching...' : 'Interpret & Search'}
          </button>
        </form>
        <div className="flex flex-wrap gap-2">
          {SUGGESTIONS.map((s) => (
            <button
              key={s}
              onClick={() => executeNaturalSearch(s)}
              className="px-3 py-1 rounded-full bg-white/15 hover:bg-white/25 text-xs font-medium transition-colors"
            >
              {s}
            </button>
          ))}
        </div>
      </div>

      {/* Query Interpretation & Save Search */}
      {searched && (
        <div className="glass-card rounded-2xl p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs font-semibold text-slate-700">Interpreted Filters:</span>
            {chips.length === 0 ? (
              <span className="text-xs text-slate-500">All active global jobs</span>
            ) : (
              chips.map(([k, v]) => (
                <span
                  key={k}
                  className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-blue-50 text-blue-700 border border-blue-200 text-xs font-medium"
                >
                  {k.replace(/_/g, ' ')}: <strong>{String(v)}</strong>
                  <button onClick={() => removeFilter(k as keyof JobFilters)} aria-label={`Remove ${k}`}>
                    <X className="w-3 h-3" />
                  </button>
                </span>
              ))
            )}
          </div>
          <button
            onClick={saveCurrentSearch}
            className="px-3.5 py-1.5 rounded-xl bg-white border border-slate-200 hover:bg-slate-50 text-xs font-semibold text-slate-700 inline-flex items-center gap-1.5 self-start shrink-0"
          >
            <BookmarkPlus className="w-3.5 h-3.5 text-blue-600" />
            Save Search
          </button>
        </div>
      )}

      {/* Saved Searches */}
      {savedSearches.length > 0 && (
        <div className="glass-card rounded-2xl p-4 space-y-2">
          <h2 className="text-xs font-semibold text-slate-700 uppercase tracking-wide">Saved Searches</h2>
          <div className="flex flex-wrap gap-2">
            {savedSearches.map((ss) => (
              <div key={ss.id} className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-slate-100 text-xs">
                <button onClick={() => executeNaturalSearch(ss.name)} className="font-medium text-slate-800 hover:text-blue-600">
                  {ss.name}
                </button>
                <button
                  onClick={() => setSavedSearches(deleteLocalSavedSearch(ss.id))}
                  aria-label="Delete saved search"
                  className="text-slate-400 hover:text-rose-600"
                >
                  <Trash2 className="w-3 h-3" />
                </button>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Results */}
      {searched && (
        <div className="space-y-4">
          <div className="text-xs font-medium text-slate-500">
            Found <span className="text-slate-900 font-semibold">{total}</span> matching active job(s)
          </div>
          {loading ? (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {[1, 2, 3, 4].map((i) => <div key={i} className="h-40 rounded-2xl bg-white/70 animate-pulse" />)}
            </div>
          ) : jobs.length === 0 ? (
            <div className="glass-card rounded-2xl p-10 text-center text-sm text-slate-500">
              No exact listings matched every interpreted filter. Try removing a chip above (for example, widen the posting date or remove city constraint).
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {jobs.map((j) => (
                <JobCard
                  key={j.id}
                  job={j}
                  isSaved={savedIds.includes(j.id)}
                  onToggleSave={(id) => {
                    toggleLocalSavedJob(id);
                    setSavedIds(getLocalSavedIds());
                  }}
                />
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
