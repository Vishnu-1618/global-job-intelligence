import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { CheckSquare, FileText, Plus, Search, Square, Trash2, Upload, X } from 'lucide-react';
import { deleteLocalResume, fetchJobs, getLocalResumes } from '../services/api';
import type { Job, ResumeProfile } from '../types';

const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/$/, '') || '';

interface ExtractedReport {
  filename: string;
  file_type: string;
  extracted_text: string;
  summary: string;
  explicit_skills: string[];
  inferred_skills: string[];
  completeness_score: number;
  graduation_year_detected?: string | null;
  recommended_roles: string[];
  missing_in_demand_skills: string[];
  ats_checks: { check: string; passed: boolean }[];
  structured_profile: {
    word_count: number;
    email_detected?: string | null;
    sections_found: Record<string, boolean>;
    has_metrics: boolean;
  };
  notice: string;
}

interface MultiCompareItem {
  job_id: string;
  job_title: string;
  company: string;
  location: string;
  country: string;
  experience_label: string;
  fresher_eligible: boolean;
  eligibility_reason: string;
  availability_status: string;
  description_available: boolean;
  primary_application_url: string;
  match_score: number;
  is_semantic: boolean;
  embedding_backend: string;
  components: Record<string, number>;
  matched_skills: string[];
  not_found_in_resume: string[];
  education_detected_in_resume: boolean;
  explanation: string;
  llm_generated: boolean;
}

interface MultiCompareResponse {
  embedding_backend: string;
  is_semantic: boolean;
  llm_generated: boolean;
  requested_count: number;
  compared_count: number;
  missing_or_deleted_job_ids: string[];
  comparisons: MultiCompareItem[];
  notice: string;
}

const ACTIVE_RESUME_KEY = 'gji_uploaded_resume_analysis_v2';

