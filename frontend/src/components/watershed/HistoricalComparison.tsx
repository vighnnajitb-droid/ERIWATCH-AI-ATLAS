import React, { useEffect, useState } from 'react';
import { BarChart3 } from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { apiFetch } from '../../api';
import { DisclaimerBanner, StatusPill } from '../Badges';

const PALETTE = ['rgb(var(--acc))', 'rgb(var(--acc2))', 'rgb(var(--info))', 'rgb(var(--warn))'];

export function HistoricalComparison({ lakes }: { lakes: any[] }) {
  const [selectedIds, setSelectedIds] = useState<string[]>(['WB-TN-001', 'WB-TN-006']);
  const [mode, setMode] = useState<'area' | 'norm'>('norm');
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const toggleId = (id: string) => {
    setSelectedIds((prev) => {
      if (prev.includes(id)) {
        return prev.length > 2 ? prev.filter((x) => x !== id) : prev;
      }
      if (prev.length >= 4) return prev;
      return [...prev, id];
    });
  };

  useEffect(() => {
    if (selectedIds.length < 2) return;
    setLoading(true);
    setError('');
    apiFetch(`/watershed/compare-lakes?ids=${selectedIds.join(',')}`)
      .then(setData)
      .catch((e: any) => setError(e.message || 'Failed to compare lakes.'))
      .finally(() => setLoading(false));
  }, [selectedIds]);

  return (
    <div className="bg-surface border border-border rounded-xl p-4 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="text-sm font-semibold text-slate-100 flex items-center gap-1.5">
            <BarChart3 className="w-4 h-4 text-lime-400" /> Historical Lake Comparison
          </h3>
          <p className="text-[11px] text-slate-400">
            Select 2–4 water bodies to compare water-spread history over common available observation months.
          </p>
        </div>
        <div className="flex items-center gap-1 bg-charcoal p-1 rounded-lg border border-border text-xs">
          <button
            onClick={() => setMode('norm')}
            className={`px-2.5 py-1 rounded transition-colors ${mode === 'norm' ? 'bg-lime-500/20 text-lime-300' : 'text-slate-400'}`}
          >
            Normalized (% peak)
          </button>
          <button
            onClick={() => setMode('area')}
            className={`px-2.5 py-1 rounded transition-colors ${mode === 'area' ? 'bg-emerald-500/20 text-emerald-300' : 'text-slate-400'}`}
          >
            Raw Area (km²)
          </button>
        </div>
      </div>

      {/* Multi-select chips */}
      <div className="flex flex-wrap gap-1.5">
        {lakes.map((l) => {
          const active = selectedIds.includes(l.id);
          const colorIdx = selectedIds.indexOf(l.id);
          return (
            <button
              key={l.id}
              onClick={() => toggleId(l.id)}
              className={`px-2.5 py-1 rounded-full text-[11px] border transition-colors flex items-center gap-1.5 ${
                active
                  ? 'bg-charcoal border-emerald-500/50 text-slate-100'
                  : 'bg-obsidian border-border text-slate-400 hover:border-border-strong'
              }`}
            >
              {active && (
                <span
                  className="w-2 h-2 rounded-full"
                  style={{ backgroundColor: PALETTE[colorIdx % PALETTE.length] }}
                />
              )}
              {l.name}
            </button>
          );
        })}
      </div>

      {error && <DisclaimerBanner tone="warning" text={error} />}
      {loading && <div className="text-xs text-slate-400">Aligning common observation periods…</div>}

      {data && !loading && (
        <>
          <div className="flex flex-wrap items-center gap-2 text-[11px] text-slate-400">
            <StatusPill label={`Common Period: ${data.common_period}`} variant="neutral" />
            <StatusPill label={`${data.common_month_count} shared month(s)`} variant="emerald" />
            <StatusPill label="DEMONSTRATION DATA" variant="amber" />
          </div>

          <div className="grid grid-cols-1 xl:grid-cols-3 gap-4">
            <div className="xl:col-span-2 h-[290px] bg-charcoal border border-border rounded-lg p-3">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={data.series}>
                  <CartesianGrid stroke="rgb(var(--line))" strokeDasharray="3 3" />
                  <XAxis dataKey="month" tick={{ fill: 'rgb(var(--sub))', fontSize: 10 }} />
                  <YAxis tick={{ fill: 'rgb(var(--sub))', fontSize: 10 }} width={38} unit={mode === 'norm' ? '%' : ''} />
                  <Tooltip contentStyle={{ background: 'rgb(var(--surface))', border: '1px solid rgb(var(--line))', borderRadius: 8, fontSize: 12 }} />
                  <Legend wrapperStyle={{ fontSize: 11 }} />
                  {data.lakes.map((meta: any, idx: number) => (
                    <Line
                      key={meta.id}
                      type="monotone"
                      dataKey={`${meta.id}_${mode}`}
                      name={meta.name}
                      stroke={PALETTE[idx % PALETTE.length]}
                      strokeWidth={2.2}
                      dot={{ r: 2 }}
                      connectNulls={false}
                    />
                  ))}
                </LineChart>
              </ResponsiveContainer>
            </div>

            <div className="h-[290px] bg-charcoal border border-border rounded-lg p-3">
              <div className="text-[11px] text-slate-400 mb-1">Average Rainfall Context (mm)</div>
              <ResponsiveContainer width="100%" height="92%">
                <BarChart data={data.series.slice(-12)}>
                  <CartesianGrid stroke="rgb(var(--line))" strokeDasharray="3 3" />
                  <XAxis dataKey="month" tick={{ fill: 'rgb(var(--sub))', fontSize: 10 }} />
                  <YAxis tick={{ fill: 'rgb(var(--sub))', fontSize: 10 }} width={32} />
                  <Tooltip contentStyle={{ background: 'rgb(var(--surface))', border: '1px solid rgb(var(--line))', borderRadius: 8, fontSize: 12 }} />
                  <Bar dataKey="avg_rainfall_mm" name="Avg Rain (mm)" fill="rgb(var(--info))" radius={[3, 3, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="text-left text-slate-400 border-b border-border bg-charcoal">
                  <th className="p-2.5">Water Body</th>
                  <th className="p-2.5">Min (km²)</th>
                  <th className="p-2.5">Max (km²)</th>
                  <th className="p-2.5">Latest (km²)</th>
                  <th className="p-2.5">Observed Date</th>
                  <th className="p-2.5">Seasonal Dev</th>
                  <th className="p-2.5">3M Rain (mm)</th>
                  <th className="p-2.5">Source</th>
                </tr>
              </thead>
              <tbody>
                {data.lakes.map((l: any, idx: number) => (
                  <tr key={l.id} className="border-b border-border/50 text-slate-200">
                    <td className="p-2.5 font-medium flex items-center gap-2">
                      <span className="w-2.5 h-2.5 rounded-full shrink-0" style={{ backgroundColor: PALETTE[idx % PALETTE.length] }} />
                      {l.name}
                    </td>
                    <td className="p-2.5 font-mono">{l.min_area_km2 ?? 'Data unavailable'}</td>
                    <td className="p-2.5 font-mono">{l.max_area_km2 ?? 'Data unavailable'}</td>
                    <td className="p-2.5 font-mono text-emerald-300">{l.latest_area_km2 ?? 'Data unavailable'}</td>
                    <td className="p-2.5 font-mono text-slate-400">{l.latest_observation_date?.slice(0, 10) ?? 'Data unavailable'}</td>
                    <td className={`p-2.5 font-mono ${(l.seasonal_variation_pct ?? 0) < -15 ? 'text-rose-400' : 'text-emerald-400'}`}>
                      {l.seasonal_variation_pct != null ? `${l.seasonal_variation_pct >= 0 ? '+' : ''}${l.seasonal_variation_pct}%` : 'Data unavailable'}
                    </td>
                    <td className="p-2.5 font-mono text-sky-300">{l.recent_3m_rainfall_mm ?? 'Data unavailable'}</td>
                    <td className="p-2.5"><StatusPill label={l.data_source_type} variant="amber" /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <DisclaimerBanner text={data.data_integrity} />
        </>
      )}
    </div>
  );
}
