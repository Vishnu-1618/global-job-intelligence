import type {
  ApplicationItem,
  CompanyItem,
  DashboardAnalytics,
  Job,
  ResumeProfile,
  SourceConnector,
} from '../types';

const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/$/, '') || '';

// ---------------------------------------------------------------------------
// Local storage keys (for user state & standalone live-feed fallback)
// ---------------------------------------------------------------------------
const TOKEN_KEY = 'gji_auth_token';
const USER_KEY = 'gji_auth_user';
const SAVED_KEY = 'gji_saved_jobs';
const APPS_KEY = 'gji_applications';
const RESUME_KEY = 'gji_resumes';
const FOLLOWS_KEY = 'gji_followed_companies';
const NOTIFS_KEY = 'gji_notifications';
const CACHE_KEY = 'gji_live_jobs_cache_v1';

export type DataMode = 'backend' | 'live_public_feeds';
let currentMode: DataMode = 'live_public_feeds';
export function getDataMode(): DataMode {
  return currentMode;
}

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}
export function getStoredUser(): { id: string; name: string; email: string } | null {
  try {
    const raw = localStorage.getItem(USER_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}
export function logoutLocal() {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
}

async function backendFetch<T>(path: string, init?: RequestInit): Promise<T> {
  if (!API_BASE) throw new Error('NO_BACKEND');
  const token = getToken();
  const headers: Record<string, string> = { ...(init?.headers as Record<string, string>) };
  if (!(init?.body instanceof FormData) && !headers['Content-Type']) {
    headers['Content-Type'] = 'application/json';
  }
  if (token) headers['Authorization'] = `Bearer ${token}`;
  const res = await fetch(`${API_BASE}${path}`, { ...init, headers });
  if (!res.ok) {
    const txt = await res.text();
    throw new Error(txt || `HTTP ${res.status}`);
  }
  currentMode = 'backend';
  return res.json();
}

// ---------------------------------------------------------------------------
// Lightweight client-side intelligence helpers (used when FastAPI is offline)
// ---------------------------------------------------------------------------
const SKILLS = [
  'python', 'javascript', 'typescript', 'react', 'vue', 'angular', 'next.js', 'node.js',
  'fastapi', 'django', 'flask', 'java', 'spring', 'kotlin', 'swift', 'go', 'rust',
  'c++', 'c#', 'php', 'ruby', 'sql', 'postgresql', 'mysql', 'mongodb', 'redis',
  'graphql', 'docker', 'kubernetes', 'aws', 'azure', 'gcp', 'terraform', 'ci/cd',
  'machine learning', 'ai', 'nlp', 'llm', 'pytorch', 'tensorflow', 'data analysis',
  'tableau', 'excel', 'figma', 'ui/ux', 'tailwind', 'html', 'css', 'devops', 'qa',
  'product management', 'project management', 'agile', 'marketing', 'seo', 'sales',
  'customer support', 'finance', 'accounting', 'hr', 'operations',
];

const COUNTRY_HINTS: [string, string][] = [
  ['united states', 'United States'], ['usa', 'United States'], ['us only', 'United States'],
  ['united kingdom', 'United Kingdom'], ['london', 'United Kingdom'], ['uk', 'United Kingdom'],
  ['germany', 'Germany'], ['berlin', 'Germany'], ['munich', 'Germany'],
  ['canada', 'Canada'], ['toronto', 'Canada'], ['india', 'India'], ['bengaluru', 'India'],
  ['netherlands', 'Netherlands'], ['amsterdam', 'Netherlands'], ['france', 'France'],
  ['spain', 'Spain'], ['ireland', 'Ireland'], ['australia', 'Australia'],
  ['singapore', 'Singapore'], ['switzerland', 'Switzerland'], ['poland', 'Poland'],
  ['europe', 'Europe'], ['emea', 'Europe'], ['worldwide', 'Global'], ['anywhere', 'Global'],
];

function stripHtml(raw: string): string {
  return (raw || '')
    .replace(/<(br|p|div|li|h[1-6])[^>]*>/gi, '\n')
    .replace(/<[^>]+>/g, ' ')
    .replace(/&amp;/g, '&')
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/&nbsp;/g, ' ')
    .replace(/&#39;/g, "'")
    .replace(/&quot;/g, '"')
    .replace(/[ \t]+/g, ' ')
    .replace(/\n{3,}/g, '\n\n')
    .trim();
}

export function extractSkillsClient(text: string): string[] {
  const low = ` ${text.toLowerCase()} `;
  const out: string[] = [];
  for (const kw of SKILLS) {
    if (low.includes(` ${kw} `) || low.includes(` ${kw},`) || low.includes(`(${kw})`) || low.includes(` ${kw}.`)) {
      const label = ['sql', 'aws', 'gcp', 'ai', 'nlp', 'llm', 'qa', 'hr', 'seo', 'html', 'css', 'ci/cd', 'ui/ux'].includes(kw)
        ? kw.toUpperCase()
        : kw.replace(/\b\w/g, (c) => c.toUpperCase());
      if (!out.includes(label)) out.push(label);
    }
  }
  return out.slice(0, 18);
}

function classifyCat(title: string, rawCat = ''): string {
  const b = `${title} ${rawCat}`.toLowerCase();
  if (/software|engineer|developer|backend|frontend|full.?stack|devops|sre|qa|mobile/.test(b)) return 'Software Engineering';
  if (/data|machine learning|ml\b|ai\b|analytics|scientist/.test(b)) return 'Data & AI';
  if (/design|ux|ui|graphic/.test(b)) return 'Design';
  if (/product manager|project manager|program manager/.test(b)) return 'Product & Project';
  if (/marketing|seo|content|growth|brand/.test(b)) return 'Marketing';
  if (/sales|account executive|business dev/.test(b)) return 'Sales';
  if (/support|customer success/.test(b)) return 'Customer Support';
  if (/finance|accountant|accounting/.test(b)) return 'Finance & Accounting';
  if (/hr|recruit|talent|people/.test(b)) return 'HR & Recruiting';
  if (/operations|admin|assistant|legal/.test(b)) return 'Operations & Admin';
  return rawCat ? rawCat.slice(0, 30) : 'General';
}

function inferCountry(loc: string, remote: boolean): string {
  const l = (loc || '').toLowerCase();
  for (const [k, v] of COUNTRY_HINTS) {
    if (l.includes(k)) return v;
  }
  return remote ? 'Global' : (loc.split(',').pop()?.trim() || 'Global');
}

function slug(s: string): string {
  return s.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'unknown';
}

export async function loadLivePublicJobs(force = false): Promise<Job[]> {
  if (!force) {
    try {
      const cached = localStorage.getItem(CACHE_KEY);
      if (cached) {
        const parsed = JSON.parse(cached) as { ts: number; jobs: Job[] };
        if (Date.now() - parsed.ts < 15 * 60 * 1000 && parsed.jobs.length > 0) {
          return parsed.jobs;
        }
      }
    } catch {
      // ignore
    }
  }

  const all: Job[] = [];
  const fetches = await Promise.allSettled([
    fetch('https://remotive.com/api/remote-jobs?limit=35').then((r) => r.json()),
    fetch('https://www.arbeitnow.com/api/job-board-api').then((r) => r.json()),
    fetch('https://jobicy.com/api/v2/remote-jobs?count=30').then((r) => r.json()),
  ]);

  // 1. Remotive
  if (fetches[0].status === 'fulfilled' && Array.isArray(fetches[0].value?.jobs)) {
    for (const it of fetches[0].value.jobs.slice(0, 35)) {
      const desc = stripHtml(it.description || '');
      const loc = it.candidate_required_location || 'Worldwide Remote';
      const visa = /visa sponsor/i.test(desc);
      const reloc = /relocation (package|assistance|support)/i.test(desc);
      const comp = it.company_name || 'Unknown';
      const salaryStr = it.salary?.trim() || null;
      all.push({
        id: `remotive-${it.id}`,
        title: it.title || 'Untitled Role',
        company_id: slug(comp),
        company: comp,
        company_logo: it.company_logo || null,
        country: inferCountry(loc, true),
        location: loc,
        category: classifyCat(it.title || '', it.category || ''),
        employment_type: (it.job_type || 'FULL_TIME').toUpperCase().replace('-', '_'),
        work_arrangement: 'REMOTE',
        experience_level: /senior|sr\./i.test(it.title || '') ? 'SENIOR' : /junior|entry|intern/i.test(it.title || '') ? 'ENTRY' : 'MID',
        skills: extractSkillsClient(`${it.title} ${desc}`),
        language_requirements: /german/i.test(desc) ? ['German'] : ['English'],
        visa_sponsorship_status: visa ? 'EXPLICITLY_MENTIONED' : 'NOT_STATED',
        visa_evidence: visa ? 'Job description explicitly mentions visa sponsorship.' : null,
        relocation_status: reloc ? 'EXPLICITLY_MENTIONED' : 'NOT_STATED',
        relocation_evidence: reloc ? 'Job description mentions relocation support.' : null,
        international_eligibility: visa ? 'Visa sponsorship stated' : /worldwide|anywhere/i.test(loc) ? 'Open remote geography stated' : 'Not explicitly stated',
        posting_date: it.publication_date || null,
        availability_status: 'ACTIVE',
        verification_status: 'PARTIALLY_VERIFIED',
        primary_application_url: it.url,
        primary_source_name: 'Remotive',
        sources: ['Remotive'],
        source_count: 1,
        salary_display: salaryStr,
        salary: salaryStr ? {
          salary_min: null, salary_max: null, currency: 'USD', salary_period: 'ANNUAL',
          salary_type: 'OFFICIAL_EMPLOYER_DISCLOSED', salary_source: 'Remotive',
          confidence_level: 'HIGH', display: salaryStr,
          evidence_note: 'Directly published in the Remotive source listing.',
        } : null,
        summary: desc.slice(0, 220),
        description: desc,
        source_records: [{
          id: `sr-rem-${it.id}`, source_name: 'Remotive', external_job_id: String(it.id),
          original_title: it.title, original_salary: salaryStr, original_location: loc,
          original_posting_date: it.publication_date, original_url: it.url,
          source_application_url: it.url, source_status: 'ACTIVE', duplicate_match_score: 1,
        }],
        verification: {
          status: 'PARTIALLY_VERIFIED',
          evidence: [
            `Collected from permitted public API (Remotive) with valid HTTPS link.`,
            `Employer identified as "${comp}".`,
          ],
          risk_indicators: [],
          confidence_level: 'MEDIUM',
          explanation: 'Permitted public source with HTTPS link. Official company career-page cross-check not performed yet, so marked PARTIALLY_VERIFIED (not VERIFIED).',
          verified_at: new Date().toISOString(),
        },
      });
    }
  }

  // 2. Arbeitnow
  if (fetches[1].status === 'fulfilled' && Array.isArray(fetches[1].value?.data)) {
    for (const it of fetches[1].value.data.slice(0, 35)) {
      const desc = stripHtml(it.description || '');
      const loc = it.location || (it.remote ? 'Remote' : 'Europe');
      const visa = it.visa_sponsorship === true || /visa sponsor/i.test(desc);
      const comp = it.company_name || 'Unknown';
      const posted = it.created_at ? new Date(it.created_at * 1000).toISOString() : null;
      all.push({
        id: `arbeitnow-${it.slug || Math.random().toString(36).slice(2, 8)}`,
        title: it.title || 'Untitled Role',
        company_id: slug(comp),
        company: comp,
        country: inferCountry(loc, Boolean(it.remote)),
        location: loc,
        category: classifyCat(it.title || '', Array.isArray(it.tags) ? it.tags.join(' ') : ''),
        employment_type: 'FULL_TIME',
        work_arrangement: it.remote ? 'REMOTE' : 'ONSITE',
        experience_level: /senior|sr\./i.test(it.title || '') ? 'SENIOR' : /junior|werkstudent|intern|entry/i.test(it.title || '') ? 'ENTRY' : 'MID',
        skills: extractSkillsClient(`${it.title} ${desc}`),
        language_requirements: /german|deutsch/i.test(desc) ? ['German', 'English'] : ['English'],
        visa_sponsorship_status: visa ? 'EXPLICITLY_MENTIONED' : 'NOT_STATED',
        visa_evidence: it.visa_sponsorship === true ? 'Marked as visa sponsorship available in Arbeitnow listing metadata.' : (visa ? 'Mentioned in description.' : null),
        relocation_status: /relocation/i.test(desc) ? 'EXPLICITLY_MENTIONED' : 'NOT_STATED',
        international_eligibility: visa ? 'Visa sponsorship stated' : 'Not explicitly stated',
        posting_date: posted,
        availability_status: 'ACTIVE',
        verification_status: 'PARTIALLY_VERIFIED',
        primary_application_url: it.url,
        primary_source_name: 'Arbeitnow',
        sources: ['Arbeitnow'],
        source_count: 1,
        salary_display: null,
        salary: null,
        summary: desc.slice(0, 220),
        description: desc,
        source_records: [{
          id: `sr-arb-${it.slug}`, source_name: 'Arbeitnow', external_job_id: String(it.slug),
          original_title: it.title, original_location: loc, original_posting_date: posted,
          original_url: it.url, source_application_url: it.url, source_status: 'ACTIVE', duplicate_match_score: 1,
        }],
        verification: {
          status: 'PARTIALLY_VERIFIED',
          evidence: ['Collected from Arbeitnow public job board API with valid HTTPS link.', `Employer identified as "${comp}".`],
          risk_indicators: [],
          confidence_level: 'MEDIUM',
          explanation: 'Permitted public source with HTTPS URL. Cross-check against official company career page not yet run.',
          verified_at: new Date().toISOString(),
        },
      });
    }
  }

  // 3. Jobicy
  if (fetches[2].status === 'fulfilled' && Array.isArray(fetches[2].value?.jobs)) {
    for (const it of fetches[2].value.jobs.slice(0, 30)) {
      const desc = stripHtml(it.jobDescription || it.jobExcerpt || '');
      const loc = it.jobGeo || 'Remote / Worldwide';
      const comp = it.companyName || 'Unknown';
      const smin = it.annualSalaryMin ? Number(it.annualSalaryMin) : null;
      const smax = it.annualSalaryMax ? Number(it.annualSalaryMax) : null;
      const curr = it.salaryCurrency || 'USD';
      const salaryStr = (smin || smax) ? `${curr} ${(smin || 0).toLocaleString()}–${(smax || smin || 0).toLocaleString()}/yr` : null;
      const visa = /visa sponsor/i.test(desc);
      all.push({
        id: `jobicy-${it.id}`,
        title: it.jobTitle || 'Untitled Role',
        company_id: slug(comp),
        company: comp,
        company_logo: it.companyLogo || null,
        country: inferCountry(loc, true),
        location: loc,
        category: classifyCat(it.jobTitle || '', Array.isArray(it.jobIndustry) ? it.jobIndustry.join(' ') : ''),
        employment_type: 'FULL_TIME',
        work_arrangement: 'REMOTE',
        experience_level: /senior/i.test(it.jobTitle || '') ? 'SENIOR' : /junior|entry/i.test(it.jobTitle || '') ? 'ENTRY' : 'MID',
        skills: extractSkillsClient(`${it.jobTitle} ${desc}`),
        language_requirements: ['English'],
        visa_sponsorship_status: visa ? 'EXPLICITLY_MENTIONED' : 'NOT_STATED',
        visa_evidence: visa ? 'Mentioned in listing description.' : null,
        relocation_status: 'NOT_STATED',
        international_eligibility: /anywhere|worldwide/i.test(loc) ? 'Open remote geography stated' : 'Not explicitly stated',
        posting_date: it.pubDate || null,
        availability_status: 'ACTIVE',
        verification_status: 'PARTIALLY_VERIFIED',
        primary_application_url: it.url,
        primary_source_name: 'Jobicy',
        sources: ['Jobicy'],
        source_count: 1,
        salary_display: salaryStr,
        salary: salaryStr ? {
          salary_min: smin, salary_max: smax, currency: curr, salary_period: 'ANNUAL',
          salary_type: 'OFFICIAL_EMPLOYER_DISCLOSED', salary_source: 'Jobicy',
          confidence_level: 'HIGH', display: salaryStr,
          evidence_note: 'Directly published in Jobicy API metadata.',
        } : null,
        summary: desc.slice(0, 220),
        description: desc,
        source_records: [{
          id: `sr-job-${it.id}`, source_name: 'Jobicy', external_job_id: String(it.id),
          original_title: it.jobTitle, original_salary: salaryStr, original_location: loc,
          original_posting_date: it.pubDate, original_url: it.url,
          source_application_url: it.url, source_status: 'ACTIVE', duplicate_match_score: 1,
        }],
        verification: {
          status: 'PARTIALLY_VERIFIED',
          evidence: ['Collected from Jobicy public remote-jobs API with valid HTTPS link.', `Employer identified as "${comp}".`],
          risk_indicators: [],
          confidence_level: 'MEDIUM',
          explanation: 'Permitted public source with HTTPS link. Official company career-page cross-check not performed yet.',
          verified_at: new Date().toISOString(),
        },
      });
    }
  }

  // Deduplicate by normalized company + title while preserving all source records
  const byKey = new Map<string, Job>();
  for (const j of all) {
    const k = `${j.company_id}::${slug(j.title)}`;
    const prev = byKey.get(k);
    if (prev && j.source_records?.length) {
      prev.source_records = [...(prev.source_records || []), ...j.source_records];
      prev.sources = Array.from(new Set([...prev.sources, j.primary_source_name]));
      prev.source_count = prev.source_records.length;
      if (!prev.salary && j.salary) {
        prev.salary = j.salary;
        prev.salary_display = j.salary_display;
      }
    } else {
      byKey.set(k, j);
    }
  }

  const finalJobs = Array.from(byKey.values()).sort((a, b) => {
    const da = a.posting_date ? new Date(a.posting_date).getTime() : 0;
    const db = b.posting_date ? new Date(b.posting_date).getTime() : 0;
    return db - da;
  });

  if (finalJobs.length > 0) {
    try {
      localStorage.setItem(CACHE_KEY, JSON.stringify({ ts: Date.now(), jobs: finalJobs }));
    } catch {
      // ignore quota error
    }
  }
  return finalJobs;
}

function getLocalActiveResumeSkills(): string[] {
  try {
    const list = JSON.parse(localStorage.getItem(RESUME_KEY) || '[]') as ResumeProfile[];
    const act = list.find((r) => r.is_active);
    return act?.explicit_skills || [];
  } catch {
    return [];
  }
}

function attachCompatibility(jobs: Job[], skills: string[]): Job[] {
  if (!skills.length) return jobs;
  const rset = new Set(skills.map((s) => s.toLowerCase()));
  return jobs.map((j) => {
    const matched = j.skills.filter((s) => rset.has(s.toLowerCase()));
    const missing = j.skills.filter((s) => !rset.has(s.toLowerCase()));
    const score = j.skills.length ? Math.round((matched.length / j.skills.length) * 100) : 50;
    return {
      ...j,
      compatibility: {
        available: true,
        score,
        matched_skills: matched,
        missing_skills: missing,
        explanation: `Matches ${matched.length} of ${j.skills.length} extracted skills (recommendation aid only).`,
      },
    };
  });
}

// ---------------------------------------------------------------------------
// Unified API functions
// ---------------------------------------------------------------------------
export interface JobFilters {
  q?: string;
  country?: string;
  city?: string;
  category?: string;
  work_arrangement?: string;
  employment_type?: string;
  experience_level?: string;
  source?: string;
  verification_status?: string;
  visa_only?: boolean;
  fresher_only?: boolean;
  salary_disclosed?: boolean;
  posting_date_unavailable?: boolean;
  max_age_days?: number;
  sort?: string;
  page?: number;
  page_size?: number;
}

export async function parseNlQuery(query: string): Promise<Record<string, unknown>> {
  if (API_BASE) {
    try {
      const res = await backendFetch<{ filters: Record<string, unknown> }>(`/search/parse?query=${encodeURIComponent(query)}`);
      return res.filters || {};
    } catch {
      // fall through
    }
  }
  return { q: query };
}

export interface SavedSearchRecord {
  id: string;
  name: string;
  filters: JobFilters;
  created_at: string;
}
const SAVED_SEARCH_KEY = 'gji_saved_searches';
export function getLocalSavedSearches(): SavedSearchRecord[] {
  try {
    return JSON.parse(localStorage.getItem(SAVED_SEARCH_KEY) || '[]');
  } catch {
    return [];
  }
}
export function addLocalSavedSearch(name: string, filters: JobFilters): SavedSearchRecord[] {
  const list = getLocalSavedSearches();
  const next = [{ id: `ss-${Date.now()}`, name, filters, created_at: new Date().toISOString() }, ...list].slice(0, 15);
  localStorage.setItem(SAVED_SEARCH_KEY, JSON.stringify(next));
  return next;
}
export function deleteLocalSavedSearch(id: string): SavedSearchRecord[] {
  const next = getLocalSavedSearches().filter((s) => s.id !== id);
  localStorage.setItem(SAVED_SEARCH_KEY, JSON.stringify(next));
  return next;
}

export async function fetchJobs(filters: JobFilters = {}): Promise<{ items: Job[]; total: number; mode: DataMode }> {
  const page = filters.page || 1;
  const pageSize = filters.page_size || 24;
  if (API_BASE) {
    try {
      const qs = new URLSearchParams();
      Object.entries(filters).forEach(([k, v]) => {
        if (v !== undefined && v !== '' && v !== false) qs.set(k, String(v));
      });
      if (!qs.has('page')) qs.set('page', String(page));
      if (!qs.has('page_size')) qs.set('page_size', String(pageSize));
      const data = await backendFetch<{ items: Job[]; total: number }>(`/jobs?${qs.toString()}`);
      return { ...data, mode: 'backend' };
    } catch {
      // fallback to live public feeds
    }
  }

  let jobs = await loadLivePublicJobs(false);
  const resumeSkills = getLocalActiveResumeSkills();
  jobs = attachCompatibility(jobs, resumeSkills);

  if (filters.q) {
    const q = filters.q.toLowerCase();
    jobs = jobs.filter(
      (j) =>
        j.title.toLowerCase().includes(q) ||
        j.company.toLowerCase().includes(q) ||
        j.summary.toLowerCase().includes(q) ||
        j.skills.some((s) => s.toLowerCase().includes(q)),
    );
  }
  if (filters.country) {
    jobs = jobs.filter((j) => j.country.toLowerCase().includes(filters.country!.toLowerCase()));
  }
  if (filters.category) {
    jobs = jobs.filter((j) => j.category.toLowerCase().includes(filters.category!.toLowerCase()));
  }
  if (filters.work_arrangement) {
    jobs = jobs.filter((j) => j.work_arrangement === filters.work_arrangement!.toUpperCase());
  }
  if (filters.experience_level) {
    jobs = jobs.filter((j) => j.experience_level === filters.experience_level!.toUpperCase());
  }
  if (filters.source) {
    jobs = jobs.filter((j) => j.sources.some((s) => s.toLowerCase() === filters.source!.toLowerCase()));
  }
  if (filters.visa_only) {
    jobs = jobs.filter((j) => j.visa_sponsorship_status === 'EXPLICITLY_MENTIONED');
  }
  if (filters.max_age_days && filters.max_age_days < 365) {
    const cutoff = Date.now() - filters.max_age_days * 86400_000;
    jobs = jobs.filter((j) => !j.posting_date || new Date(j.posting_date).getTime() >= cutoff);
  }
  if (filters.sort === 'match' && resumeSkills.length) {
    jobs = [...jobs].sort((a, b) => (b.compatibility?.score || 0) - (a.compatibility?.score || 0));
  }
  currentMode = 'live_public_feeds';
  return { items: jobs, total: jobs.length, mode: 'live_public_feeds' };
}

export async function fetchJobById(id: string): Promise<Job | null> {
  if (API_BASE) {
    try {
      return await backendFetch<Job>(`/jobs/${id}`);
    } catch {
      // fallback
    }
  }
  const jobs = await loadLivePublicJobs(false);
  const withComp = attachCompatibility(jobs, getLocalActiveResumeSkills());
  return withComp.find((j) => j.id === id) || null;
}

export async function fetchAnalytics(): Promise<DashboardAnalytics> {
  if (API_BASE) {
    try {
      return await backendFetch<DashboardAnalytics>('/dashboard/analytics');
    } catch {
      // fallback
    }
  }
  const jobs = await loadLivePublicJobs(false);
  const cutoff15 = Date.now() - 15 * 86400_000;
  const countMap = (arr: string[]) => {
    const m = new Map<string, number>();
    arr.forEach((x) => m.set(x, (m.get(x) || 0) + 1));
    return Array.from(m.entries())
      .map(([name, count]) => ({ name, count }))
      .sort((a, b) => b.count - a.count)
      .slice(0, 8);
  };
  const apps = getLocalApplications();
  const saved = getLocalSavedIds();
  return {
    totals: {
      total_jobs: jobs.length,
      active_jobs: jobs.length,
      recent_15d_jobs: jobs.filter((j) => j.posting_date && new Date(j.posting_date).getTime() >= cutoff15).length,
      total_companies: new Set(jobs.map((j) => j.company_id)).size,
      total_source_records: jobs.reduce((acc, j) => acc + (j.source_count || 1), 0),
      visa_sponsored_jobs: jobs.filter((j) => j.visa_sponsorship_status === 'EXPLICITLY_MENTIONED').length,
      jobs_with_salary: jobs.filter((j) => Boolean(j.salary)).length,
    },
    user_stats: {
      saved_jobs: saved.length,
      applications: apps.filter((a) => ['APPLIED', 'ASSESSMENT', 'INTERVIEW', 'SELECTED'].includes(a.status)).length,
      interviews: apps.filter((a) => a.status === 'INTERVIEW').length,
      offers: apps.filter((a) => a.status === 'SELECTED').length,
    },
    by_country: countMap(jobs.map((j) => j.country)),
    by_category: countMap(jobs.map((j) => j.category)),
    by_source: countMap(jobs.flatMap((j) => j.sources)),
    by_verification: countMap(jobs.map((j) => j.verification_status)),
  };
}

export async function fetchCompanies(): Promise<CompanyItem[]> {
  if (API_BASE) {
    try {
      const d = await backendFetch<{ items: CompanyItem[] }>('/companies?page_size=60');
      return d.items;
    } catch {
      // fallback
    }
  }
  const jobs = await loadLivePublicJobs(false);
  const map = new Map<string, CompanyItem>();
  for (const j of jobs) {
    const prev = map.get(j.company_id);
    if (prev) {
      prev.active_jobs_count += 1;
    } else {
      map.set(j.company_id, {
        id: j.company_id,
        name: j.company,
        industry: j.category,
        logo_url: j.company_logo,
        active_jobs_count: 1,
        source_attribution: `Discovered via ${j.primary_source_name}`,
      });
    }
  }
  return Array.from(map.values()).sort((a, b) => b.active_jobs_count - a.active_jobs_count);
}

export async function fetchSources(): Promise<SourceConnector[]> {
  if (API_BASE) {
    try {
      const d = await backendFetch<{ connectors: SourceConnector[] }>('/sources');
      return d.connectors;
    } catch {
      // fallback
    }
  }
  const jobs = await loadLivePublicJobs(false);
  const counts = new Map<string, number>();
  jobs.forEach((j) => j.sources.forEach((s) => counts.set(s, (counts.get(s) || 0) + 1)));
  return [
    { name: 'Remotive', provider_name: 'Remotive Public API', base_url: 'https://remotive.com/api/remote-jobs', access_method: 'PUBLIC_API', supported_scope: 'Global Remote (Tech & Non-Tech)', status: 'ACTIVE', enabled: true, total_fetched: counts.get('Remotive') || 0 },
    { name: 'Arbeitnow', provider_name: 'Arbeitnow Job Board API', base_url: 'https://www.arbeitnow.com/api/job-board-api', access_method: 'PUBLIC_API', supported_scope: 'Europe & Global (with Visa metadata)', status: 'ACTIVE', enabled: true, total_fetched: counts.get('Arbeitnow') || 0 },
    { name: 'Jobicy', provider_name: 'Jobicy Remote Jobs API', base_url: 'https://jobicy.com/api/v2/remote-jobs', access_method: 'PUBLIC_API', supported_scope: 'Global Remote (with Salary metadata)', status: 'ACTIVE', enabled: true, total_fetched: counts.get('Jobicy') || 0 },
    { name: 'The Muse', provider_name: 'The Muse Public API', base_url: 'https://www.themuse.com/api/public/jobs', access_method: 'PUBLIC_API', supported_scope: 'Global / US (Backend connector ready)', status: API_BASE ? 'ACTIVE' : 'BACKEND_ONLY', enabled: true, total_fetched: counts.get('The Muse') || 0 },
  ];
}

// Saved Jobs
export function getLocalSavedIds(): string[] {
  try {
    return JSON.parse(localStorage.getItem(SAVED_KEY) || '[]');
  } catch {
    return [];
  }
}
export function toggleLocalSavedJob(jobId: string): boolean {
  const ids = getLocalSavedIds();
  const idx = ids.indexOf(jobId);
  const saved = idx === -1;
  if (saved) ids.push(jobId);
  else ids.splice(idx, 1);
  localStorage.setItem(SAVED_KEY, JSON.stringify(ids));
  return saved;
}

// Followed Companies
export function getFollowedCompanies(): string[] {
  try {
    return JSON.parse(localStorage.getItem(FOLLOWS_KEY) || '[]');
  } catch {
    return [];
  }
}
export function toggleFollowCompanyLocal(companyId: string): boolean {
  const ids = getFollowedCompanies();
  const idx = ids.indexOf(companyId);
  const following = idx === -1;
  if (following) ids.push(companyId);
  else ids.splice(idx, 1);
  localStorage.setItem(FOLLOWS_KEY, JSON.stringify(ids));
  return following;
}

// Application Tracker (never auto-marks as Applied on external link click!)
export function getLocalApplications(): ApplicationItem[] {
  try {
    return JSON.parse(localStorage.getItem(APPS_KEY) || '[]');
  } catch {
    return [];
  }
}
export function upsertLocalApplication(item: Omit<ApplicationItem, 'id' | 'updated_at'>): ApplicationItem[] {
  const list = getLocalApplications();
  const idx = list.findIndex((a) => a.job_id === item.job_id);
  const now = new Date().toISOString();
  const record: ApplicationItem = {
    ...item,
    id: idx >= 0 ? list[idx].id : `app-${Date.now()}`,
    application_date: item.status === 'APPLIED' ? (item.application_date || now) : item.application_date,
    updated_at: now,
  };
  if (idx >= 0) list[idx] = record;
  else list.unshift(record);
  localStorage.setItem(APPS_KEY, JSON.stringify(list));
  addNotification(`Application updated: ${item.job_title}`, `Status set to ${item.status} at ${item.company}.`);
  return list;
}
export function deleteLocalApplication(id: string): ApplicationItem[] {
  const next = getLocalApplications().filter((a) => a.id !== id);
  localStorage.setItem(APPS_KEY, JSON.stringify(next));
  return next;
}

// Resume Intelligence (optional, local fallback supports .txt/.md or backend PDF/DOCX)
export function getLocalResumes(): ResumeProfile[] {
  try {
    return JSON.parse(localStorage.getItem(RESUME_KEY) || '[]');
  } catch {
    return [];
  }
}
export async function uploadResumeFile(file: File): Promise<ResumeProfile> {
  if (API_BASE && getToken()) {
    try {
      const fd = new FormData();
      fd.append('file', file);
      const res = await backendFetch<ResumeProfile>('/resumes/upload', { method: 'POST', body: fd });
      return { ...res, file_type: file.name.split('.').pop() || 'pdf', is_active: true, uploaded_at: new Date().toISOString() };
    } catch {
      // fall through
    }
  }
  const text = await file.text().catch(() => file.name);
  const skills = extractSkillsClient(text);
  const profile: ResumeProfile = {
    id: `res-${Date.now()}`,
    filename: file.name,
    file_type: file.name.split('.').pop()?.toLowerCase() || 'txt',
    summary: skills.length
      ? `Detected ${skills.length} skill(s) from ${file.name}. For full binary PDF/DOCX extraction, connect the FastAPI backend.`
      : `Stored ${file.name}. Paste resume text below or connect the FastAPI backend for full PDF/DOCX text extraction.`,
    explicit_skills: skills,
    inferred_skills: [],
    structured_profile: {
      word_count: text.split(/\s+/).filter(Boolean).length,
      sections_found: {
        education: /education|university|college|b\.tech|degree/i.test(text),
        experience: /experience|intern|developer|engineer/i.test(text),
        projects: /project/i.test(text),
        certifications: /certif/i.test(text),
      },
      has_metrics: /\d+%|\$\d+/.test(text),
    },
    is_active: true,
    uploaded_at: new Date().toISOString(),
  };
  const existing = getLocalResumes().map((r) => ({ ...r, is_active: false }));
  localStorage.setItem(RESUME_KEY, JSON.stringify([profile, ...existing]));
  return profile;
}
export function savePastedResumeText(label: string, text: string): ResumeProfile {
  const skills = extractSkillsClient(text);
  const profile: ResumeProfile = {
    id: `res-${Date.now()}`,
    filename: label || 'Pasted Resume',
    file_type: 'text',
    summary: `Extracted ${skills.length} explicit skill(s) from ${text.split(/\s+/).filter(Boolean).length} words.`,
    explicit_skills: skills,
    inferred_skills: [],
    structured_profile: {
      word_count: text.split(/\s+/).filter(Boolean).length,
      sections_found: {
        education: /education|university|college|b\.tech|degree/i.test(text),
        experience: /experience|intern|developer|engineer/i.test(text),
        projects: /project/i.test(text),
        certifications: /certif/i.test(text),
      },
      has_metrics: /\d+%|\$\d+/.test(text),
    },
    is_active: true,
    uploaded_at: new Date().toISOString(),
  };
  const existing = getLocalResumes().map((r) => ({ ...r, is_active: false }));
  localStorage.setItem(RESUME_KEY, JSON.stringify([profile, ...existing]));
  return profile;
}
export function deleteLocalResume(id: string): ResumeProfile[] {
  const next = getLocalResumes().filter((r) => r.id !== id);
  if (next.length && !next.some((r) => r.is_active)) next[0].is_active = true;
  localStorage.setItem(RESUME_KEY, JSON.stringify(next));
  return next;
}

// Notifications
export interface AppNotification {
  id: string;
  title: string;
  message: string;
  is_read: boolean;
  created_at: string;
}
export function getNotifications(): AppNotification[] {
  try {
    return JSON.parse(localStorage.getItem(NOTIFS_KEY) || '[]');
  } catch {
    return [];
  }
}
export function addNotification(title: string, message: string) {
  const list = getNotifications();
  list.unshift({ id: `n-${Date.now()}`, title, message, is_read: false, created_at: new Date().toISOString() });
  localStorage.setItem(NOTIFS_KEY, JSON.stringify(list.slice(0, 30)));
}
export function markAllNotificationsRead(): AppNotification[] {
  const list = getNotifications().map((n) => ({ ...n, is_read: true }));
  localStorage.setItem(NOTIFS_KEY, JSON.stringify(list));
  return list;
}

// AI Career Assistant
export async function askAssistant(message: string): Promise<{ reply: string; provider: string; jobs: Job[] }> {
  if (API_BASE) {
    try {
      const res = await backendFetch<{ reply: string; provider: string; referenced_jobs: Job[] }>('/assistant/chat', {
        method: 'POST',
        body: JSON.stringify({ message }),
      });
      return { reply: res.reply, provider: res.provider, jobs: res.referenced_jobs || [] };
    } catch {
      // fallback
    }
  }
  const low = message.toLowerCase();
  const stop = new Set(['find', 'show', 'me', 'jobs', 'job', 'for', 'in', 'with', 'remote', 'visa', 'skill', 'gap', 'compare', 'the', 'a', 'an', 'and', 'to', 'how', 'what', 'which', 'roles']);
  const tokens = low.split(/[^a-z0-9\+\.#]+/).filter((t) => t.length > 1 && !stop.has(t));
  const all = await loadLivePublicJobs(false);
  let matches = all.filter((j) => {
    if (low.includes('visa') && j.visa_sponsorship_status !== 'EXPLICITLY_MENTIONED') return false;
    if (low.includes('remote') && j.work_arrangement !== 'REMOTE') return false;
    if (!tokens.length) return true;
    const blob = `${j.title} ${j.company} ${j.country} ${j.category} ${j.skills.join(' ')} ${j.summary}`.toLowerCase();
    return tokens.some((t) => blob.includes(t));
  }).slice(0, 6);

  const resumeSkills = getLocalActiveResumeSkills();
  const lines: string[] = [];
  if (matches.length) {
    lines.push(`Found ${matches.length} matching live job(s) from verified public feeds:`);
    matches.forEach((j) => {
      lines.push(`• ${j.title} at ${j.company} (${j.location}) — ${j.salary_display || 'Salary undisclosed'} | Visa: ${j.visa_sponsorship_status === 'EXPLICITLY_MENTIONED' ? 'Explicitly stated' : 'Not stated'} | Source: ${j.sources.join(', ')}`);
    });
  } else {
    lines.push('No live jobs matched all of those exact constraints. Try broadening your keywords or checking the Discover Jobs page.');
  }

  if (low.includes('skill') || low.includes('gap') || low.includes('learn')) {
    const freq = new Map<string, number>();
    matches.forEach((j) => j.skills.forEach((s) => freq.set(s, (freq.get(s) || 0) + 1)));
    const top = Array.from(freq.entries()).sort((a, b) => b[1] - a[1]).map(([k]) => k).slice(0, 8);
    if (resumeSkills.length) {
      const missing = top.filter((s) => !resumeSkills.some((r) => r.toLowerCase() === s.toLowerCase()));
      lines.push(`\nSkill-Gap Check (from your active resume): Missing skills in these roles → ${missing.join(', ') || 'None detected!'}`);
    } else if (top.length) {
      lines.push(`\nTop skills across matching roles: ${top.join(', ')}. Add an optional resume in Resume Intelligence for personalized gap analysis.`);
    }
  }
  lines.push('\n(Evidence-based local assistant mode — all jobs come from real public APIs. Connect FastAPI + LLM_API_KEY for full generative responses.)');
  return { reply: lines.join('\n'), provider: 'evidence_based_local', jobs: matches };
}
