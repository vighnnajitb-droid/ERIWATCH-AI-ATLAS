import React, { useEffect, useState } from 'react';
import { RefreshCw } from 'lucide-react';
import { apiFetch } from '../api';
import { DisclaimerBanner, SectionHeader, StatusPill } from '../components/Badges';

const LABELS: Record<string, string> = {
  water_spread_level: 'Water-Spread Level',
  seasonal_stability: 'Seasonal Stability',
  rainfall_adjusted: 'Rainfall-Adjusted Variation',
  indicator_availability: 'Data Availability',
  observation_reliability: 'Cloud Reliability',
  community_signal: 'Verified Community Signal',
};

export function HealthIndexPage() {
  const [weights, setWeights] = useState<Record<string, number>>({});
  const [items, setItems] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    apiFetch('/health-index').then((res) => {
      setWeights(res.default_weights);
      setItems(res.items);
    }).catch(() => {});
  }, []);

  const recalc = async () => {
    setLoading(true);
    try {
      const res = await apiFetch('/health-index/recalculate', {
        method: 'POST',
        body: JSON.stringify({ weights }),
      });
      setItems(res.items);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-5">
      <SectionHeader
        title="Water-Body Health Index"
        subtitle="Explainable, configurable composite condition scoring (0–100) with transparent sub-indicator contributions."
        action={
          <button
            onClick={recalc}
            disabled={loading}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-500/20 border border-emerald-500/40 text-emerald-300 text-xs font-medium hover:bg-emerald-500/30"
          >
            <RefreshCw className="w-3.5 h-3.5" /> {loading ? 'Recalculating…' : 'Recalculate Scores'}
          </button>
        }
      />

      <DisclaimerBanner text="This composite indicator is an internal ERIWATCH AI decision-support tool and is NOT an officially recognized regulatory or environmental standard." />

      <div className="bg-surface border border-border rounded-xl p-4">
        <h3 className="text-sm font-semibold text-slate-100 mb-3">Configurable Component Weights</h3>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {Object.entries(weights).map(([key, val]) => (
            <div key={key} className="space-y-1">
              <div className="flex justify-between text-xs">
                <span className="text-slate-300">{LABELS[key] || key}</span>
                <span className="font-mono text-emerald-400">{Math.round(val * 100)}%</span>
              </div>
              <input
                type="range"
                min="0"
                max="0.5"
                step="0.05"
                value={val}
                onChange={(e) => setWeights({ ...weights, [key]: Number(e.target.value) })}
                className="w-full accent-emerald-500"
              />
            </div>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {items.map((item) => (
          <div key={item.water_body_id} className="bg-surface border border-border rounded-xl p-4 space-y-3">
            <div className="flex items-center justify-between">
              <div>
                <h3 className="text-sm font-semibold text-slate-100">{item.name}</h3>
                <div className="text-[11px] text-slate-500">{item.district}</div>
              </div>
              <div className="flex items-center gap-2">
                <span className="text-2xl font-mono font-semibold text-emerald-400">{item.composite_score}</span>
                <StatusPill
                  label={item.rating}
                  variant={item.rating === 'Good' ? 'emerald' : item.rating === 'Fair' ? 'lime' : item.rating === 'Watch' ? 'amber' : 'rose'}
                />
              </div>
            </div>
            <div className="space-y-1.5">
              {Object.entries(item.component_scores || {}).map(([k, v]: [string, any]) => (
                <div key={k} className="flex items-center gap-2 text-[11px]">
                  <span className="w-40 text-slate-400 truncate">{LABELS[k] || k}</span>
                  <div className="flex-1 h-1.5 rounded-full bg-charcoal overflow-hidden">
                    <div
                      className={`h-full rounded-full ${v >= 70 ? 'bg-emerald-500' : v >= 50 ? 'bg-amber-500' : 'bg-rose-500'}`}
                      style={{ width: `${Math.min(100, v)}%` }}
                    />
                  </div>
                  <span className="w-9 text-right font-mono text-slate-300">{v}</span>
                </div>
              ))}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
