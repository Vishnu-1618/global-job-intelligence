import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, Building2, ExternalLink, Globe2, MapPin, Search } from 'lucide-react';
import JobCard from '../components/JobCard';
import { getLocalSavedIds, toggleLocalSavedJob } from '../services/api';
import type { Job } from '../types';

interface CompanyDetail {
  id: string;
  name: string;
  industry?: string | null;
  official_website?: string | null;
  career_page_url?: string | null;
  headquarters?: string | null;
  description?: string | null;
  source_attribution?: string | null;
  reviews_notice?: string;
  jobs: Job[];
}

const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/$/, '') || '';

export default function CompanyDetailPage() {
  const { id } = useParams<{ id: string }>();
  const [company, setCompany] = useState<CompanyDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [q, setQ] = useState('');
  const [savedIds, setSavedIds] = useState<string[]>(getLocalSavedIds());

  useEffect(() => {
    if (!id || !API_BASE) {
      setLoading(false);
      return;
    }
    setLoading(true);
    fetch(`${API_BASE}/companies/${encodeURIComponent(id)}`)
      .then((r) => (r.ok ? r.json() : null))
      .then(setCompany)
      .finally(() => setLoading(false));
  }, [id]);

  if (loading) {
    return (
      <div className="space-y-4">
        <div className="h-36 rounded-2xl bg-white/70 animate-pulse" />
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {[1, 2].map((i) => <div key={i} className="h-44 rounded-2xl bg-white/70 animate-pulse" />)}
        </div>
      </div>
    );
  }

  if (!company) {
    return (
      <div className="glass-card rounded-2xl p-10 text-center space-y-2">
        <p className="font-semibold text-slate-900">Company profile not found</p>
        <Link to="/companies" className="text-sm text-blue-600 font-medium hover:underline">
          ← Back to Companies
        </Link>
      </div>
    );
  }

  const activeJobs = company.jobs.filter((j) => j.availability_status === 'ACTIVE');
  const filteredJobs = activeJobs.filter((j) =>
    !q.trim()
    || j.title.toLowerCase().includes(q.toLowerCase())
    || j.location.toLowerCase().includes(q.toLowerCase())
    || j.category.toLowerCase().includes(q.toLowerCase()),
  );
  const locations = Array.from(new Set(activeJobs.map((j) => j.country).filter(Boolean)));
  const skills = Array.from(new Set(activeJobs.flatMap((j) => j.skills || []))).slice(0, 12);

  return (
    <div className="space-y-5">
      <Link to="/companies" className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-blue-600">
        <ArrowLeft className="w-4 h-4" />
        Back to Companies
      </Link>

      <div className="glass-card rounded-3xl p-6 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-4">
          <div className="flex items-start gap-4">
            <div className="w-14 h-14 rounded-2xl gradient-brand text-white flex items-center justify-center shrink-0 shadow-sm">
              <Building2 className="w-7 h-7" />
            </div>
            <div>
              <h1 className="text-2xl font-bold text-slate-900">{company.name}</h1>
              <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-slate-600 mt-1">
                <span>{company.industry || 'Industry not specified'}</span>
                {company.headquarters && (
                  <span className="inline-flex items-center gap-1">
                    <MapPin className="w-3.5 h-3.5" />
                    {company.headquarters}
                  </span>
                )}
                {locations.length > 0 && (
                  <span className="inline-flex items-center gap-1">
                    <Globe2 className="w-3.5 h-3.5" />
                    Hiring in: {locations.join(', ')}
                  </span>
                )}
              </div>
              {company.source_attribution && (
                <div className="text-[11px] text-slate-500 mt-1">{company.source_attribution}</div>
              )}
            </div>
          </div>

          <div className="flex flex-wrap gap-2 shrink-0">
            {company.official_website && (
              <a
                href={company.official_website}
                target="_blank"
                rel="noopener noreferrer"
                className="px-3.5 py-2 rounded-xl bg-white border border-slate-200 text-xs font-semibold text-slate-700 hover:bg-slate-50 inline-flex items-center gap-1.5"
              >
                Website <ExternalLink className="w-3.5 h-3.5" />
              </a>
            )}
            {company.career_page_url && (
              <a
                href={company.career_page_url}
                target="_blank"
                rel="noopener noreferrer"
                className="px-3.5 py-2 rounded-xl gradient-brand text-white text-xs font-semibold inline-flex items-center gap-1.5"
              >
                Careers Page <ExternalLink className="w-3.5 h-3.5" />
              </a>
            )}
          </div>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 pt-2">
          <div className="rounded-xl bg-slate-50 border border-slate-200 p-3">
            <div className="text-xl font-bold text-blue-700">{activeJobs.length}</div>
            <div className="text-[11px] text-slate-500 font-medium">Active Fresher Jobs</div>
          </div>
          <div className="rounded-xl bg-slate-50 border border-slate-200 p-3">
            <div className="text-xl font-bold text-violet-700">
              {activeJobs.filter((j) => j.experience_level === 'INTERNSHIP').length}
            </div>
            <div className="text-[11px] text-slate-500 font-medium">Internships</div>
          </div>
          <div className="rounded-xl bg-slate-50 border border-slate-200 p-3">
            <div className="text-xl font-bold text-emerald-700">
              {activeJobs.filter((j) => j.experience_level !== 'INTERNSHIP').length}
            </div>
            <div className="text-[11px] text-slate-500 font-medium">Full-Time / Apprentice</div>
          </div>
          <div className="rounded-xl bg-slate-50 border border-slate-200 p-3">
            <div className="text-xl font-bold text-slate-800">{locations.length}</div>
            <div className="text-[11px] text-slate-500 font-medium">Countries / Regions</div>
          </div>
        </div>

        {skills.length > 0 && (
          <div className="flex flex-wrap items-center gap-1.5 text-xs pt-1">
            <span className="font-semibold text-slate-600 mr-1">Skills requested:</span>
            {skills.map((s) => (
              <Link
                key={s}
                to={`/jobs?q=${encodeURIComponent(s)}`}
                className="px-2.5 py-0.5 rounded-full bg-blue-50 text-blue-700 border border-blue-200 hover:bg-blue-100"
              >
                {s}
              </Link>
            ))}
          </div>
        )}

        {company.reviews_notice && (
          <p className="text-[11px] text-slate-500">{company.reviews_notice}</p>
        )}
      </div>

      <div className="glass-card rounded-2xl p-3 flex items-center gap-2">
        <Search className="w-4 h-4 text-slate-400 ml-2" />
        <input
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder={`Filter ${activeJobs.length} active roles at ${company.name}...`}
          className="flex-1 py-1.5 text-sm bg-transparent focus:outline-none"
        />
      </div>

      {filteredJobs.length === 0 ? (
        <div className="glass-card rounded-2xl p-10 text-center text-sm text-slate-500">
          No matching active fresher roles currently listed for {company.name}.
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {filteredJobs.map((j) => (
            <JobCard
              key={j.id}
              job={j}
              isSaved={savedIds.includes(j.id)}
              onToggleSave={(jid) => {
                toggleLocalSavedJob(jid);
                setSavedIds(getLocalSavedIds());
              }}
            />
          ))}
        </div>
      )}
    </div>
  );
}
