import { useEffect, useState } from 'react';
import { Copy, FileText, Trash2, Upload } from 'lucide-react';
import {
  deleteLocalResume,
  fetchJobs,
  getLocalResumes,
  savePastedResumeText,
  uploadResumeFile,
} from '../services/api';
import type { Job, ResumeProfile } from '../types';

const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/$/, '') || '';

export default function ResumePage() {
  const [resumes, setResumes] = useState<ResumeProfile[]>(getLocalResumes());
  const [pasteText, setPasteText] = useState('');
  const [activeText, setActiveText] = useState('');
  const [msg, setMsg] = useState('');
  const [jobsList, setJobsList] = useState<Job[]>([]);
  const [selectedJobId, setSelectedJobId] = useState('');
  const [compareResult, setCompareResult] = useState<{
    job_title: string;
    company: string;
    compatibility: { score: number | null; matched_skills: string[]; missing_skills: string[]; explanation: string };
    suggestions: string[];
    improved_summary_draft: string;
    notice: string;
  } | null>(null);
  const [comparing, setComparing] = useState(false);
  const [rankedMatches, setRankedMatches] = useState<{
    embedding_backend: string;
    is_semantic: boolean;
    notice: string;
    items: (Job & { semantic_match?: { match_score: number; matched_skills: string[]; missing_skills: string[]; explanation: string } })[];
  } | null>(null);
  const [rankingBusy, setRankingBusy] = useState(false);

  const handleRankFresherJobs = async () => {
    const text = (pasteText.trim() || activeText.trim());
    if (text.length < 20 || !API_BASE) {
      setMsg('Paste your resume text (at least 20 characters) above to rank matching fresher jobs.');
      return;
    }
    setRankingBusy(true);
    try {
      const r = await fetch(`${API_BASE}/jobs/semantic-match`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ resume_text: text, limit: 6 }),
      });
      if (r.ok) {
        setRankedMatches(await r.json());
      }
    } finally {
      setRankingBusy(false);
    }
  };

  const [deepReport, setDeepReport] = useState<{
    completeness_score: number;
    graduation_year_detected?: string | null;
    recommended_roles: string[];
    missing_in_demand_skills: string[];
    ats_checks: { check: string; passed: boolean }[];
    notice: string;
  } | null>(null);

  useEffect(() => {
    fetchJobs({ page: 1, page_size: 40, max_age_days: 365, sort: 'fresher_first' })
      .then((res) => {
        setJobsList(res.items);
        if (res.items.length > 0) setSelectedJobId(res.items[0].id);
      })
      .catch(() => {});
  }, []);

  const handleFile = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    await uploadResumeFile(file);
    setResumes(getLocalResumes());
    setMsg(`Processed "${file.name}". Skill match scores are now enabled across Find Jobs!`);
  };

  const handlePaste = async () => {
    const text = pasteText.trim();
    if (!text) return;
    setActiveText(text);
    savePastedResumeText('My Resume Profile', text);
    setResumes(getLocalResumes());
    setMsg('Resume skills extracted and activated for job compatibility scoring.');
    try {
      if (API_BASE && text.length >= 20) {
        const r = await fetch(`${API_BASE}/resumes/analyze-text`, {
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
  };

  const handleCompareJob = async () => {
    const text = (pasteText.trim() || activeText.trim());
    if (!selectedJobId || text.length < 20) {
      setMsg('Paste your resume text (at least 20 characters) above before comparing with a job.');
      return;
    }
    setComparing(true);
    try {
      const r = await fetch(`${API_BASE}/resumes/compare-job`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ resume_text: text, job_id: selectedJobId }),
      });
      if (r.ok) {
        setCompareResult(await r.json());
      }
    } finally {
      setComparing(false);
    }
  };

  const handleDelete = (id: string) => {
    setResumes(deleteLocalResume(id));
    setMsg('Resume deleted. General fresher job discovery remains fully active.');
  };

  const copySummary = () => {
    if (!compareResult?.improved_summary_draft) return;
    navigator.clipboard.writeText(compareResult.improved_summary_draft);
    setMsg('Improved summary draft copied to clipboard.');
  };

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Resume Intelligence (Optional)</h1>
        <p className="text-sm text-slate-600 mt-0.5">
          Transparent ATS readability checks, skill-gap comparison against real fresher jobs, and truthful summary drafting. Never fabricates experience.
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
          <div className="font-semibold text-slate-900 text-sm">Or Paste Resume Text for Full Analysis & Job Comparison</div>
          <textarea
            value={pasteText}
            onChange={(e) => setPasteText(e.target.value)}
            rows={5}
            placeholder="Paste your education, skills, projects, certifications, and internships here..."
            className="w-full p-3 rounded-xl border border-slate-200 text-xs focus:outline-none focus:ring-2 focus:ring-blue-500/30"
          />
          <div className="flex flex-wrap gap-2">
            <button
              onClick={handlePaste}
              className="px-4 py-2 rounded-xl gradient-brand text-white text-sm font-semibold"
            >
              Analyze Resume & Extract Skills
            </button>
            <button
              onClick={handleRankFresherJobs}
              disabled={rankingBusy}
              className="px-4 py-2 rounded-xl bg-slate-900 text-white text-sm font-semibold disabled:opacity-50"
            >
              {rankingBusy ? 'Matching...' : 'Find Top Matching Jobs'}
            </button>
          </div>
        </div>
      </div>

      {rankedMatches && (
        <div className="glass-card rounded-2xl p-5 space-y-3 border-emerald-200">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="font-semibold text-slate-900 text-sm">Top Matching Fresher Jobs (384-dim Hybrid Ranking)</h2>
              <p className="text-xs text-slate-500">{rankedMatches.notice}</p>
            </div>
            <span className="text-[10px] px-2.5 py-0.5 rounded-full bg-slate-100 text-slate-700 font-semibold border border-slate-200">
              {rankedMatches.is_semantic ? 'Neural MiniLM' : 'Lexical Hash 384d'} • {rankedMatches.embedding_backend}
            </span>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
            {rankedMatches.items.map((j) => (
              <a
                key={j.id}
                href={`/jobs/${encodeURIComponent(j.id)}`}
                className="block rounded-xl bg-slate-50 border border-slate-200 hover:border-blue-300 p-3.5 space-y-1.5 transition-colors"
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="font-semibold text-slate-900">{j.title}</div>
                  <span className="px-2 py-0.5 rounded-full bg-blue-50 text-blue-700 font-bold shrink-0">
                    {j.semantic_match?.match_score ?? 0}%
                  </span>
                </div>
                <div className="text-slate-600">{j.company} • {j.location} ({j.country})</div>
                {j.semantic_match?.explanation && (
                  <div className="text-[11px] text-slate-500">{j.semantic_match.explanation}</div>
                )}
              </a>
            ))}
          </div>
        </div>
      )}

      {/* Compare Resume Against Real Fresher Job */}
      <div className="glass-card rounded-2xl p-5 space-y-3 border-violet-200">
        <h2 className="font-semibold text-slate-900 text-sm">Compare Resume Against an Actual Fresher Job</h2>
        <div className="flex flex-col sm:flex-row gap-2.5">
          <select
            value={selectedJobId}
            onChange={(e) => setSelectedJobId(e.target.value)}
            className="flex-1 px-3 py-2 rounded-xl border border-slate-200 bg-white text-xs text-slate-700"
          >
            {jobsList.map((j) => (
              <option key={j.id} value={j.id}>
                {j.title} — {j.company} ({j.country})
              </option>
            ))}
          </select>
          <button
            onClick={handleCompareJob}
            disabled={comparing || !selectedJobId}
            className="px-4 py-2 rounded-xl bg-slate-900 text-white text-xs font-semibold disabled:opacity-50"
          >
            {comparing ? 'Comparing...' : 'Compare with Selected Job'}
          </button>
        </div>

        {compareResult && (
          <div className="rounded-xl bg-slate-50 border border-slate-200 p-4 space-y-3 text-xs">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="font-semibold text-slate-900">
                {compareResult.job_title} — {compareResult.company}
              </div>
              <span className="px-3 py-1 rounded-full gradient-brand text-white font-bold">
                {compareResult.compatibility.score ?? 'N/A'}% Keyword Overlap
              </span>
            </div>
            <p className="text-slate-600">{compareResult.compatibility.explanation}</p>
            <div className="grid sm:grid-cols-2 gap-3">
              <div>
                <div className="font-semibold text-emerald-700 mb-1">Matched Skills</div>
                <div className="flex flex-wrap gap-1">
                  {compareResult.compatibility.matched_skills.length
                    ? compareResult.compatibility.matched_skills.map((s) => (
                        <span key={s} className="px-2 py-0.5 rounded bg-emerald-50 text-emerald-700 border border-emerald-200">{s}</span>
                      ))
                    : <span className="text-slate-400">None directly matched</span>}
                </div>
              </div>
              <div>
                <div className="font-semibold text-amber-700 mb-1">Missing Keywords</div>
                <div className="flex flex-wrap gap-1">
                  {compareResult.compatibility.missing_skills.length
                    ? compareResult.compatibility.missing_skills.map((s) => (
                        <span key={s} className="px-2 py-0.5 rounded bg-amber-50 text-amber-700 border border-amber-200">{s}</span>
                      ))
                    : <span className="text-emerald-700">No gaps detected</span>}
                </div>
              </div>
            </div>
            <div className="space-y-1">
              <div className="font-semibold text-slate-800">Actionable Improvements</div>
              <ul className="list-disc pl-4 text-slate-600 space-y-0.5">
                {compareResult.suggestions.map((s, i) => <li key={i}>{s}</li>)}
              </ul>
            </div>
            <div className="rounded-lg bg-white border border-slate-200 p-3 flex items-start justify-between gap-2">
              <div>
                <div className="font-semibold text-slate-800 mb-1">Truthful Summary Draft</div>
                <p className="text-slate-700">{compareResult.improved_summary_draft}</p>
              </div>
              <button onClick={copySummary} className="p-1.5 rounded-lg border border-slate-200 hover:bg-slate-50 shrink-0" aria-label="Copy summary draft">
                <Copy className="w-3.5 h-3.5 text-slate-600" />
              </button>
            </div>
            <p className="text-[11px] text-slate-500">{compareResult.notice}</p>
          </div>
        )}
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
