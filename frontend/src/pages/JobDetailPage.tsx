import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  ArrowLeft,
  Bookmark,
  BookmarkCheck,
  Building2,
  CheckCircle2,
  ExternalLink,
  Globe2,
  MapPin,
  ShieldAlert,
} from 'lucide-react';
import { SourceBadge, VerificationBadge, VisaBadge } from '../components/Badges';
import {
  fetchJobById,
  getLocalSavedIds,
  toggleLocalSavedJob,
  upsertLocalApplication,
} from '../services/api';
import type { Job } from '../types';

export default function JobDetailPage() {
  const { id } = useParams<{ id: string }>();
  const [job, setJob] = useState<Job | null>(null);
  const [loading, setLoading] = useState(true);
  const [savedIds, setSavedIds] = useState<string[]>(getLocalSavedIds());
  const [appliedMsg, setAppliedMsg] = useState('');
  const [translation, setTranslation] = useState<{ text: string | null; notice: string; cached?: boolean; provider?: string } | null>(null);
  const [translating, setTranslating] = useState(false);

  const handleTranslate = async () => {
    if (!job || translating) return;
    setTranslating(true);
    try {
      const apiBase = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/$/, '') || '';
      const r = await fetch(`${apiBase}/jobs/${encodeURIComponent(job.id)}/translate`, { method: 'POST' });
      const data = await r.json();
      setTranslation({ text: data.text, notice: data.notice, cached: data.cached, provider: data.provider });
    } catch {
      setTranslation({ text: null, notice: 'Inline translation request failed. Original employer description is preserved below.' });
    } finally {
      setTranslating(false);
    }
  };

  useEffect(() => {
    if (!id) return;
    setLoading(true);
    fetchJobById(decodeURIComponent(id))
      .then((res) => setJob(res))
      .finally(() => setLoading(false));
  }, [id]);

  if (loading) return <div className="h-64 rounded-2xl bg-white/70 animate-pulse" />;
  if (!job) {
    return (
      <div className="glass-card rounded-2xl p-8 text-center">
        <p className="font-semibold text-slate-900">Job not found</p>
        <Link to="/jobs" className="text-sm text-blue-600 font-medium mt-2 inline-block">
          ← Back to Discover Jobs
        </Link>
      </div>
    );
  }

  const isSaved = savedIds.includes(job.id);
  const handleSave = () => {
    toggleLocalSavedJob(job.id);
    setSavedIds(getLocalSavedIds());
  };

  const handleMarkApplied = () => {
    upsertLocalApplication({
      job_id: job.id,
      job_title: job.title,
      company: job.company,
      status: 'APPLIED',
      application_url: job.primary_application_url,
    });
    setAppliedMsg('Recorded in Application Tracker as APPLIED.');
  };

  return (
    <div className="space-y-5">
      <Link to="/jobs" className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-blue-600">
        <ArrowLeft className="w-4 h-4" />
        Back to Discover Jobs
      </Link>

      <div className="glass-card rounded-3xl p-6 space-y-5">
        <div className="flex flex-col md:flex-row md:items-start justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-slate-900">{job.title}</h1>
            <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-slate-600 mt-2">
              <span className="inline-flex items-center gap-1.5 font-semibold text-slate-800">
                <Building2 className="w-4 h-4 text-slate-400" />
                {job.company}
              </span>
              <span className="inline-flex items-center gap-1.5">
                <MapPin className="w-4 h-4 text-slate-400" />
                {job.location} ({job.country})
              </span>
              <span className="inline-flex items-center gap-1.5">
                <Globe2 className="w-4 h-4 text-slate-400" />
                {job.work_arrangement} • {job.employment_type.replace('_', ' ')}
              </span>
            </div>
            <div className="flex flex-wrap items-center gap-2 mt-3">
              <VerificationBadge status={job.verification_status} />
              <VisaBadge status={job.visa_sponsorship_status} />
              {job.sources.map((s) => (
                <SourceBadge key={s} name={s} />
              ))}
            </div>
          </div>

          <div className="flex flex-wrap gap-2 shrink-0">
            <button
              onClick={handleSave}
              className={`px-4 py-2 rounded-xl border text-sm font-medium inline-flex items-center gap-1.5 ${
                isSaved ? 'bg-blue-50 border-blue-200 text-blue-700' : 'bg-white border-slate-200 text-slate-700 hover:bg-slate-50'
              }`}
            >
              {isSaved ? <BookmarkCheck className="w-4 h-4" /> : <Bookmark className="w-4 h-4" />}
              {isSaved ? 'Saved' : 'Save'}
            </button>
            <a
              href={job.primary_application_url}
              target="_blank"
              rel="noopener noreferrer"
              className="px-4 py-2 rounded-xl gradient-brand text-white text-sm font-semibold inline-flex items-center gap-1.5 shadow-sm"
            >
              Open Original Listing
              <ExternalLink className="w-4 h-4" />
            </a>
            <button
              onClick={handleMarkApplied}
              className="px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white text-sm font-semibold inline-flex items-center gap-1.5"
            >
              <CheckCircle2 className="w-4 h-4" />
              Mark as Applied
            </button>
          </div>
        </div>

        <p className="text-[11px] text-slate-500">
          Human control policy: Opening the original external link does <strong>not</strong> mark this job as applied. Click <strong>Mark as Applied</strong> after you submit externally.
        </p>
        {appliedMsg && (
          <div className="rounded-xl bg-emerald-50 border border-emerald-200 px-4 py-2.5 text-sm text-emerald-800 font-medium">
            {appliedMsg}
          </div>
        )}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        {/* Main Description */}
        <div className="lg:col-span-2 space-y-5">
          {job.compatibility?.available && (
            <div className="glass-card rounded-2xl p-5 border-blue-200">
              <div className="flex items-center justify-between mb-2">
                <h2 className="font-semibold text-slate-900">Resume Compatibility Analysis</h2>
                <span className="px-3 py-1 rounded-full gradient-brand text-white text-xs font-bold">
                  {job.compatibility.score}% Match
                </span>
              </div>
              <p className="text-xs text-slate-600 mb-3">{job.compatibility.explanation}</p>
              <div className="grid sm:grid-cols-2 gap-3 text-xs">
                <div>
                  <div className="font-semibold text-emerald-700 mb-1">Matched Skills</div>
                  <div className="flex flex-wrap gap-1">
                    {job.compatibility.matched_skills.length
                      ? job.compatibility.matched_skills.map((s) => (
                          <span key={s} className="px-2 py-0.5 rounded-md bg-emerald-50 text-emerald-700 border border-emerald-200">{s}</span>
                        ))
                      : <span className="text-slate-400">None directly matched</span>}
                  </div>
                </div>
                <div>
                  <div className="font-semibold text-amber-700 mb-1">Missing Skills (Gap)</div>
                  <div className="flex flex-wrap gap-1">
                    {job.compatibility.missing_skills.length
                      ? job.compatibility.missing_skills.map((s) => (
                          <span key={s} className="px-2 py-0.5 rounded-md bg-amber-50 text-amber-700 border border-amber-200">{s}</span>
                        ))
                      : <span className="text-slate-400">No gaps detected</span>}
                  </div>
                </div>
              </div>
            </div>
          )}

          <div className="glass-card rounded-2xl p-6 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="font-semibold text-slate-900">Job Description</h2>
              {job.listing_language && job.listing_language !== 'en' && (
                <button
                  onClick={handleTranslate}
                  disabled={translating}
                  className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl gradient-brand text-white text-xs font-semibold shadow-sm hover:opacity-95 disabled:opacity-60 transition-opacity"
                >
                  {translating ? 'Translating...' : `Translate ${job.listing_language.toUpperCase()} → English`}
                </button>
              )}
            </div>
            {translation && (
              <div className="rounded-xl bg-blue-50 border border-blue-200 p-4 space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] font-semibold text-blue-800">
                  <span>English Translation {translation.cached ? '(Cached)' : '(Machine / AI-Translated)'}</span>
                  {translation.provider && <span className="text-blue-600">{translation.provider}</span>}
                </div>
                <p className="text-[11px] text-blue-700">{translation.notice}</p>
                {translation.text && (
                  <div className="text-sm text-slate-800 whitespace-pre-line leading-relaxed pt-1 border-t border-blue-200/70">
                    {translation.text}
                  </div>
                )}
              </div>
            )}
            {job.listing_language && job.listing_language !== 'en' && (
              <div className="rounded-xl bg-amber-50/70 border border-amber-200 px-3.5 py-2 text-xs text-amber-900">
                Original employer posting is in <strong>{job.listing_language.toUpperCase()}</strong> and is preserved verbatim below (company names, locations, and URLs are never altered).
              </div>
            )}
            <div className="text-sm text-slate-700 whitespace-pre-line leading-relaxed">
              {job.description || job.summary}
            </div>
          </div>

          <div className="glass-card rounded-2xl p-6 space-y-3">
            <h2 className="font-semibold text-slate-900">Cover Letter & Interview Prep</h2>
            <p className="text-xs text-slate-600">
              Tailored draft and interview checklist generated strictly from this job's extracted requirements. Always personalize before sending.
            </p>
            <div className="grid sm:grid-cols-2 gap-3 text-xs">
              <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200 space-y-1.5">
                <div className="font-semibold text-slate-800">Cover Letter Starter</div>
                <p className="text-slate-600 whitespace-pre-line leading-relaxed">
                  {`Dear Hiring Team at ${job.company},\n\nI am applying for the ${job.title} role (${job.location}). My experience connects with ${job.skills.slice(0, 4).join(', ') || job.category}, and I look forward to contributing to your team.\n\nBest regards,\n[Your Name]`}
                </p>
              </div>
              <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200 space-y-1.5">
                <div className="font-semibold text-slate-800">Interview Focus Checklist</div>
                <ul className="list-disc pl-4 text-slate-600 space-y-1">
                  <li>Prepare STAR examples for: {job.skills.slice(0, 4).join(', ') || job.category}</li>
                  <li>Review {job.company}'s products & open roles</li>
                  <li>Confirm work mode ({job.work_arrangement}) and visa/location details</li>
                </ul>
              </div>
            </div>
          </div>
        </div>

        {/* Intelligence Sidebar */}
        <div className="space-y-5">
          <div className="glass-card rounded-2xl p-5 space-y-2">
            <h3 className="font-semibold text-slate-900 text-sm">Salary Intelligence</h3>
            {job.salary ? (
              <>
                <div className="text-lg font-bold text-emerald-700">{job.salary.display}</div>
                <div className="text-[11px] font-medium px-2 py-0.5 rounded bg-emerald-50 text-emerald-700 inline-block">
                  {job.salary.salary_type.replace(/_/g, ' ')}
                </div>
                <p className="text-xs text-slate-500 mt-1">{job.salary.evidence_note}</p>
              </>
            ) : (
              <p className="text-xs text-slate-500">
                Salary not disclosed by employer. No estimate is fabricated without sufficient comparable market data.
              </p>
            )}
          </div>

          <div className="glass-card rounded-2xl p-5 space-y-2">
            <h3 className="font-semibold text-slate-900 text-sm">International & Visa Evidence</h3>
            <div className="text-xs text-slate-700">
              <strong>Status:</strong> {job.international_eligibility}
            </div>
            {job.visa_evidence && <p className="text-xs text-violet-700 bg-violet-50 p-2 rounded-lg">{job.visa_evidence}</p>}
            {job.relocation_evidence && <p className="text-xs text-blue-700 bg-blue-50 p-2 rounded-lg">{job.relocation_evidence}</p>}
            <div className="text-xs text-slate-600">
              <strong>Languages:</strong> {job.language_requirements.join(', ') || 'Not stated'}
            </div>
          </div>

          <div className="glass-card rounded-2xl p-5 space-y-2">
            <h3 className="font-semibold text-slate-900 text-sm flex items-center gap-1.5">
              <ShieldAlert className="w-4 h-4 text-blue-600" />
              Verification Evidence
            </h3>
            <p className="text-xs text-slate-600">{job.verification?.explanation}</p>
            <ul className="space-y-1 text-xs text-slate-700 list-disc pl-4">
              {(job.verification?.evidence || []).map((e, i) => (
                <li key={i}>{e}</li>
              ))}
            </ul>
            {(job.verification?.risk_indicators || []).length > 0 && (
              <ul className="space-y-1 text-xs text-rose-700 list-disc pl-4 pt-1">
                {job.verification!.risk_indicators.map((r, i) => (
                  <li key={i}>{r}</li>
                ))}
              </ul>
            )}
          </div>

          <div className="glass-card rounded-2xl p-5 space-y-2">
            <h3 className="font-semibold text-slate-900 text-sm">Extracted Skills</h3>
            <div className="flex flex-wrap gap-1.5">
              {job.skills.length ? (
                job.skills.map((s) => (
                  <span key={s} className="px-2 py-0.5 rounded-md bg-slate-100 text-slate-700 text-xs font-medium">{s}</span>
                ))
              ) : (
                <span className="text-xs text-slate-400">No structured skills extracted</span>
              )}
            </div>
          </div>

          <div className="glass-card rounded-2xl p-5 space-y-2">
            <h3 className="font-semibold text-slate-900 text-sm">Original Source Records ({job.source_records?.length || 1})</h3>
            {(job.source_records || []).map((sr) => (
              <a
                key={sr.id}
                href={sr.original_url}
                target="_blank"
                rel="noopener noreferrer"
                className="flex items-center justify-between p-2.5 rounded-xl bg-slate-50 hover:bg-blue-50 border border-slate-200 text-xs transition-colors"
              >
                <div>
                  <div className="font-semibold text-slate-800">{sr.source_name}</div>
                  <div className="text-slate-500">{sr.original_location || 'Global'}</div>
                </div>
                <ExternalLink className="w-3.5 h-3.5 text-blue-600" />
              </a>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
