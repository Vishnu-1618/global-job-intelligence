import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Bot, CheckCircle2, MessageSquare, Mic, Send, Sparkles, User } from 'lucide-react';
import { askAssistant } from '../services/api';
import type { Job } from '../types';

interface RagCitation {
  id: string;
  job_id?: string | null;
  title: string;
  source: string;
  url: string;
  score: number;
  type: string;
}

interface Msg {
  role: 'user' | 'assistant';
  text: string;
  jobs?: Job[];
  citations?: RagCitation[];
  provider?: string;
  llm_generated?: boolean;
  is_semantic?: boolean;
}

interface MockQuestion {
  type: string;
  question: string;
  sample_tip: string;
}

const PROMPTS = [
  'Find remote Python fresher jobs',
  'Show internships in India',
  'What skills do I need for software engineering?',
  'Show graduate trainee or entry-level jobs',
];

const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/$/, '') || '';

export default function AssistantPage() {
  const [tab, setTab] = useState<'chat' | 'guidance' | 'interview'>('chat');
  const [messages, setMessages] = useState<Msg[]>([
    {
      role: 'assistant',
      text: 'Hi! I am your evidence-based Fresher Career Assistant (rule-based & grounded in live database listings — no fabricated jobs or paid LLM claims). Ask me about roles, required skills, or job eligibility.',
    },
  ]);
  const [input, setInput] = useState('');
  const [busy, setBusy] = useState(false);

  // Guidance state
  const [roadmap, setRoadmap] = useState<{
    fresher_jobs_analyzed: number;
    top_demanded_fresher_skills: { skill: string; demand_count: number }[];
    phases: { phase: string; focus: string; deliverable: string }[];
  } | null>(null);
  const [completedSkills, setCompletedSkills] = useState<string[]>(() => {
    try { return JSON.parse(localStorage.getItem('gji_completed_skills') || '[]'); } catch { return []; }
  });

  // Mock interview state
  const [role, setRole] = useState('Python Developer Fresher');
  const [questions, setQuestions] = useState<MockQuestion[]>([]);
  const [answer, setAnswer] = useState('');
  const [feedback, setFeedback] = useState<{ word_count: number; has_metrics: boolean; suggestions: string[] } | null>(null);
  const [mockBusy, setMockBusy] = useState(false);

  useEffect(() => {
    if (tab === 'guidance' && !roadmap && API_BASE) {
      fetch(`${API_BASE}/roadmap/fresher?target_role=${encodeURIComponent(role)}`)
        .then((r) => (r.ok ? r.json() : null))
        .then((d) => { if (d) setRoadmap(d); })
        .catch(() => {});
    }
    if (tab === 'interview' && questions.length === 0) {
      runMockInterview(false);
    }
  }, [tab]);

  const send = async (text: string) => {
    const q = text.trim();
    if (!q || busy) return;
    setMessages((m) => [...m, { role: 'user', text: q }]);
    setInput('');
    setBusy(true);
    try {
      if (API_BASE) {
        let resumeText: string | undefined;
        try {
          const raw = localStorage.getItem('gji_uploaded_resume_analysis_v2');
          const parsed = raw ? JSON.parse(raw) : null;
          if (parsed?.extracted_text) resumeText = String(parsed.extracted_text).slice(0, 6000);
        } catch {
          resumeText = undefined;
        }
        const recentHistory = messages.slice(-4).map((m) => ({ role: m.role, text: m.text.slice(0, 400) }));
        const r = await fetch(`${API_BASE}/rag/ask`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ question: q, resume_text: resumeText, history: recentHistory, top_k: 5 }),
        });
        if (r.ok) {
          const data = await r.json();
          setMessages((m) => [
            ...m,
            {
              role: 'assistant',
              text: data.answer,
              citations: data.citations || [],
              provider: data.provider,
              llm_generated: data.llm_generated,
              is_semantic: data.is_semantic,
            },
          ]);
          return;
        }
      }
      const res = await askAssistant(q);
      setMessages((m) => [...m, { role: 'assistant', text: res.reply, jobs: res.jobs, provider: res.provider }]);
    } finally {
      setBusy(false);
    }
  };

  const toggleSkill = (sk: string) => {
    setCompletedSkills((prev) => {
      const next = prev.includes(sk) ? prev.filter((x) => x !== sk) : [...prev, sk];
      localStorage.setItem('gji_completed_skills', JSON.stringify(next));
      return next;
    });
  };

  const runMockInterview = async (withAnswer: boolean) => {
    if (!API_BASE) return;
    setMockBusy(true);
    try {
      const r = await fetch(`${API_BASE}/assistant/mock-interview`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ role, answer: withAnswer ? answer : undefined }),
      });
      if (r.ok) {
        const d = await r.json();
        setQuestions(d.questions || []);
        if (withAnswer) setFeedback(d.feedback || null);
      }
    } finally {
      setMockBusy(false);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">AI Career Assistant</h1>
          <p className="text-sm text-slate-600 mt-0.5">
            Grounded in live fresher job records • Transparent rule-based intelligence (no paid LLM key required).
          </p>
        </div>
        <div className="flex gap-1.5 bg-white border border-slate-200 p-1 rounded-xl self-start">
          {[
            { id: 'chat', label: 'Job Chat', icon: MessageSquare },
            { id: 'guidance', label: 'Career Plan', icon: Sparkles },
            { id: 'interview', label: 'Mock Interview', icon: Mic },
          ].map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              onClick={() => setTab(id as 'chat' | 'guidance' | 'interview')}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold inline-flex items-center gap-1.5 transition-colors ${
                tab === id ? 'gradient-brand text-white' : 'text-slate-600 hover:bg-slate-100'
              }`}
            >
              <Icon className="w-3.5 h-3.5" />
              {label}
            </button>
          ))}
        </div>
      </div>

      {tab === 'chat' && (
        <div className="flex flex-col h-[calc(100vh-14rem)] space-y-3">
          <div className="flex flex-wrap gap-2">
            {PROMPTS.map((p) => (
              <button
                key={p}
                onClick={() => send(p)}
                className="px-3 py-1.5 rounded-full bg-white border border-slate-200 hover:border-blue-300 text-xs font-medium text-slate-700 transition-colors"
              >
                {p}
              </button>
            ))}
          </div>

          <div className="flex-1 overflow-y-auto glass-card rounded-2xl p-4 space-y-4">
            {messages.map((m, idx) => (
              <div key={idx} className={`flex gap-3 ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                {m.role === 'assistant' && (
                  <div className="w-8 h-8 rounded-xl gradient-brand text-white flex items-center justify-center shrink-0">
                    <Bot className="w-4 h-4" />
                  </div>
                )}
                <div
                  className={`max-w-2xl rounded-2xl px-4 py-3 text-sm whitespace-pre-line leading-relaxed ${
                    m.role === 'user' ? 'gradient-brand text-white' : 'bg-slate-50 border border-slate-200 text-slate-800'
                  }`}
                >
                  {m.text}
                  {m.provider && (
                    <div className="mt-2 flex flex-wrap gap-1.5 text-[10px]">
                      <span className="px-2 py-0.5 rounded-full bg-slate-200/80 text-slate-700 font-semibold">
                        {m.llm_generated ? `LLM: ${m.provider}` : 'Rule-Based Grounded Fallback'}
                      </span>
                      <span className="px-2 py-0.5 rounded-full bg-blue-50 text-blue-700 border border-blue-200 font-medium">
                        {m.is_semantic ? 'Neural MiniLM Embeddings' : 'Lexical 384d Retrieval'}
                      </span>
                    </div>
                  )}
                  {m.citations && m.citations.filter((c) => c.job_id).length > 0 && (
                    <div className="mt-2.5 pt-2 border-t border-slate-200 flex flex-wrap gap-1.5">
                      {m.citations.filter((c) => c.job_id).slice(0, 4).map((c) => (
                        <Link
                          key={c.id}
                          to={`/jobs/${encodeURIComponent(c.job_id!)}`}
                          className="text-xs px-2.5 py-1 rounded-lg bg-white border border-blue-200 text-blue-700 font-medium hover:bg-blue-50"
                        >
                          {c.title} →
                        </Link>
                      ))}
                    </div>
                  )}
                  {m.jobs && m.jobs.length > 0 && (
                    <div className="mt-3 pt-2 border-t border-slate-200 flex flex-wrap gap-1.5">
                      {m.jobs.slice(0, 4).map((j) => (
                        <Link
                          key={j.id}
                          to={`/jobs/${encodeURIComponent(j.id)}`}
                          className="text-xs px-2.5 py-1 rounded-lg bg-white border border-blue-200 text-blue-700 font-medium hover:bg-blue-50"
                        >
                          {j.title} ({j.company}) →
                        </Link>
                      ))}
                    </div>
                  )}
                </div>
                {m.role === 'user' && (
                  <div className="w-8 h-8 rounded-xl bg-slate-200 text-slate-700 flex items-center justify-center shrink-0">
                    <User className="w-4 h-4" />
                  </div>
                )}
              </div>
            ))}
            {busy && <div className="text-xs text-slate-500 pl-11">Analyzing live fresher jobs...</div>}
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              send(input);
            }}
            className="flex gap-2"
          >
            <input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask about fresher jobs, eligibility, skill gaps, or interview prep..."
              className="flex-1 px-4 py-3 rounded-2xl bg-white border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500/30"
            />
            <button
              type="submit"
              disabled={busy}
              className="px-5 py-3 rounded-2xl gradient-brand text-white font-semibold text-sm inline-flex items-center gap-1.5 disabled:opacity-50"
            >
              <Send className="w-4 h-4" />
              Send
            </button>
          </form>
        </div>
      )}

      {tab === 'guidance' && (
        <div className="space-y-4">
          <div className="glass-card rounded-2xl p-5 space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="font-semibold text-slate-900">Top In-Demand Fresher Skills (Track Progress)</h2>
              <span className="text-xs font-medium text-emerald-700 bg-emerald-50 border border-emerald-200 px-2.5 py-0.5 rounded-full">
                {completedSkills.length} completed
              </span>
            </div>
            <p className="text-xs text-slate-500">
              Computed from {roadmap?.fresher_jobs_analyzed ?? 0} active verified fresher listings. Click skills to track your preparation.
            </p>
            <div className="flex flex-wrap gap-2">
              {(roadmap?.top_demanded_fresher_skills || []).map((item) => {
                const done = completedSkills.includes(item.skill);
                return (
                  <button
                    key={item.skill}
                    onClick={() => toggleSkill(item.skill)}
                    className={`px-3 py-1.5 rounded-xl text-xs font-medium border inline-flex items-center gap-1.5 transition-colors ${
                      done ? 'bg-emerald-50 border-emerald-300 text-emerald-800' : 'bg-white border-slate-200 text-slate-700 hover:border-blue-300'
                    }`}
                  >
                    <CheckCircle2 className={`w-3.5 h-3.5 ${done ? 'text-emerald-600' : 'text-slate-300'}`} />
                    {item.skill} ({item.demand_count})
                  </button>
                );
              })}
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {(roadmap?.phases || []).map((ph) => (
              <div key={ph.phase} className="glass-card rounded-2xl p-5 space-y-1.5">
                <div className="font-semibold text-slate-900 text-sm">{ph.phase}</div>
                <div className="text-xs text-blue-700 font-medium">{ph.focus}</div>
                <div className="text-xs text-slate-600">Deliverable: {ph.deliverable}</div>
              </div>
            ))}
          </div>
        </div>
      )}

      {tab === 'interview' && (
        <div className="space-y-4">
          <div className="glass-card rounded-2xl p-5 flex flex-col sm:flex-row gap-3 items-end">
            <div className="flex-1 w-full">
              <label className="text-xs font-semibold text-slate-700">Target Fresher Role</label>
              <input
                value={role}
                onChange={(e) => setRole(e.target.value)}
                className="mt-1 w-full px-3.5 py-2 rounded-xl border border-slate-200 text-sm"
              />
            </div>
            <button
              onClick={() => runMockInterview(false)}
              disabled={mockBusy}
              className="px-4 py-2 rounded-xl gradient-brand text-white text-sm font-semibold"
            >
              Generate Questions
            </button>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {questions.map((q, i) => (
              <div key={i} className="glass-card rounded-2xl p-4 space-y-1.5">
                <span className="text-[10px] font-bold uppercase px-2 py-0.5 rounded-full bg-violet-50 text-violet-700 border border-violet-200">
                  {q.type}
                </span>
                <p className="text-sm font-medium text-slate-900">{q.question}</p>
                <p className="text-xs text-slate-500">Tip: {q.sample_tip}</p>
              </div>
            ))}
          </div>

          <div className="glass-card rounded-2xl p-5 space-y-3">
            <h2 className="font-semibold text-slate-900 text-sm">Practice Your Answer (Rule-Based Coaching)</h2>
            <textarea
              value={answer}
              onChange={(e) => setAnswer(e.target.value)}
              rows={4}
              placeholder="Write your mock interview answer here (aim for Situation, Action, Result, and one real metric)..."
              className="w-full p-3 rounded-xl border border-slate-200 text-xs focus:outline-none focus:ring-2 focus:ring-blue-500/30"
            />
            <button
              onClick={() => runMockInterview(true)}
              disabled={mockBusy || !answer.trim()}
              className="px-4 py-2 rounded-xl bg-slate-900 text-white text-xs font-semibold disabled:opacity-50"
            >
              Evaluate My Answer
            </button>
            {feedback && (
              <div className="rounded-xl bg-blue-50 border border-blue-200 p-3.5 text-xs space-y-1">
                <div className="font-semibold text-blue-900">
                  Feedback ({feedback.word_count} words • Metrics: {feedback.has_metrics ? 'Yes' : 'Missing'})
                </div>
                <ul className="list-disc pl-4 text-blue-800 space-y-0.5">
                  {feedback.suggestions.map((s, idx) => <li key={idx}>{s}</li>)}
                </ul>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
