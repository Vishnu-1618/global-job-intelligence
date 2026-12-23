import { Link } from 'react-router-dom';
import { Bookmark, BookmarkCheck, Building2, Calendar, DollarSign, MapPin } from 'lucide-react';
import type { Job } from '../types';
import { SourceBadge, VerificationBadge, VisaBadge } from './Badges';

interface Props {
  job: Job;
  isSaved: boolean;
  onToggleSave: (id: string) => void;
}

function formatDate(iso?: string | null) {
  if (!iso) return 'Date not stated';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return 'Date not stated';
  const days = Math.floor((Date.now() - d.getTime()) / 86400_000);
  if (days <= 0) return 'Today';
  if (days === 1) return '1d ago';
  if (days < 30) return `${days}d ago`;
  return d.toLocaleDateString();
}

export default function JobCard({ job, isSaved, onToggleSave }: Props) {
  return (
    <div className="glass-card rounded-2xl p-5 hover:shadow-md hover:border-blue-200 transition-all flex flex-col gap-3">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <Link
            to={`/jobs/${encodeURIComponent(job.id)}`}
            className="text-base font-semibold text-slate-900 hover:text-blue-600 transition-colors line-clamp-1"
          >
            {job.title}
          </Link>
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-slate-600 mt-1">
            <span className="inline-flex items-center gap-1 font-medium text-slate-800">
              <Building2 className="w-3.5 h-3.5 text-slate-400" />
              {job.company}
            </span>
            <span className="inline-flex items-center gap-1">
              <MapPin className="w-3.5 h-3.5 text-slate-400" />
              {job.location}
            </span>
            <span className="inline-flex items-center gap-1">
              <Calendar className="w-3.5 h-3.5 text-slate-400" />
              {formatDate(job.posting_date)}
            </span>
          </div>
        </div>

        <button
          onClick={() => onToggleSave(job.id)}
          className={`p-2 rounded-xl border transition-colors shrink-0 ${
            isSaved
              ? 'bg-blue-50 border-blue-200 text-blue-600'
              : 'bg-white border-slate-200 text-slate-400 hover:text-blue-600 hover:border-blue-200'
          }`}
          aria-label={isSaved ? 'Remove from saved jobs' : 'Save job'}
        >
          {isSaved ? <BookmarkCheck className="w-4 h-4" /> : <Bookmark className="w-4 h-4" />}
        </button>
      </div>

      <p className="text-xs text-slate-600 line-clamp-2 leading-relaxed">{job.summary}</p>

      <div className="flex flex-wrap items-center gap-1.5">
        <VerificationBadge status={job.verification_status} />
        <VisaBadge status={job.visa_sponsorship_status} />
        {job.fresher_eligible && (
          <span
            className="px-2 py-0.5 rounded-full text-[11px] font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200"
            title={job.fresher_reason || 'Suitable for freshers / entry-level applicants'}
          >
            ★ {job.experience_label || 'Fresher Eligible'}
          </span>
        )}
        {!job.fresher_eligible && job.experience_label && (
          <span className="px-2 py-0.5 rounded-full text-[11px] font-medium bg-slate-100 text-slate-600">
            {job.experience_label}
          </span>
        )}
        {job.location_tier === 'TAMIL_NADU' && (
          <span className="px-2 py-0.5 rounded-full text-[11px] font-semibold bg-orange-50 text-orange-700 border border-orange-200">
            Tamil Nadu Priority
          </span>
        )}
        {job.location_tier === 'INDIA' && (
          <span className="px-2 py-0.5 rounded-full text-[11px] font-semibold bg-orange-50 text-orange-700 border border-orange-200">
            India-Based
          </span>
        )}
        <span className="px-2 py-0.5 rounded-full text-[11px] font-medium bg-slate-100 text-slate-700">
          {job.work_arrangement}
        </span>
        <span className="px-2 py-0.5 rounded-full text-[11px] font-medium bg-indigo-50 text-indigo-700">
          {job.category}
        </span>
        {job.listing_language && job.listing_language !== 'en' && (
          <span
            className="px-2 py-0.5 rounded-full text-[11px] font-medium bg-amber-50 text-amber-800 border border-amber-200"
            title="Original employer posting language preserved"
          >
            Listing: {job.listing_language.toUpperCase()}
          </span>
        )}
        {job.salary_display && (
          <span className="inline-flex items-center gap-0.5 px-2 py-0.5 rounded-full text-[11px] font-medium bg-emerald-50 text-emerald-700 border border-emerald-200">
            <DollarSign className="w-3 h-3" />
            {job.salary_display}
          </span>
        )}
        {job.compatibility?.available && job.compatibility.score !== null && (
          <span className="px-2 py-0.5 rounded-full text-[11px] font-semibold gradient-brand text-white">
            {job.compatibility.score}% Skill Match
          </span>
        )}
      </div>

      <div className="pt-2 border-t border-slate-100 flex items-center justify-between gap-2 flex-wrap">
        <div className="flex items-center gap-1.5 flex-wrap">
          {job.sources.map((s) => (
            <SourceBadge key={s} name={s} />
          ))}
          {job.source_count > 1 && (
            <span className="text-[11px] text-slate-500 font-medium">
              ({job.source_count} sources consolidated)
            </span>
          )}
        </div>
        <Link
          to={`/jobs/${encodeURIComponent(job.id)}`}
          className="text-xs font-semibold text-blue-600 hover:text-violet-600 transition-colors"
        >
          View Intelligence →
        </Link>
      </div>
    </div>
  );
}
