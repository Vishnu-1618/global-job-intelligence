import { useState } from 'react';
import { FileText, Trash2, Upload } from 'lucide-react';
import {
  deleteLocalResume,
  getLocalResumes,
  savePastedResumeText,
  uploadResumeFile,
} from '../services/api';
import type { ResumeProfile } from '../types';

export default function ResumePage() {
  const [resumes, setResumes] = useState<ResumeProfile[]>(getLocalResumes());
  const [pasteText, setPasteText] = useState('');
  const [msg, setMsg] = useState('');
  const [deepReport, setDeepReport] = useState<{
    completeness_score: number;
    graduation_year_detected?: string | null;
    recommended_roles: string[];
    missing_in_demand_skills: string[];
    ats_checks: { check: string; passed: boolean }[];
    notice: string;
  } | null>(null);

  const handleFile = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    await uploadResumeFile(file);
    setResumes(getLocalResumes());
    setMsg(`Processed "${file.name}". Skill match scores are now enabled across Discover Jobs!`);
  };

  const handlePaste = async () => {
    if (!pasteText.trim()) return;
    const text = pasteText.trim();
    savePastedResumeText('My Resume Profile', text);
    setResumes(getLocalResumes());
    setMsg('Resume skills extracted and activated for job compatibility scoring.');
    try {
      const apiBase = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/$/, '') || '';
      if (apiBase && text.length >= 20) {
        const r = await fetch(`${apiBase}/resumes/analyze-text`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ text }),
        });
        if (r.ok) {
          setDeepReport(await r.json());
        }
      }
    } catch {
      // keep local extraction active
    }
    setPasteText('');
  };

  const handleDelete = (id: string) => {
    setResumes(deleteLocalResume(id));
    setMsg('Resume deleted. General job discovery remains fully active.');
  };

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Resume Intelligence (Optional)</h1>
        <p className="text-sm text-slate-600 mt-0.5">
          Uploading a resume is always optional. Deleting it never disables global job discovery.
        </p>
      </div>

      {msg && (
        <div className="rounded-xl bg-blue-50 border border-blue-200 px-4 py-2.5 text-sm text-blue-800 font-medium">
          {msg}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <label className="glass-card rounded-2xl p-6 border-dashed border-2 border-blue-200 hover:border-blue-400 transition-colors cursor-pointer flex flex-col items-center justify-center text-center gap-2">
          <div className="w-12 h-12 rounded-2xl gradient-brand text-white flex items-center justify-center">
            <Upload className="w-6 h-6" />
          </div>
          <div className="font-semibold text-slate-900">Upload Resume File</div>
          <div className="text-xs text-slate-500">PDF, DOCX (via FastAPI backend) or TXT/MD directly in browser</div>
          <input type="file" accept=".pdf,.docx,.txt,.md" className="hidden" onChange={handleFile} />
        </label>

        <div className="glass-card rounded-2xl p-5 space-y-3">
          <div className="font-semibold text-slate-900 text-sm">Or Paste Resume Text for Instant Skill Matching</div>
          <textarea
            value={pasteText}
            onChange={(e) => setPasteText(e.target.value)}
            rows={4}
            placeholder="Paste your skills, projects, and experience here..."
            className="w-full p-3 rounded-xl border border-slate-200 text-xs focus:outline-none focus:ring-2 focus:ring-blue-500/30"
          />
          <button
            onClick={handlePaste}
            className="px-4 py-2 rounded-xl gradient-brand text-white text-sm font-semibold"
          >
            Extract Skills & Enable Matching
          </button>
        </div>
      </div>

      {deepReport && (
        <div className="glass-card rounded-2xl p-6 space-y-4 border-blue-200">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="font-semibold text-slate-900">Resume Completeness & Market Skill-Gap Report</h2>
              <p className="text-xs text-slate-500">{deepReport.notice}</p>
            </div>
            <div className="px-4 py-1.5 rounded-full gradient-brand text-white text-sm font-bold">
              {deepReport.completeness_score}% Complete
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
            <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200 space-y-1.5">
              <div className="font-semibold text-slate-800">ATS Readability Checks</div>
              {deepReport.ats_checks.map((c) => (
                <div key={c.check} className={c.passed ? 'text-emerald-700' : 'text-amber-700'}>
                  {c.passed ? '✓' : '○'} {c.check}
                </div>
              ))}
              {deepReport.graduation_year_detected && (
                <div className="pt-1 font-medium text-slate-700">Graduation year detected: {deepReport.graduation_year_detected}</div>
              )}
            </div>

            <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200 space-y-1.5">
              <div className="font-semibold text-slate-800">Recommended Fresher Roles</div>
              <ul className="list-disc pl-4 text-slate-700 space-y-1">
                {deepReport.recommended_roles.map((role) => <li key={role}>{role}</li>)}
              </ul>
            </div>

            <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200 space-y-1.5">
              <div className="font-semibold text-slate-800">Top Missing Market Skills</div>
              <div className="flex flex-wrap gap-1.5 pt-1">
                {deepReport.missing_in_demand_skills.length
                  ? deepReport.missing_in_demand_skills.map((s) => (
                      <span key={s} className="px-2 py-0.5 rounded-md bg-amber-50 text-amber-800 border border-amber-200 font-medium">{s}</span>
                    ))
                  : <span className="text-emerald-700">Strong overlap with top active job skills!</span>}
              </div>
            </div>
          </div>
        </div>
      )}

      <div className="space-y-3">
        <h2 className="font-semibold text-slate-900">Stored Resume Profiles ({resumes.length})</h2>
        {resumes.length === 0 ? (
          <div className="glass-card rounded-2xl p-8 text-center text-sm text-slate-500">
            No resume uploaded yet — you are currently browsing in <strong>Resume-Independent Mode</strong>.
          </div>
        ) : (
          resumes.map((r) => (
            <div key={r.id} className="glass-card rounded-2xl p-5 space-y-3">
              <div className="flex items-start justify-between gap-3">
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 rounded-xl bg-violet-50 text-violet-600 flex items-center justify-center">
                    <FileText className="w-5 h-5" />
                  </div>
                  <div>
                    <div className="font-semibold text-slate-900 flex items-center gap-2">
                      {r.filename}
                      {r.is_active && (
                        <span className="text-[10px] px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200 font-semibold">
                          ACTIVE
                        </span>
                      )}
                    </div>
                    <div className="text-xs text-slate-500">{r.summary}</div>
                  </div>
                </div>
                <button
                  onClick={() => handleDelete(r.id)}
                  className="p-2 rounded-xl border border-slate-200 text-rose-600 hover:bg-rose-50"
                  aria-label="Delete resume"
                >
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
              <div className="flex flex-wrap gap-1.5">
                {r.explicit_skills.map((s) => (
                  <span key={s} className="px-2.5 py-0.5 rounded-md bg-blue-50 text-blue-700 border border-blue-200 text-xs font-medium">
                    {s}
                  </span>
                ))}
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
