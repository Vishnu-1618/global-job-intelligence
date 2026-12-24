import { useEffect, useState } from 'react';
import { BookOpen, CheckCircle2, GraduationCap, MessageSquareCode } from 'lucide-react';

interface RoadmapData {
  target_role: string;
  fresher_jobs_analyzed: number;
  top_demanded_fresher_skills: { skill: string; demand_count: number }[];
  phases: { phase: string; focus: string; deliverable: string }[];
  interview_tracks: Record<string, string[]>;
}

export default function RoadmapPage() {
  const [data, setData] = useState<RoadmapData | null>(null);
  const [track, setTrack] = useState('Python');

  useEffect(() => {
    const apiBase = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/$/, '') || '';
    fetch(`${apiBase}/roadmap/fresher`)
      .then((r) => r.json())
      .then(setData)
      .catch(() => null);
  }, []);

  const tracks = Object.keys(data?.interview_tracks || { Python: [], SQL: [], 'AI / ML / LLM': [], 'HR / Fresher': [] });

  return (
    <div className="space-y-6">
      <div className="rounded-3xl gradient-brand p-6 sm:p-8 text-white shadow-lg">
        <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-white/15 text-xs font-medium">
          <GraduationCap className="w-3.5 h-3.5" />
          B.Tech IT Fresher Edition
        </div>
        <h1 className="text-2xl sm:text-3xl font-bold mt-3">Fresher Career Roadmap & Interview Prep</h1>
        <p className="text-white/85 text-sm mt-1.5">
          Grounded in live skill demand across {data?.fresher_jobs_analyzed ?? 0} verified fresher-eligible jobs in the database.
        </p>
      </div>

      {/* Market Demand Skills */}
      {data?.top_demanded_fresher_skills?.length ? (
        <div className="glass-card rounded-2xl p-5 space-y-3">
          <h2 className="font-semibold text-slate-900 text-sm">Top Demanded Skills (Fresher Jobs Only)</h2>
          <div className="flex flex-wrap gap-2">
            {data.top_demanded_fresher_skills.map((s) => (
              <span key={s.skill} className="px-3 py-1 rounded-full bg-blue-50 text-blue-700 border border-blue-200 text-xs font-semibold">
                {s.skill} ({s.demand_count})
              </span>
            ))}
          </div>
        </div>
      ) : null}

      {/* 12-Week Roadmap */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {(data?.phases || []).map((p) => (
          <div key={p.phase} className="glass-card rounded-2xl p-5 space-y-2">
            <div className="flex items-center gap-2 font-semibold text-slate-900 text-sm">
              <BookOpen className="w-4 h-4 text-blue-600" />
              {p.phase}
            </div>
            <p className="text-xs text-slate-600"><strong>Focus:</strong> {p.focus}</p>
            <p className="text-xs text-emerald-700 inline-flex items-start gap-1.5">
              <CheckCircle2 className="w-3.5 h-3.5 mt-0.5 shrink-0" />
              <span>{p.deliverable}</span>
            </p>
          </div>
        ))}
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
