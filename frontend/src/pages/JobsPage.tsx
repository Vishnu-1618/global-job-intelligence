import { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Globe2, RefreshCw, Search, Sparkles, X } from 'lucide-react';
import { GLOBAL_COUNTRIES, STANDARD_CATEGORIES } from '../components/GlobalConstants';
import JobCard from '../components/JobCard';
import { fetchJobs, getLocalSavedIds, loadLivePublicJobs, parseNlQuery, toggleLocalSavedJob } from '../services/api';
import type { JobFilters } from '../services/api';
import type { Job } from '../types';

const CATEGORY_TABS = [
  { key: 'all', label: 'All Fresher Jobs', exp: '', emp: '', qHint: '' },
  { key: 'fulltime', label: 'Full-time Fresher', exp: '', emp: 'FULL_TIME', qHint: '' },
  { key: 'internships', label: 'Internships', exp: 'INTERNSHIP', emp: '', qHint: '' },
  { key: 'graduate', label: 'Graduate Programmes', exp: 'GRADUATE_PROGRAMME', emp: '', qHint: '' },
  { key: 'trainee', label: 'Graduate Trainee', exp: 'GRADUATE_TRAINEE', emp: '', qHint: '' },
  { key: 'apprenticeships', label: 'Apprenticeships', exp: '', emp: '', qHint: 'apprentice' },
];

const NL_EXAMPLES = [
  'Python fresher jobs in Chennai',
  'Remote AI internships in India',
  'Data analyst jobs for graduates with SQL',
  'Full-time fresher jobs in Bangalore',
  'Graduate trainee programmes with no experience',
];

