import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Building2, Heart, Search } from 'lucide-react';
import {
  fetchCompanies,
  getFollowedCompanies,
  toggleFollowCompanyLocal,
} from '../services/api';
import type { CompanyItem } from '../types';

export default function CompaniesPage() {
  const [companies, setCompanies] = useState<CompanyItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [q, setQ] = useState('');
  const [followed, setFollowed] = useState<string[]>(getFollowedCompanies());

  useEffect(() => {
    fetchCompanies()
      .then(setCompanies)
      .finally(() => setLoading(false));
  }, []);

  const filtered = companies.filter((c) =>
    !q.trim() || c.name.toLowerCase().includes(q.toLowerCase()) || (c.industry || '').toLowerCase().includes(q.toLowerCase()),
  );

  const toggleFollow = (id: string) => {
    toggleFollowCompanyLocal(id);
    setFollowed(getFollowedCompanies());
  };

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Company Intelligence</h1>
        <p className="text-sm text-slate-600 mt-0.5">
          Profiles generated strictly from discovered employer listings. Third-party reviews are not fabricated.
        </p>
      </div>

      <div className="glass-card rounded-2xl p-3 flex items-center gap-2">
        <Search className="w-4 h-4 text-slate-400 ml-2" />
        <input
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder="Filter companies by name or industry..."
          className="flex-1 py-1.5 text-sm bg-transparent focus:outline-none"
        />
      </div>

      {loading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {[1, 2, 3, 4, 5, 6].map((i) => (
            <div key={i} className="h-28 rounded-2xl bg-white/70 animate-pulse" />
          ))}
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {filtered.map((c) => {
            const isF = followed.includes(c.id);
            return (
              <div key={c.id} className="glass-card rounded-2xl p-5 flex flex-col justify-between gap-3 hover:border-blue-300 hover:shadow-md">
                <div className="flex items-start justify-between gap-3">
                  <Link to={`/companies/${encodeURIComponent(c.id)}`} className="flex items-center gap-3 min-w-0 group flex-1">
                    <div className="w-10 h-10 rounded-xl bg-blue-50 text-blue-600 flex items-center justify-center shrink-0">
                      <Building2 className="w-5 h-5" />
                    </div>
                    <div className="min-w-0">
                      <div className="font-semibold text-slate-900 group-hover:text-blue-700 truncate">{c.name}</div>
                      <div className="text-xs text-slate-500 truncate">{c.industry || 'General'}</div>
                    </div>
                  </Link>
                  <button
                    onClick={() => toggleFollow(c.id)}
                    className={`p-2 rounded-xl border transition-colors ${
                      isF ? 'bg-rose-50 border-rose-200 text-rose-600' : 'bg-white border-slate-200 text-slate-400 hover:text-rose-500'
                    }`}
                    aria-label={isF ? 'Unfollow company' : 'Follow company'}
                  >
                    <Heart className={`w-4 h-4 ${isF ? 'fill-current' : ''}`} />
                  </button>
                </div>
                <Link to={`/companies/${encodeURIComponent(c.id)}`} className="flex items-center justify-between text-xs pt-2 border-t border-slate-100 hover:text-blue-700">
                  <span className="font-semibold text-blue-700">
                    {c.active_jobs_count} active job{c.active_jobs_count === 1 ? '' : 's'} →
                  </span>
                  <span className="text-slate-500 truncate ml-2">{c.source_attribution}</span>
                </Link>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
