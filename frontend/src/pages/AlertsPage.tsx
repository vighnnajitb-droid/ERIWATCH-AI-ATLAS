import React, { useEffect, useState } from 'react';
import { apiFetch } from '../api';
import { DisclaimerBanner, SectionHeader, StatusPill } from '../components/Badges';
import { AuthUser } from '../types';

export function AlertsPage({ user }: { user: AuthUser | null }) {
  const [alerts, setAlerts] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState('');

  const loadAlerts = () => {
    setLoading(true);
    apiFetch('/alerts')
      .then(setAlerts)
      .catch((e) => setErr(e.message))
      .finally(() => setLoading(false));
  };
  useEffect(loadAlerts, []);

  const updateStatus = async (id: number, status: string) => {
    setErr('');
    try {
      await apiFetch(`/alerts/${id}`, { method: 'PATCH', body: JSON.stringify({ status }) });
      loadAlerts();
    } catch (e: any) {
      setErr(e.message);
    }
  };

  return (
    <div className="space-y-5">
      <SectionHeader
        title="Alert & Inspection Prioritization Center"
        subtitle="Rule-based inspection alerts grounded in seasonal anomaly detection and water-spread deviation thresholds."
      />

      <DisclaimerBanner text="Alerts are triggered by transparent rules (e.g., RULE-SEASONAL-VAR-01) and analytical outputs — never arbitrary AI severity scores." />
      {err && <DisclaimerBanner tone="warning" text={err} />}

      <div className="space-y-3">
        {alerts.map((a) => (
          <div key={a.id} className="bg-surface border border-border rounded-xl p-4 space-y-2.5">
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div>
                <div className="flex items-center gap-2">
                  <h3 className="text-sm font-semibold text-slate-100">{a.water_body_name}</h3>
                  <StatusPill label={a.priority.toUpperCase()} variant={a.priority === 'high' ? 'rose' : 'amber'} />
                  <StatusPill label={a.status} variant={a.status === 'resolved' ? 'emerald' : 'neutral'} />
                </div>
                <div className="text-[11px] text-slate-500 mt-0.5 font-mono">
                  {a.water_body_id} · {a.district} · {a.rule_id} · {a.observation_date?.slice(0, 10)}
                </div>
              </div>
              {user && (user.role === 'authority' || user.role === 'analyst') && (
                <div className="flex items-center gap-1.5">
                  {['acknowledged', 'inspecting', 'resolved'].map((st) => (
                    <button
                      key={st}
                      onClick={() => updateStatus(a.id, st)}
                      className="px-2 py-1 rounded bg-charcoal border border-border text-[11px] text-slate-300 hover:border-emerald-500/40"
                    >
                      {st}
                    </button>
                  ))}
                </div>
              )}
            </div>
            <p className="text-xs text-slate-200">{a.reason}</p>
            <p className="text-[11px] text-slate-400">Evidence: {a.evidence_summary}</p>
            <p className="text-[11px] text-emerald-400">Recommended action: {a.recommended_action}</p>
          </div>
        ))}
        {loading && (
          <div className="text-xs text-slate-400 py-8 text-center">Loading alerts…</div>
        )}
        {!loading && alerts.length === 0 && (
          <div className="text-xs text-slate-500 py-8 text-center">No active alerts currently recorded.</div>
        )}
      </div>
    </div>
  );
}