export default function JobsPage({
  title = 'Find Fresher Jobs',
}: {
  title?: string;
}) {
  const [searchParams, setSearchParams] = useSearchParams();
  const [jobs, setJobs] = useState<Job[]>([]);
  const [totalJobs, setTotalJobs] = useState(0);
  const [page, setPage] = useState(1);
  const pageSize = 24;
  const [loading, setLoading] = useState(true);
  const [savedIds, setSavedIds] = useState<string[]>(getLocalSavedIds());

  const initialTab = searchParams.get('tab') || (searchParams.get('experience_level') === 'INTERNSHIP' ? 'internships' : 'all');
  const [activeTab, setActiveTab] = useState(initialTab);

  const [q, setQ] = useState(searchParams.get('q') || '');
  const [country, setCountry] = useState(searchParams.get('country') || '');
  const [city, setCity] = useState(searchParams.get('city') || '');
  const [category, setCategory] = useState(searchParams.get('category') || '');
  const [workMode, setWorkMode] = useState(searchParams.get('work_arrangement') || '');
  const [expLevel, setExpLevel] = useState(searchParams.get('experience_level') || (initialTab === 'internships' ? 'INTERNSHIP' : ''));
  const [empType, setEmpType] = useState(searchParams.get('employment_type') || (initialTab === 'fulltime' ? 'FULL_TIME' : ''));
  const [verification, setVerification] = useState(searchParams.get('verification_status') || '');
  const [salaryOnly, setSalaryOnly] = useState(searchParams.get('salary_disclosed') === 'true');
  const [visaOnly, setVisaOnly] = useState(searchParams.get('visa_only') === 'true');
  const [maxAgeDays, setMaxAgeDays] = useState(Number(searchParams.get('max_age_days')) || 365);
  const [sort, setSort] = useState(searchParams.get('sort') || 'fresher_first');
  const [interpretedChips, setInterpretedChips] = useState<Array<[string, string]>>([]);
  const [resumeMatchNote, setResumeMatchNote] = useState('');

  const handleFindByResume = async () => {
    setResumeMatchNote('');
    let stored: { extracted_text?: string; filename?: string } | null = null;
    try {
      const raw = localStorage.getItem('gji_uploaded_resume_analysis_v2');
      stored = raw ? JSON.parse(raw) : null;
    } catch {
      stored = null;
    }
    if (!stored?.extracted_text) {
      setResumeMatchNote('Upload a PDF or DOCX resume on the Resume Intelligence page first to discover matching jobs.');
      return;
    }
    const apiBase = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/$/, '') || '';
    if (!apiBase) return;
    setLoading(true);
    try {
      const r = await fetch(`${apiBase}/jobs/semantic-match`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          resume_text: stored.extracted_text,
          country: country || undefined,
          limit: 24,
        }),
      });
      if (r.ok) {
        const d = await r.json();
        setJobs(d.items || []);
        setTotalJobs((d.items || []).length);
        setResumeMatchNote(
          `Showing ${(d.items || []).length} job(s) ranked for "${stored.filename || 'uploaded resume'}" — ${d.is_semantic ? 'Neural MiniLM 384d' : 'Lexical Hash 384d (non-semantic fallback)'}.`,
        );
      }
    } finally {
      setLoading(false);
    }
  };

  const runSearch = async (targetPage = page, override?: Partial<JobFilters>) => {
    setLoading(true);
    try {
      const res = await fetchJobs({
        q: override?.q !== undefined ? override.q : q,
        country: override?.country !== undefined ? override.country : country,
        city: override?.city !== undefined ? override.city : city,
        category: override?.category !== undefined ? override.category : category,
        work_arrangement: override?.work_arrangement !== undefined ? override.work_arrangement : workMode,
        experience_level: override?.experience_level !== undefined ? override.experience_level : expLevel,
        employment_type: override?.employment_type !== undefined ? override.employment_type : empType,
        verification_status: override?.verification_status !== undefined ? override.verification_status : verification,
        salary_disclosed: override?.salary_disclosed !== undefined ? override.salary_disclosed : salaryOnly,
        visa_only: override?.visa_only !== undefined ? override.visa_only : visaOnly,
        max_age_days: override?.max_age_days !== undefined ? override.max_age_days : maxAgeDays,
        sort: override?.sort !== undefined ? override.sort : sort,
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
  }, [country, city, workMode, expLevel, empType, verification, salaryOnly, visaOnly, maxAgeDays, sort, category]);

  useEffect(() => {
    runSearch(page);
  }, [page]);

  const handleSelectTab = (tabKey: string) => {
    const def = CATEGORY_TABS.find((t) => t.key === tabKey) || CATEGORY_TABS[0];
    setActiveTab(def.key);
    setExpLevel(def.exp);
    setEmpType(def.emp);
    setQ(def.qHint);
    const next = new URLSearchParams(searchParams);
    if (def.key === 'all') next.delete('tab');
    else next.set('tab', def.key);
    setSearchParams(next, { replace: true });
    setPage(1);
    runSearch(1, { experience_level: def.exp, employment_type: def.emp, q: def.qHint });
  };

  const handleSmartSearch = async (rawText: string) => {
    const text = rawText.trim();
    setQ(text);
    if (!text) {
      setInterpretedChips([]);
      setPage(1);
      runSearch(1, { q: '' });
      return;
    }
    const isNatural = text.split(/\s+/).length >= 3;
    if (isNatural) {
      const parsed = (await parseNlQuery(text)) as JobFilters;
      const chips: Array<[string, string]> = [];
      const nextQ = parsed.q ?? '';
      const nextCountry = parsed.country ?? country;
      const nextCity = parsed.city ?? city;
      const nextMode = parsed.work_arrangement ?? workMode;
      const nextExp = parsed.experience_level ?? expLevel;
      const nextAge = parsed.max_age_days ?? maxAgeDays;
      const nextSalary = parsed.salary_disclosed ?? salaryOnly;
      const nextVisa = parsed.visa_only ?? visaOnly;

      if (parsed.country) chips.push(['country', parsed.country]);
      if (parsed.city) chips.push(['city', parsed.city]);
      if (parsed.work_arrangement) chips.push(['mode', parsed.work_arrangement]);
      if (parsed.experience_level) chips.push(['type', parsed.experience_level.replace(/_/g, ' ')]);
      if (parsed.max_age_days) chips.push(['freshness', `≤${parsed.max_age_days}d`]);
      if (parsed.salary_disclosed) chips.push(['salary', 'disclosed']);
      if (parsed.visa_only) chips.push(['visa', 'stated']);
      if (parsed.q) chips.push(['keywords', parsed.q]);

      setInterpretedChips(chips);
      setQ(nextQ);
      setCountry(nextCountry);
      setCity(nextCity);
      setWorkMode(nextMode);
      setExpLevel(nextExp);
      setMaxAgeDays(nextAge);
      setSalaryOnly(Boolean(nextSalary));
      setVisaOnly(Boolean(nextVisa));
      setPage(1);
      runSearch(1, {
        q: nextQ,
        country: nextCountry,
        city: nextCity,
        work_arrangement: nextMode,
        experience_level: nextExp,
        max_age_days: nextAge,
        salary_disclosed: Boolean(nextSalary),
        visa_only: Boolean(nextVisa),
      });
    } else {
      setInterpretedChips([]);
      setPage(1);
      runSearch(1, { q: text });
    }
  };

  const removeChip = (key: string) => {
    setInterpretedChips((prev) => prev.filter(([k]) => k !== key));
    if (key === 'country') setCountry('');
    if (key === 'city') setCity('');
    if (key === 'mode') setWorkMode('');
    if (key === 'type') setExpLevel('');
    if (key === 'freshness') setMaxAgeDays(365);
    if (key === 'salary') setSalaryOnly(false);
    if (key === 'visa') setVisaOnly(false);
    if (key === 'keywords') {
      setQ('');
      runSearch(1, { q: '' });
    }
  };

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
    setActiveTab('all');
    setQ('');
    setCountry('');
    setCity('');
    setCategory('');
    setWorkMode('');
    setExpLevel('');
    setEmpType('');
    setVerification('');
    setSalaryOnly(false);
    setVisaOnly(false);
    setMaxAgeDays(365);
    setInterpretedChips([]);
    setPage(1);
    runSearch(1, { q: '', country: '', city: '', category: '', work_arrangement: '', experience_level: '', employment_type: '', verification_status: '', salary_disclosed: false, visa_only: false, max_age_days: 365 });
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">{title}</h1>
          <p className="text-sm text-slate-600 mt-0.5">
            India-first strict fresher discovery with integrated natural-language & hybrid keyword search •{' '}
            {maxAgeDays === 365 ? 'All active dates' : `Last ${maxAgeDays} days`}
          </p>
        </div>
        <div className="flex flex-wrap gap-2 self-start">
          <button
            type="button"
            onClick={handleFindByResume}
            className="px-3.5 py-2 rounded-xl gradient-brand text-white text-sm font-semibold hover:opacity-95 inline-flex items-center gap-1.5 shadow-sm"
          >
            <Sparkles className="w-4 h-4" />
            Find Jobs Based on My Resume
          </button>
          <button
            onClick={handleForceRefresh}
            className="px-3.5 py-2 rounded-xl bg-white border border-slate-200 text-slate-700 text-sm font-medium hover:bg-slate-50 inline-flex items-center gap-1.5"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
            Sync Live Feeds
          </button>
        </div>
      </div>

      {resumeMatchNote && (
        <div className="rounded-xl bg-violet-50 border border-violet-200 px-4 py-2 text-xs text-violet-900 font-medium">
          {resumeMatchNote}
        </div>
      )}

      {/* Unified Category Tabs (replaces separate Internships & Graduate Programmes page) */}
      <div className="flex flex-wrap gap-2">
        {CATEGORY_TABS.map((tab) => (
          <button
            key={tab.key}
            onClick={() => handleSelectTab(tab.key)}
            className={`px-3.5 py-2 rounded-xl text-xs font-semibold transition-all ${
              activeTab === tab.key
                ? 'gradient-brand text-white shadow-sm'
                : 'bg-white border border-slate-200 text-slate-700 hover:border-blue-300 hover:bg-blue-50/40'
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* Integrated Smart Search + Filter Bar */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          handleSmartSearch(q);
        }}
        className="glass-card rounded-2xl p-4 space-y-3"
      >
        <div className="flex flex-col md:flex-row gap-3">
          <div className="relative flex-1">
            <Sparkles className="w-4 h-4 text-violet-500 absolute left-3.5 top-1/2 -translate-y-1/2" />
            <input
              value={q}
              onChange={(e) => setQ(e.target.value)}
              placeholder='Try plain English: "Python fresher jobs in Chennai" or keyword "React"...'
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
            className="px-5 py-2.5 rounded-xl gradient-brand text-white text-sm font-semibold shadow-sm hover:opacity-95 transition-opacity inline-flex items-center justify-center gap-1.5"
          >
            <Search className="w-4 h-4" />
            Search
          </button>
        </div>

        {/* Natural-language quick examples */}
        <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
          <span className="text-slate-500 font-medium mr-1">Smart examples (rule-based parsing):</span>
          {NL_EXAMPLES.map((ex) => (
            <button
              key={ex}
              type="button"
              onClick={() => handleSmartSearch(ex)}
              className="px-2.5 py-1 rounded-full bg-violet-50 text-violet-700 border border-violet-200/80 hover:bg-violet-100 transition-colors"
            >
              {ex}
            </button>
          ))}
        </div>

        {interpretedChips.length > 0 && (
          <div className="flex flex-wrap items-center gap-1.5 pt-1 text-[11px]">
            <span className="font-semibold text-slate-600">Interpreted filters:</span>
            {interpretedChips.map(([k, v]) => (
              <span key={k} className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-blue-50 text-blue-700 border border-blue-200 font-medium">
                {k}: <strong>{v}</strong>
                <button type="button" onClick={() => removeChip(k)} aria-label={`Remove ${k}`}>
                  <X className="w-3 h-3" />
                </button>
              </span>
            ))}
          </div>
        )}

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
            <option value={1}>Last 24 hours</option>
            <option value={7}>Last 7 days</option>
            <option value={15}>Last 15 days</option>
            <option value={30}>Last 30 days</option>
            <option value={365}>All active dates</option>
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
          <span className="text-slate-900 font-semibold">{totalJobs}</span> verified fresher job(s)
          {country ? ` in ${country}` : ''}
          {city ? ` • ${city}` : ''}
        </span>
        {(q || country || city || category || workMode || expLevel || empType || visaOnly || salaryOnly || activeTab !== 'all') && (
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
            No matching fresher listings found{country ? ` for ${country}` : ''}
          </p>
          <p className="text-sm text-slate-500 max-w-xl mx-auto">
            Results come strictly from verified, permitted public sources with zero fabricated listings. Try expanding dates, clearing a filter chip, or switching tabs.
          </p>
          <div className="flex flex-wrap justify-center gap-2 pt-1">
            {maxAgeDays < 365 && (
              <button
                onClick={() => setMaxAgeDays(365)}
                className="px-4 py-2 rounded-xl bg-white border border-slate-200 text-xs font-semibold text-slate-700 hover:bg-slate-50"
              >
                Show All Active Dates
              </button>
            )}
            <button
              onClick={clearFilters}
              className="px-4 py-2 rounded-xl gradient-brand text-white text-xs font-semibold"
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