export default function ResumePage() {
  const [resumes, setResumes] = useState<ResumeProfile[]>(getLocalResumes());
  const [report, setReport] = useState<ExtractedReport | null>(() => {
    try {
      const raw = localStorage.getItem(ACTIVE_RESUME_KEY);
      return raw ? JSON.parse(raw) : null;
    } catch {
      return null;
    }
  });
  const [editableSkills, setEditableSkills] = useState<string[]>(() => report?.explicit_skills || []);
  const [newSkill, setNewSkill] = useState('');
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState('');
  const [msg, setMsg] = useState('');

  // Multi-job comparison state
  const [jobsList, setJobsList] = useState<Job[]>([]);
  const [jobQuery, setJobQuery] = useState('');
  const [selectedJobIds, setSelectedJobIds] = useState<string[]>([]);
  const [comparing, setComparing] = useState(false);
  const [compareResponse, setCompareResponse] = useState<MultiCompareResponse | null>(null);

  useEffect(() => {
    fetchJobs({ page: 1, page_size: 80, max_age_days: 365, sort: 'fresher_first' })
      .then((res) => setJobsList(res.items))
      .catch(() => {});
  }, []);

  const handleFile = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setError('');
    setMsg('');
    setCompareResponse(null);

    const ext = file.name.split('.').pop()?.toLowerCase() || '';
    if (!['pdf', 'docx'].includes(ext)) {
      setError('Only PDF and DOCX resume files are supported.');
      return;
    }
    if (!API_BASE) {
      setError('Backend API URL is not configured.');
      return;
    }

    setUploading(true);
    try {
      const fd = new FormData();
      fd.append('file', file);
      const r = await fetch(`${API_BASE}/resumes/extract-file`, { method: 'POST', body: fd });
      const data = await r.json();
      if (!r.ok) {
        setError(data?.detail || 'Could not parse the uploaded resume file.');
        return;
      }
      setReport(data as ExtractedReport);
      setEditableSkills(data.explicit_skills || []);
      localStorage.setItem(ACTIVE_RESUME_KEY, JSON.stringify(data));
      setMsg(`Successfully extracted "${data.filename}" (${data.structured_profile?.word_count || 0} words). Review your skills below and select jobs to compare.`);
    } catch {
      setError('Upload failed due to a network error. Please try again.');
    } finally {
      setUploading(false);
      e.target.value = '';
    }
  };

  const addSkill = () => {
    const s = newSkill.trim();
    if (!s || editableSkills.some((x) => x.toLowerCase() === s.toLowerCase())) return;
    setEditableSkills((prev) => [...prev, s]);
    setNewSkill('');
  };

  const removeSkill = (sk: string) => {
    setEditableSkills((prev) => prev.filter((x) => x !== sk));
  };

  const clearUploadedReport = () => {
    setReport(null);
    setEditableSkills([]);
    setCompareResponse(null);
    localStorage.removeItem(ACTIVE_RESUME_KEY);
    setMsg('Uploaded resume cleared from this browser. Job discovery remains fully active.');
  };

  const handleDeleteLegacy = (id: string) => {
    setResumes(deleteLocalResume(id));
  };

  const toggleJobSelect = (id: string) => {
    setSelectedJobIds((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  };

  const handleCompareSelectedJobs = async () => {
    setError('');
    if (!report?.extracted_text) {
      setError('Please upload a PDF or DOCX resume first before comparing with selected jobs.');
      return;
    }
    if (selectedJobIds.length === 0) {
      setError('Select at least one job checkbox below to run the comparison.');
      return;
    }
    setComparing(true);
    try {
      const r = await fetch(`${API_BASE}/resumes/compare-jobs`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          resume_text: report.extracted_text,
          resume_skills: editableSkills,
          job_ids: selectedJobIds,
        }),
      });
      const data = await r.json();
      if (!r.ok) {
        setError(data?.detail || 'Job comparison failed. Please try again.');
        return;
      }
      setCompareResponse(data as MultiCompareResponse);
    } catch {
      setError('Network error while comparing selected jobs. Please retry.');
    } finally {
      setComparing(false);
    }
  };

  const visibleJobs = jobsList.filter(
    (j) =>
      !jobQuery.trim()
      || j.title.toLowerCase().includes(jobQuery.toLowerCase())
      || j.company.toLowerCase().includes(jobQuery.toLowerCase())
      || j.location.toLowerCase().includes(jobQuery.toLowerCase()),
  );

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Resume Intelligence (PDF / DOCX)</h1>
        <p className="text-sm text-slate-600 mt-0.5">
          Upload your PDF or DOCX resume to extract skills, review ATS readability, and compare directly against multiple selected fresher jobs. No fabricated claims.
        </p>
      </div>

      {error && (
        <div className="rounded-xl bg-rose-50 border border-rose-200 px-4 py-2.5 text-sm text-rose-800 font-medium">
          {error}
        </div>
      )}
      {msg && (
        <div className="rounded-xl bg-blue-50 border border-blue-200 px-4 py-2.5 text-sm text-blue-800 font-medium">
          {msg}
        </div>
      )}

      {/* PDF / DOCX Upload Zone (Manual paste section removed) */}
      <label className="glass-card rounded-2xl p-8 border-dashed border-2 border-blue-200 hover:border-blue-400 transition-colors cursor-pointer flex flex-col items-center justify-center text-center gap-2.5">
        <div className="w-12 h-12 rounded-2xl gradient-brand text-white flex items-center justify-center">
          <Upload className="w-6 h-6" />
        </div>
        <div className="font-semibold text-slate-900">
          {uploading ? 'Extracting & analyzing resume...' : 'Upload Resume (PDF or DOCX)'}
        </div>
        <div className="text-xs text-slate-500">
          Text-based PDF or DOCX up to 5 MB • Original file is never made public • Skills are never invented
        </div>
        <input type="file" accept=".pdf,.docx" className="hidden" onChange={handleFile} disabled={uploading} />
      </label>

      {/* Extracted Profile & Review */}
      {report && (
        <div className="glass-card rounded-2xl p-6 space-y-4 border-blue-200">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-xl bg-violet-50 text-violet-600 flex items-center justify-center shrink-0">
                <FileText className="w-5 h-5" />
              </div>
              <div>
                <h2 className="font-semibold text-slate-900">{report.filename}</h2>
                <p className="text-xs text-slate-500">
                  {report.summary}
                  {report.graduation_year_detected ? ` • Graduation year: ${report.graduation_year_detected}` : ''}
                </p>
              </div>
            </div>
            <div className="flex items-center gap-2">
              <span className="px-3.5 py-1 rounded-full gradient-brand text-white text-xs font-bold">
                {report.completeness_score}% Profile Completeness
              </span>
              <button
                onClick={clearUploadedReport}
                className="p-2 rounded-xl border border-slate-200 text-rose-600 hover:bg-rose-50"
                aria-label="Remove uploaded resume"
              >
                <Trash2 className="w-4 h-4" />
              </button>
            </div>
          </div>

          {/* Editable Skills */}
          <div className="space-y-2">
            <div className="text-xs font-semibold text-slate-800">
              Review & Edit Extracted Skills ({editableSkills.length})
            </div>
            <div className="flex flex-wrap gap-1.5">
              {editableSkills.map((sk) => (
                <span key={sk} className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-blue-50 text-blue-700 border border-blue-200 text-xs font-medium">
                  {sk}
                  <button onClick={() => removeSkill(sk)} aria-label={`Remove ${sk}`}>
                    <X className="w-3 h-3" />
                  </button>
                </span>
              ))}
            </div>
            <div className="flex gap-2 max-w-sm">
              <input
                value={newSkill}
                onChange={(e) => setNewSkill(e.target.value)}
                onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); addSkill(); } }}
                placeholder="Add a verified skill you have..."
                className="flex-1 px-3 py-1.5 rounded-xl border border-slate-200 text-xs"
              />
              <button onClick={addSkill} className="px-3 py-1.5 rounded-xl bg-slate-900 text-white text-xs font-semibold inline-flex items-center gap-1">
                <Plus className="w-3.5 h-3.5" /> Add
              </button>
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs pt-2">
            <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200 space-y-1.5">
              <div className="font-semibold text-slate-800">ATS Readability Checks</div>
              {report.ats_checks.map((c) => (
                <div key={c.check} className={c.passed ? 'text-emerald-700' : 'text-amber-700'}>
                  {c.passed ? '✓' : '○'} {c.check}
                </div>
              ))}
            </div>
            <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200 space-y-1.5">
              <div className="font-semibold text-slate-800">Recommended Fresher Roles</div>
              <ul className="list-disc pl-4 text-slate-700 space-y-1">
                {report.recommended_roles.map((role) => <li key={role}>{role}</li>)}
              </ul>
            </div>
            <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200 space-y-1.5">
              <div className="font-semibold text-slate-800">Not Found in Resume (Market Demand)</div>
              <div className="flex flex-wrap gap-1.5 pt-1">
                {report.missing_in_demand_skills.length
                  ? report.missing_in_demand_skills.map((s) => (
                      <span key={s} className="px-2 py-0.5 rounded-md bg-amber-50 text-amber-800 border border-amber-200 font-medium">{s}</span>
                    ))
                  : <span className="text-emerald-700">Strong overlap with top active job skills!</span>}
              </div>
            </div>
          </div>
          <p className="text-[11px] text-slate-500">{report.notice}</p>
        </div>
      )}

      {/* Multi-Job Comparison Section */}
      <div className="glass-card rounded-2xl p-5 space-y-4 border-violet-200">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h2 className="font-semibold text-slate-900 text-sm">
              Compare Uploaded Resume with Selected Jobs ({selectedJobIds.length} selected)
            </h2>
            <p className="text-xs text-slate-500">
              Check one or more active fresher jobs below and run a side-by-side comparison sorted by relevance.
            </p>
          </div>
          <div className="flex gap-2">
            {selectedJobIds.length > 0 && (
              <button
                onClick={() => setSelectedJobIds([])}
                className="px-3 py-2 rounded-xl bg-white border border-slate-200 text-xs font-semibold text-slate-600 hover:bg-slate-50"
              >
                Clear
              </button>
            )}
            <button
              onClick={handleCompareSelectedJobs}
              disabled={comparing || selectedJobIds.length === 0 || !report}
              className="px-4 py-2 rounded-xl gradient-brand text-white text-xs font-semibold disabled:opacity-50"
            >
              {comparing ? 'Comparing...' : `Compare with Selected Jobs (${selectedJobIds.length})`}
            </button>
          </div>
        </div>

        <div className="flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-3 py-1.5">
          <Search className="w-4 h-4 text-slate-400" />
          <input
            value={jobQuery}
            onChange={(e) => setJobQuery(e.target.value)}
            placeholder="Search active fresher jobs by title, company, or city..."
            className="flex-1 text-xs bg-transparent focus:outline-none"
          />
        </div>

        <div className="max-h-64 overflow-y-auto grid grid-cols-1 md:grid-cols-2 gap-2 pr-1">
          {visibleJobs.slice(0, 40).map((j) => {
            const checked = selectedJobIds.includes(j.id);
            return (
              <button
                key={j.id}
                type="button"
                onClick={() => toggleJobSelect(j.id)}
                className={`text-left p-3 rounded-xl border text-xs flex items-start gap-2.5 transition-colors ${
                  checked ? 'bg-blue-50/70 border-blue-400' : 'bg-slate-50/60 border-slate-200 hover:border-blue-300'
                }`}
              >
                {checked ? (
                  <CheckSquare className="w-4 h-4 text-blue-600 shrink-0 mt-0.5" />
                ) : (
                  <Square className="w-4 h-4 text-slate-400 shrink-0 mt-0.5" />
                )}
                <div className="min-w-0">
                  <div className="font-semibold text-slate-900 truncate">{j.title}</div>
                  <div className="text-slate-600 truncate">{j.company} • {j.location} ({j.country})</div>
                </div>
              </button>
            );
          })}
        </div>

        {compareResponse && (
          <div className="space-y-3 pt-3 border-t border-slate-200">
            <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
              <span className="font-semibold text-slate-800">
                Compared {compareResponse.compared_count} of {compareResponse.requested_count} selected job(s) — sorted by relevance
              </span>
              <span className="px-2.5 py-0.5 rounded-full bg-slate-100 text-slate-700 font-semibold border border-slate-200">
                {compareResponse.is_semantic ? 'Neural MiniLM Embeddings' : 'Lexical Hash 384d (Non-Semantic)'}
              </span>
            </div>
            <p className="text-[11px] text-slate-500">{compareResponse.notice}</p>
            {compareResponse.missing_or_deleted_job_ids.length > 0 && (
              <div className="text-[11px] text-amber-700 bg-amber-50 border border-amber-200 rounded-lg px-3 py-1.5">
                {compareResponse.missing_or_deleted_job_ids.length} selected job(s) could not be found (may have been removed or expired).
              </div>
            )}

            <div className="grid grid-cols-1 gap-3">
              {compareResponse.comparisons.map((c) => (
                <div key={c.job_id} className="rounded-xl bg-slate-50 border border-slate-200 p-4 space-y-2.5 text-xs">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <Link to={`/jobs/${encodeURIComponent(c.job_id)}`} className="font-semibold text-slate-900 hover:text-blue-700 text-sm">
                        {c.job_title}
                      </Link>
                      <div className="text-slate-600">{c.company} • {c.location} ({c.country}) • {c.experience_label}</div>
                    </div>
                    <span className="px-3 py-1 rounded-full gradient-brand text-white font-bold">
                      {c.match_score}% Match
                    </span>
                  </div>
                  <p className="text-slate-600">{c.explanation}</p>
                  {!c.description_available && (
                    <div className="text-amber-700 text-[11px]">Full employer description unavailable for this listing.</div>
                  )}
                  <div className="grid sm:grid-cols-2 gap-3">
                    <div>
                      <div className="font-semibold text-emerald-700 mb-1">Matched Skills</div>
                      <div className="flex flex-wrap gap-1">
                        {c.matched_skills.length
                          ? c.matched_skills.map((s) => (
                              <span key={s} className="px-2 py-0.5 rounded bg-emerald-50 text-emerald-700 border border-emerald-200">{s}</span>
                            ))
                          : <span className="text-slate-400">No direct skill overlap detected</span>}
                      </div>
                    </div>
                    <div>
                      <div className="font-semibold text-amber-700 mb-1">Not Found in Resume</div>
                      <div className="flex flex-wrap gap-1">
                        {c.not_found_in_resume.length
                          ? c.not_found_in_resume.map((s) => (
                              <span key={s} className="px-2 py-0.5 rounded bg-amber-50 text-amber-700 border border-amber-200">{s}</span>
                            ))
                          : <span className="text-emerald-700">All extracted job skills present</span>}
                      </div>
                    </div>
                  </div>
                  <div className="flex flex-wrap gap-3 text-[11px] text-slate-500 pt-1">
                    {Object.entries(c.components).map(([k, v]) => (
                      <span key={k}>{k.replace(/_/g, ' ')}: <strong>{v}%</strong></span>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>

      {resumes.length > 0 && (
        <div className="space-y-2">
          <h2 className="font-semibold text-slate-900 text-sm">Previously Stored Profiles ({resumes.length})</h2>
          {resumes.map((r) => (
            <div key={r.id} className="glass-card rounded-2xl p-4 flex items-center justify-between gap-3 text-xs">
              <div>
                <div className="font-semibold text-slate-900">{r.filename}</div>
                <div className="text-slate-500">{r.summary}</div>
              </div>
              <button onClick={() => handleDeleteLegacy(r.id)} className="p-2 rounded-xl border border-slate-200 text-rose-600 hover:bg-rose-50" aria-label="Delete resume profile">
                <Trash2 className="w-4 h-4" />
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
