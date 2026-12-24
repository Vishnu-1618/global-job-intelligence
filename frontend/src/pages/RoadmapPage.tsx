import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { BookOpen, CheckCircle2, Circle, GraduationCap, MessageSquareCode } from 'lucide-react';

interface RoadmapData {
  target_role: string;
  fresher_jobs_analyzed: number;
  top_demanded_fresher_skills: { skill: string; demand_count: number }[];
  phases: { phase: string; focus: string; deliverable: string }[];
  interview_tracks: Record<string, string[]>;
}

const DONE_KEY = 'gji_roadmap_done_phases';

export default function RoadmapPage() {
  const [data, setData] = useState<RoadmapData | null>(null);
  const [track, setTrack] = useState('Python');
  const [donePhases, setDonePhases] = useState<string[]>(() => {
    try { return JSON.parse(localStorage.getItem(DONE_KEY) || '[]'); } catch { return []; }
  });

  useEffect(() => {
    const apiBase = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/$/, '') || '';
    fetch(`${apiBase}/roadmap/fresher`)
      .then((r) => r.json())
      .then(setData)
      .catch(() => null);
  }, []);

  const togglePhase = (phaseName: string) => {
    setDonePhases((prev) => {
      const next = prev.includes(phaseName) ? prev.filter((x) => x !== phaseName) : [...prev, phaseName];
      localStorage.setItem(DONE_KEY, JSON.stringify(next));
      return next;
    });
  };

  const phases = data?.phases || [];
  const pct = phases.length > 0 ? Math.round((donePhases.filter((d) => phases.some((p) => p.phase === d)).length / phases.length) * 100) : 0;
  const tracks = Object.keys(data?.interview_tracks || { Python: [], SQL: [], 'AI / ML / LLM': [], 'HR / Fresher': [] });

  return (
    <div className="space-y-6">
      <div className="rounded-3xl gradient-brand p-6 sm:p-8 text-white shadow-lg flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-white/15 text-xs font-medium">
            <GraduationCap className="w-3.5 h-3.5" />
            B.Tech IT Fresher Edition
          </div>
          <h1 className="text-2xl sm:text-3xl font-bold mt-3">Fresher Career Roadmap & Interview Prep</h1>
          <p className="text-white/85 text-sm mt-1.5">
            Grounded in live skill demand across {data?.fresher_jobs_analyzed ?? 0} verified fresher-eligible jobs.
          </p>
        </div>
        <div className="rounded-2xl bg-white/15 backdrop-blur px-5 py-3 text-center shrink-0">
          <div className="text-3xl font-bold">{pct}%</div>
          <div className="text-[11px] uppercase tracking-wide opacity-90">Roadmap Progress</div>
        </div>
      </div>

      {/* Market Demand Skills */}
      {data?.top_demanded_fresher_skills?.length ? (
        <div className="glass-card rounded-2xl p-5 space-y-3">
          <h2 className="font-semibold text-slate-900 text-sm">Top Demanded Skills (Click to explore matching jobs)</h2>
          <div className="flex flex-wrap gap-2">
            {data.top_demanded_fresher_skills.map((s) => (
              <Link
                key={s.skill}
                to={`/jobs?q=${encodeURIComponent(s.skill)}`}
                className="px-3 py-1 rounded-full bg-blue-50 text-blue-700 border border-blue-200 hover:bg-blue-100 text-xs font-semibold transition-colors"
              >
                {s.skill} ({s.demand_count})
              </Link>
            ))}
          </div>
        </div>
      ) : null}

      {/* Interactive 12-Week Roadmap */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {phases.map((p) => {
          const done = donePhases.includes(p.phase);
          return (
            <button
              key={p.phase}
              onClick={() => togglePhase(p.phase)}
              className={`text-left glass-card rounded-2xl p-5 space-y-2 border transition-all ${done ? 'border-emerald-300 bg-emerald-50/40' : 'hover:border-blue-300'}`}
            >
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2 font-semibold text-slate-900 text-sm">
                  <BookOpen className="w-4 h-4 text-blue-600" />
                  {p.phase}
                </div>
                {done ? (
                  <CheckCircle2 className="w-5 h-5 text-emerald-600 shrink-0" />
                ) : (
                  <Circle className="w-5 h-5 text-slate-300 shrink-0" />
                )}
              </div>
              <p className="text-xs text-slate-600"><strong>Focus:</strong> {p.focus}</p>
              <p className="text-xs text-emerald-700">Deliverable: {p.deliverable}</p>
            </button>
          );
        })}
      </div>

      {/* Interview Practice */}
      <div className="glass-card rounded-2xl p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="font-semibold text-slate-900 flex items-center gap-2">
            <MessageSquareCode className="w-4 h-4 text-violet-600" />
            Fresher Interview Practice Tracks
          </h2>
          <div className="flex flex-wrap gap-1.5">
            {tracks.map((t) => (
              <button
                key={t}
                onClick={() => setTrack(t)}
                className={`px-3 py-1 rounded-full text-xs font-semibold transition-colors ${
                  track === t ? 'gradient-brand text-white' : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
                }`}
              >
                {t}
              </button>
            ))}
          </div>
        </div>
        <ul className="space-y-2">
          {(data?.interview_tracks?.[track] || []).map((q, i) => (
            <li key={i} className="p-3 rounded-xl bg-slate-50 border border-slate-200 text-sm text-slate-800">
              <span className="font-bold text-blue-600 mr-2">Q{i + 1}.</span>
              {q}
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
