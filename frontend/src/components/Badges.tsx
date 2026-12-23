import { AlertTriangle, CheckCircle2, Clock, HelpCircle, Plane, ShieldCheck } from 'lucide-react';

export function VerificationBadge({ status }: { status: string }) {
  const s = (status || 'UNVERIFIED').toUpperCase();
  const map: Record<string, { label: string; cls: string; Icon: typeof CheckCircle2 }> = {
    VERIFIED: { label: 'Verified', cls: 'bg-emerald-50 text-emerald-700 border-emerald-200', Icon: ShieldCheck },
    PARTIALLY_VERIFIED: { label: 'Partially Verified', cls: 'bg-blue-50 text-blue-700 border-blue-200', Icon: CheckCircle2 },
    UNVERIFIED: { label: 'Unverified', cls: 'bg-slate-100 text-slate-600 border-slate-200', Icon: HelpCircle },
    SUSPICIOUS: { label: 'Suspicious', cls: 'bg-rose-50 text-rose-700 border-rose-200', Icon: AlertTriangle },
    EXPIRED: { label: 'Expired', cls: 'bg-amber-50 text-amber-700 border-amber-200', Icon: Clock },
    CLOSED: { label: 'Closed', cls: 'bg-slate-100 text-slate-500 border-slate-200', Icon: Clock },
  };
  const cfg = map[s] || map.UNVERIFIED;
  const Icon = cfg.Icon;
  return (
    <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-medium border ${cfg.cls}`}>
      <Icon className="w-3 h-3" />
      {cfg.label}
    </span>
  );
}

export function VisaBadge({ status }: { status: string }) {
  if (status !== 'EXPLICITLY_MENTIONED') return null;
  return (
    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-medium border bg-violet-50 text-violet-700 border-violet-200">
      <Plane className="w-3 h-3" />
      Visa Mentioned
    </span>
  );
}

export function SourceBadge({ name }: { name: string }) {
  return (
    <span className="inline-flex items-center px-2 py-0.5 rounded-md text-[11px] font-medium bg-cyan-50 text-cyan-800 border border-cyan-200">
      {name}
    </span>
  );
}
