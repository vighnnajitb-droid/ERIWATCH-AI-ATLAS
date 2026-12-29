import React, { useEffect, useState } from 'react';
import { Lock, LogOut, ShieldCheck } from 'lucide-react';
import { apiFetch, setToken } from '../api';
import { DisclaimerBanner, SectionHeader, StatusPill } from '../components/Badges';
import { AuthUser } from '../types';

export function AuthorityPortalPage({
  user,
  onAuthChange,
}: {
  user: AuthUser | null;
  onAuthChange: (u: AuthUser | null) => void;
}) {
  const [email, setEmail] = useState('authority@eriwatch.local');
  const [password, setPassword] = useState('Authority@2026');
  const [overview, setOverview] = useState<any>(null);
  const [reports, setReports] = useState<any[]>([]);
  const [inspections, setInspections] = useState<any[]>([]);
  const [err, setErr] = useState('');

  const loadProtected = async () => {
    try {
      const [ov, rep, ins] = await Promise.all([
        apiFetch('/authority/overview'),
        apiFetch('/community-reports'),
        apiFetch('/inspections'),
      ]);
      setOverview(ov);
      setReports(rep);
      setInspections(ins);
    } catch (e: any) {
      setErr(e.message);
    }
  };

  useEffect(() => {
    if (user && (user.role === 'authority' || user.role === 'analyst')) {
      loadProtected();
    }
  }, [user]);

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setErr('');
    try {
      const res = await apiFetch('/auth/login', {
        method: 'POST',
        body: JSON.stringify({ email, password }),
      });
      setToken(res.access_token);
      onAuthChange(res.user);
    } catch (ex: any) {
      setErr(ex.message);
    }
  };

  const logout = () => {
    setToken(null);
    onAuthChange(null);
    setOverview(null);
  };

  const moderate = async (id: number, status: string) => {
    await apiFetch(`/community-reports/${id}/moderate`, {
      method: 'PATCH',
      body: JSON.stringify({ status, moderator_note: `Reviewed via Authority Portal (${status}).` }),
    });
    loadProtected();
  };

  if (!user || (user.role !== 'authority' && user.role !== 'analyst')) {
    return (
      <div className="max-w-md mx-auto py-8 space-y-4">
        <SectionHeader
          title="Authority Portal Sign-In"
          subtitle="Role-based access control for moderation, inspection assignments, and audit logs."
        />
        <form onSubmit={handleLogin} className="bg-surface border border-border rounded-xl p-5 space-y-3">
          <div className="flex items-center gap-2 text-emerald-400 text-xs font-medium">
            <Lock className="w-4 h-4" /> Authorized Personnel Only
          </div>
          {err && <DisclaimerBanner tone="warning" text={err} />}
          <div>
            <label className="block text-[11px] text-slate-400 mb-1">Email</label>
            <input value={email} onChange={(e) => setEmail(e.target.value)} className="w-full px-3 py-2 rounded-lg bg-charcoal border border-border text-xs text-slate-100" />
          </div>
          <div>
            <label className="block text-[11px] text-slate-400 mb-1">Password</label>
            <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} className="w-full px-3 py-2 rounded-lg bg-charcoal border border-border text-xs text-slate-100" />
          </div>
          <button type="submit" className="w-full py-2 rounded-lg bg-emerald-500/20 border border-emerald-500/40 text-emerald-300 text-xs font-medium hover:bg-emerald-500/30">
            Sign In
          </button>
          <div className="text-[11px] text-slate-500 pt-2 border-t border-border space-y-0.5 font-mono">
            <div>Demo Authority: authority@eriwatch.local / Authority@2026</div>
            <div>Demo Analyst: analyst@eriwatch.local / Analyst@2026</div>
          </div>
        </form>
      </div>
    );
  }

  return (
    <div className="space-y-5">
      <SectionHeader
        title="Authority Operations Portal"
        subtitle={`Signed in as ${user.full_name} (${user.role})`}
        action={
          <button onClick={logout} className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-surface border border-border text-xs text-slate-300 hover:border-rose-500/40">
            <LogOut className="w-3.5 h-3.5" /> Sign Out
          </button>
        }
      />

      {err && <DisclaimerBanner tone="warning" text={err} />}

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
        <div className="bg-surface border border-border rounded-xl p-4 space-y-3">
          <h3 className="text-sm font-semibold text-slate-100">Community Report Moderation</h3>
          <div className="space-y-2 max-h-72 overflow-y-auto">
            {reports.map((r) => (
              <div key={r.id} className="p-2.5 rounded-lg bg-charcoal border border-border text-xs space-y-1.5">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-medium text-slate-200">{r.title}</span>
                  <StatusPill label={r.status} variant={r.status === 'verified' ? 'emerald' : r.status === 'dismissed' ? 'rose' : 'amber'} />
                </div>
                <div className="flex gap-1.5">
                  <button onClick={() => moderate(r.id, 'verified')} className="px-2 py-0.5 rounded bg-emerald-500/15 text-emerald-300 text-[11px] border border-emerald-500/30">Verify</button>
                  <button onClick={() => moderate(r.id, 'dismissed')} className="px-2 py-0.5 rounded bg-rose-500/15 text-rose-300 text-[11px] border border-rose-500/30">Dismiss</button>
                  <button onClick={() => moderate(r.id, 'duplicate')} className="px-2 py-0.5 rounded bg-amber-500/15 text-amber-300 text-[11px] border border-amber-500/30">Duplicate</button>
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="bg-surface border border-border rounded-xl p-4 space-y-3">
          <h3 className="text-sm font-semibold text-slate-100">Active Inspection Assignments ({inspections.length})</h3>
          <div className="space-y-2 max-h-72 overflow-y-auto">
            {inspections.map((i) => (
              <div key={i.id} className="p-2.5 rounded-lg bg-charcoal border border-border text-xs">
                <div className="flex items-center justify-between mb-1">
                  <span className="font-medium text-slate-200">{i.water_body_name}</span>
                  <StatusPill label={i.status} variant={i.status === 'completed' ? 'emerald' : 'amber'} />
                </div>
                <p className="text-[11px] text-slate-400">{i.objective}</p>
                <div className="text-[10px] text-slate-500 mt-1">Assigned: {i.assigned_to} · Priority: {i.priority}</div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {overview && (
        <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
          <div className="bg-surface border border-border rounded-xl p-4 space-y-2.5">
            <h3 className="text-sm font-semibold text-slate-100 flex items-center gap-1.5">
              <ShieldCheck className="w-4 h-4 text-emerald-400" /> AI/ML Model Version Registry
            </h3>
            {overview.model_versions.map((m: any) => (
              <div key={m.model_key} className="p-2.5 rounded-lg bg-charcoal border border-border text-xs">
                <div className="flex items-center justify-between">
                  <span className="font-medium text-slate-200">{m.display_name}</span>
                  <span className="font-mono text-emerald-400 text-[11px]">{m.version}</span>
                </div>
                <div className="text-[11px] text-slate-400 mt-0.5">{m.algorithm}</div>
              </div>
            ))}
          </div>

          <div className="bg-surface border border-border rounded-xl p-4 space-y-2.5">
            <h3 className="text-sm font-semibold text-slate-100">Audit Logs</h3>
            <div className="space-y-1.5 max-h-72 overflow-y-auto font-mono text-[11px]">
              {overview.audit_logs.map((l: any) => (
                <div key={l.id} className="p-2 rounded bg-obsidian border border-border flex justify-between gap-2">
                  <div>
                    <span className="text-emerald-400">{l.action}</span>
                    <div className="text-slate-500">{l.actor} ({l.actor_role}) · {l.entity_type}:{l.entity_id}</div>
                  </div>
                  <span className="text-slate-500 shrink-0">{l.created_at?.slice(0, 10)}</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
