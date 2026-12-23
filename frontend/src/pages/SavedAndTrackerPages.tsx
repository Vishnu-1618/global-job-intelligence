import { useEffect, useState } from 'react';
import { ExternalLink, Trash2 } from 'lucide-react';
import JobCard from '../components/JobCard';
import {
  deleteLocalApplication,
  fetchJobs,
  getLocalApplications,
  getLocalSavedIds,
  toggleLocalSavedJob,
  upsertLocalApplication,
} from '../services/api';
import type { ApplicationItem, Job } from '../types';

const STATUSES = [
  'SAVED', 'INTERESTED', 'PLANNED', 'APPLIED', 'ASSESSMENT',
  'INTERVIEW', 'SELECTED', 'REJECTED', 'WITHDRAWN', 'NO_RESPONSE',
];

export function SavedJobsPage() {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [savedIds, setSavedIds] = useState<string[]>(getLocalSavedIds());
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchJobs({ max_age_days: 365 })
      .then((res) => setJobs(res.items))
      .finally(() => setLoading(false));
  }, []);

  const savedJobs = jobs.filter((j) => savedIds.includes(j.id));

  const handleToggle = (id: string) => {
    toggleLocalSavedJob(id);
    setSavedIds(getLocalSavedIds());
  };

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Saved Jobs</h1>
        <p className="text-sm text-slate-600 mt-0.5">
          {savedJobs.length} bookmarked job(s) ready to review or track.
        </p>
      </div>
      {loading ? (
        <div className="h-40 rounded-2xl bg-white/70 animate-pulse" />
      ) : savedJobs.length === 0 ? (
        <div className="glass-card rounded-2xl p-10 text-center text-slate-500 text-sm">
          No saved jobs yet. Click the bookmark icon on any job card to save it here.
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {savedJobs.map((j) => (
            <JobCard key={j.id} job={j} isSaved={true} onToggleSave={handleToggle} />
          ))}
        </div>
      )}
    </div>
  );
}

export function ApplicationsPage() {
  const [apps, setApps] = useState<ApplicationItem[]>(getLocalApplications());

  const updateStatus = (app: ApplicationItem, status: string) => {
    setApps(upsertLocalApplication({ ...app, status }));
  };

  const updateNotes = (app: ApplicationItem, notes: string) => {
    setApps(upsertLocalApplication({ ...app, notes }));
  };

  const remove = (id: string) => {
    setApps(deleteLocalApplication(id));
  };

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Application Tracker</h1>
        <p className="text-sm text-slate-600 mt-0.5">
          Manually controlled tracking. Jobs are never marked as applied just by opening an external link.
        </p>
      </div>

      {apps.length === 0 ? (
        <div className="glass-card rounded-2xl p-10 text-center text-slate-500 text-sm">
          No tracked applications yet. Open a job detail page and click <strong>Mark as Applied</strong> after submitting externally.
        </div>
      ) : (
        <div className="space-y-3">
          {apps.map((app) => (
            <div key={app.id} className="glass-card rounded-2xl p-5 flex flex-col gap-3">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <div>
                  <div className="font-semibold text-slate-900">{app.job_title}</div>
                  <div className="text-xs text-slate-500 mt-0.5">
                    {app.company}
                    {app.application_date ? ` • Applied ${new Date(app.application_date).toLocaleDateString()}` : ''}
                  </div>
                </div>
                <div className="flex items-center gap-2 flex-wrap">
                  <select
                    value={app.status}
                    onChange={(e) => updateStatus(app, e.target.value)}
                    className="px-3 py-1.5 rounded-xl border border-slate-200 bg-white text-xs font-semibold text-slate-700"
                  >
                    {STATUSES.map((s) => (
                      <option key={s} value={s}>{s.replace('_', ' ')}</option>
                    ))}
                  </select>
                  {app.application_url && (
                    <a
                      href={app.application_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="p-2 rounded-xl border border-slate-200 hover:bg-blue-50 text-blue-600"
                      aria-label="Open application link"
                    >
                      <ExternalLink className="w-4 h-4" />
                    </a>
                  )}
                  <button
                    onClick={() => remove(app.id)}
                    className="p-2 rounded-xl border border-slate-200 hover:bg-rose-50 text-rose-600"
                    aria-label="Delete application record"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              </div>
              <input
                defaultValue={app.notes || ''}
                onBlur={(e) => updateNotes(app, e.target.value)}
                placeholder="Add personal notes, interview date, or follow-up reminder..."
                className="w-full px-3 py-2 rounded-xl bg-slate-50 border border-slate-200 text-xs focus:outline-none focus:ring-2 focus:ring-blue-500/20"
              />
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
