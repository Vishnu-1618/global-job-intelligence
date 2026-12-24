import { useEffect, useState } from 'react';
import { ExternalLink, Plus, Search, Trash2 } from 'lucide-react';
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
  const [q, setQ] = useState('');

  useEffect(() => {
    fetchJobs({ max_age_days: 365, page_size: 100 })
      .then((res) => setJobs(res.items))
      .finally(() => setLoading(false));
  }, []);

  const savedJobs = jobs.filter(
    (j) =>
      savedIds.includes(j.id)
      && (!q.trim() || j.title.toLowerCase().includes(q.toLowerCase()) || j.company.toLowerCase().includes(q.toLowerCase())),
  );

  const handleToggle = (id: string) => {
    toggleLocalSavedJob(id);
    setSavedIds(getLocalSavedIds());
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Saved Jobs</h1>
          <p className="text-sm text-slate-600 mt-0.5">
            {savedJobs.length} bookmarked job(s) ready to review or track.
          </p>
        </div>
        {savedIds.length > 0 && (
          <div className="glass-card rounded-xl px-3 py-1.5 flex items-center gap-2 sm:w-64">
            <Search className="w-4 h-4 text-slate-400" />
            <input
              value={q}
              onChange={(e) => setQ(e.target.value)}
              placeholder="Filter saved jobs..."
              className="flex-1 text-xs bg-transparent focus:outline-none"
            />
          </div>
        )}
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
  const [statusFilter, setStatusFilter] = useState('ALL');
  const [showAdd, setShowAdd] = useState(false);
  const [newTitle, setNewTitle] = useState('');
  const [newCompany, setNewCompany] = useState('');
  const [newUrl, setNewUrl] = useState('');
  const [newStatus, setNewStatus] = useState('APPLIED');

  const updateStatus = (app: ApplicationItem, status: string) => {
    setApps(upsertLocalApplication({ ...app, status }));
  };

  const updateNotes = (app: ApplicationItem, notes: string) => {
    setApps(upsertLocalApplication({ ...app, notes }));
  };

  const remove = (id: string) => {
    setApps(deleteLocalApplication(id));
  };

  const handleAddManual = (e: React.FormEvent) => {
    e.preventDefault();
    if (!newTitle.trim() || !newCompany.trim()) return;
    setApps(
      upsertLocalApplication({
        job_id: `manual-${Date.now()}`,
        job_title: newTitle.trim(),
        company: newCompany.trim(),
        status: newStatus,
        application_url: newUrl.trim() || undefined,
      }),
    );
    setNewTitle('');
    setNewCompany('');
    setNewUrl('');
    setShowAdd(false);
  };

  const filtered = statusFilter === 'ALL' ? apps : apps.filter((a) => a.status === statusFilter);
  const countBy = (st: string[]) => apps.filter((a) => st.includes(a.status)).length;

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Application Tracker</h1>
          <p className="text-sm text-slate-600 mt-0.5">
            Manually controlled tracking. Jobs are never marked as applied just by opening an external link.
          </p>
        </div>
        <button
          onClick={() => setShowAdd((s) => !s)}
          className="px-4 py-2 rounded-xl gradient-brand text-white text-xs font-semibold inline-flex items-center gap-1.5 self-start"
        >
          <Plus className="w-4 h-4" />
          Add Application
        </button>
      </div>

      {/* Summary KPI strip */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
        <div className="glass-card rounded-2xl p-3.5">
          <div className="text-xl font-bold text-slate-900">{apps.length}</div>
          <div className="text-[11px] text-slate-500 font-medium">Total Tracked</div>
        </div>
        <div className="glass-card rounded-2xl p-3.5">
          <div className="text-xl font-bold text-blue-700">{countBy(['APPLIED', 'ASSESSMENT'])}</div>
          <div className="text-[11px] text-slate-500 font-medium">Applied / Assessment</div>
        </div>
        <div className="glass-card rounded-2xl p-3.5">
          <div className="text-xl font-bold text-violet-700">{countBy(['INTERVIEW'])}</div>
          <div className="text-[11px] text-slate-500 font-medium">Interviews</div>
        </div>
        <div className="glass-card rounded-2xl p-3.5">
          <div className="text-xl font-bold text-emerald-700">{countBy(['SELECTED'])}</div>
          <div className="text-[11px] text-slate-500 font-medium">Offers / Selected</div>
        </div>
      </div>

      {showAdd && (
        <form onSubmit={handleAddManual} className="glass-card rounded-2xl p-4 grid grid-cols-1 sm:grid-cols-4 gap-3">
          <input
            value={newTitle}
            onChange={(e) => setNewTitle(e.target.value)}
            placeholder="Job title *"
            required
            className="px-3 py-2 rounded-xl border border-slate-200 text-xs"
          />
          <input
            value={newCompany}
            onChange={(e) => setNewCompany(e.target.value)}
            placeholder="Company *"
            required
            className="px-3 py-2 rounded-xl border border-slate-200 text-xs"
          />
          <input
            value={newUrl}
            onChange={(e) => setNewUrl(e.target.value)}
            placeholder="Application URL (optional)"
            className="px-3 py-2 rounded-xl border border-slate-200 text-xs"
          />
          <div className="flex gap-2">
            <select
              value={newStatus}
              onChange={(e) => setNewStatus(e.target.value)}
              className="flex-1 px-2.5 py-2 rounded-xl border border-slate-200 bg-white text-xs"
            >
              {STATUSES.map((s) => <option key={s} value={s}>{s.replace('_', ' ')}</option>)}
            </select>
            <button type="submit" className="px-3.5 py-2 rounded-xl gradient-brand text-white text-xs font-semibold">
              Save
            </button>
          </div>
        </form>
      )}

      {apps.length > 0 && (
        <div className="flex flex-wrap gap-1.5">
          {['ALL', 'INTERESTED', 'APPLIED', 'ASSESSMENT', 'INTERVIEW', 'SELECTED', 'REJECTED'].map((st) => (
            <button
              key={st}
              onClick={() => setStatusFilter(st)}
              className={`px-3 py-1 rounded-full text-[11px] font-semibold transition-colors ${
                statusFilter === st ? 'gradient-brand text-white' : 'bg-white border border-slate-200 text-slate-600 hover:bg-slate-50'
              }`}
            >
              {st.replace('_', ' ')}
            </button>
          ))}
        </div>
      )}

      {filtered.length === 0 ? (
        <div className="glass-card rounded-2xl p-10 text-center text-slate-500 text-sm">
          {apps.length === 0
            ? <>No tracked applications yet. Click <strong>Add Application</strong> or open a job detail page and click <strong>Mark as Applied</strong>.</>
            : `No applications with status ${statusFilter}.`}
        </div>
      ) : (
        <div className="space-y-3">
          {filtered.map((app) => (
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
