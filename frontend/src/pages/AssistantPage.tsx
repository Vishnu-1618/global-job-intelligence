import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Bot, Send, User } from 'lucide-react';
import { askAssistant } from '../services/api';
import type { Job } from '../types';

interface Msg {
  role: 'user' | 'assistant';
  text: string;
  jobs?: Job[];
  provider?: string;
}

const PROMPTS = [
  'Find remote Python jobs',
  'Show jobs with visa sponsorship',
  'What skills do I need for software engineering roles?',
  'Show marketing or operations jobs',
];

export default function AssistantPage() {
  const [messages, setMessages] = useState<Msg[]>([
    {
      role: 'assistant',
      text: 'Hi! I am your evidence-based Global Career Assistant. Ask me about live jobs, visa sponsorship mentions, required skills, or skill gaps using your optional resume.',
    },
  ]);
  const [input, setInput] = useState('');
  const [busy, setBusy] = useState(false);

  const send = async (text: string) => {
    const q = text.trim();
    if (!q || busy) return;
    setMessages((m) => [...m, { role: 'user', text: q }]);
    setInput('');
    setBusy(true);
    try {
      const res = await askAssistant(q);
      setMessages((m) => [...m, { role: 'assistant', text: res.reply, jobs: res.jobs, provider: res.provider }]);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-4 h-[calc(100vh-8rem)] flex flex-col">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">AI Career Assistant</h1>
        <p className="text-sm text-slate-600 mt-0.5">
          Grounded in live collected job listings. Clearly discloses missing information.
        </p>
      </div>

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
        {busy && <div className="text-xs text-slate-500 pl-11">Analyzing live jobs...</div>}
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
          placeholder="Ask about jobs, visa sponsorship, skill gaps, or interview prep..."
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
  );
}
