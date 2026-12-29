import React, { useEffect, useState } from 'react';
import { Bot } from 'lucide-react';
import {
  Area,
  Bar,
  CartesianGrid,
  ComposedChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { apiFetch } from '../api';
import { DisclaimerBanner, MetricCard, SectionHeader, StatusPill } from '../components/Badges';
import { NavKey, WaterBodySummary } from '../types';

export function DigitalTwinPage({
  waterBodies,
  selectedId,
  onSelectWaterBody,
  onNavigate,
}: {
  waterBodies: WaterBodySummary[];
  selectedId: string;
  onSelectWaterBody: (id: string) => void;
  onNavigate: (nav: NavKey) => void;
}) {
  const [twin, setTwin] = useState<any>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!selectedId) return;
    setError('');
    apiFetch(`/water-bodies/${selectedId}/digital-twin`)
      .then(setTwin)
      .catch((e: any) => setError(e.message || 'Failed to load digital twin.'));
  }, [selectedId]);

  if (error) return <DisclaimerBanner tone="warning" text={error} />;
  if (!twin) return <div className="text-sm text-slate-400 py-10">Loading digital twin profile…</div>;

  const p = twin.profile;
  const combined = twin.observations.map((o: any) => {
    const r = twin.rainfall.find((x: any) => x.observation_date.slice(0, 7) === o.observation_date.slice(0, 7));
    return {
      month: o.observation_date.slice(0, 7),
      area: o.water_area_km2,
      rainfall: r ? r.rainfall_mm : 0,
    };
  });
  const latestObs = twin.observations[twin.observations.length - 1];

  return (
    <div className="space-y-5">
      <SectionHeader
        title={`Digital Twin — ${p.name}`}
        subtitle={`${p.id} · ${p.district}, ${p.state} · ${p.basin} · ${p.category}`}
        action={
          <div className="flex items-center gap-2">
            <select
              value={selectedId}
              onChange={(e) => onSelectWaterBody(e.target.value)}
              className="px-3 py-1.5 rounded-lg bg-surface border border-border text-xs text-slate-200"
            >
              {waterBodies.map((wb) => (
                <option key={wb.id} value={wb.id}>{wb.name}</option>
              ))}
            </select>
            <button
              onClick={() => onNavigate('agent')}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-500/20 border border-emerald-500/40 text-emerald-300 text-xs font-medium hover:bg-emerald-500/30"
            >
              <Bot className="w-3.5 h-3.5" /> Investigate with AI
            </button>
          </div>
        }
      />

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3.5">
        <MetricCard label="Latest Water Spread" value={`${latestObs?.water_area_km2 ?? 'n/a'} km²`} sublabel={`${latestObs?.fill_ratio_pct ?? 'n/a'}% of ${p.reference_area_km2} km²`} accent="emerald" />
        <MetricCard label="Health Index" value={`${twin.health_index?.composite_score ?? 'n/a'} / 100`} sublabel={twin.health_index?.rating} accent={(twin.health_index?.composite_score ?? 0) >= 65 ? 'lime' : 'rose'} />
        <MetricCard label="3M Rainfall Anomaly" value={`${twin.rainfall_context?.rainfall_anomaly_pct ?? 0}%`} sublabel={`${twin.rainfall_context?.cumulative_rainfall_mm ?? 0} mm vs normal`} accent="slate" />
        <MetricCard label="Active Alerts" value={twin.alerts.filter((a: any) => a.status !== 'resolved').length} sublabel={`${twin.community_reports.length} community reports`} accent={twin.alerts.length ? 'amber' : 'emerald'} />
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-3 gap-4">
        <div className="xl:col-span-2 bg-surface border border-border rounded-xl p-4">
          <h3 className="text-sm font-semibold text-slate-100 mb-3">Water-Spread History vs Monthly Rainfall</h3>
          <div className="h-[290px]">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={combined}>
                <CartesianGrid stroke="rgb(var(--line))" strokeDasharray="3 3" />
                <XAxis dataKey="month" tick={{ fill: 'rgb(var(--sub))', fontSize: 10 }} />
                <YAxis yAxisId="left" tick={{ fill: 'rgb(var(--acc))', fontSize: 10 }} width={38} />
                <YAxis yAxisId="right" orientation="right" tick={{ fill: 'rgb(var(--info))', fontSize: 10 }} width={36} />
                <Tooltip contentStyle={{ background: 'rgb(var(--surface))', border: '1px solid rgb(var(--line))', borderRadius: 8, fontSize: 12 }} />
                <Bar yAxisId="right" dataKey="rainfall" name="Rainfall (mm)" fill="rgb(var(--line2))" radius={[3, 3, 0, 0]} />
                <Area yAxisId="left" type="monotone" dataKey="area" name="Spread (km²)" stroke="rgb(var(--acc))" strokeWidth={2} fill="rgb(var(--acc) / 0.13)" />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-surface border border-border rounded-xl p-4 space-y-3">
          <h3 className="text-sm font-semibold text-slate-100">Digital Twin Metadata</h3>
          <div className="space-y-2 text-xs">
            <div className="flex justify-between"><span className="text-slate-500">Coordinates</span><span className="font-mono text-slate-200">{p.latitude.toFixed(4)}°N, {p.longitude.toFixed(4)}°E</span></div>
            <div className="flex justify-between"><span className="text-slate-500">Elevation</span><span className="font-mono text-slate-200">{p.elevation_m} m</span></div>
            <div className="flex justify-between"><span className="text-slate-500">Boundary Area</span><span className="font-mono text-slate-200">{p.boundary_area_km2} km²</span></div>
            <div className="flex justify-between"><span className="text-slate-500">Catchment Area</span><span className="font-mono text-slate-200">{p.catchment_area_km2} km²</span></div>
            <div className="flex justify-between"><span className="text-slate-500">Primary Use</span><span className="text-right text-slate-300 max-w-[170px]">{p.primary_use}</span></div>
            <div className="flex justify-between"><span className="text-slate-500">Data Source</span><StatusPill label={p.data_source_type} variant="amber" /></div>
          </div>
          <div className="pt-2 border-t border-border">
            <div className="text-[11px] font-semibold text-slate-300 mb-1.5">Boundary Screening</div>
            <p className="text-[11px] text-slate-400 leading-relaxed">{twin.encroachment_screening?.summary}</p>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
        <div className="bg-surface border border-border rounded-xl p-4">
          <h3 className="text-sm font-semibold text-slate-100 mb-3">Recent Anomaly Evaluations</h3>
          <div className="space-y-2 max-h-60 overflow-y-auto">
            {twin.anomalies.slice(0, 6).map((a: any) => (
              <div key={a.id} className="p-2.5 rounded-lg bg-charcoal border border-border text-xs">
                <div className="flex items-center justify-between mb-1">
                  <span className="font-mono text-slate-300">{a.observation_date.slice(0, 10)}</span>
                  <StatusPill label={`${a.severity} (z=${a.seasonal_z_score})`} variant={a.severity === 'high' ? 'rose' : a.severity === 'moderate' ? 'amber' : 'emerald'} />
                </div>
                <p className="text-slate-400 text-[11px]">{a.reason}</p>
              </div>
            ))}
          </div>
        </div>

        <div className="bg-surface border border-border rounded-xl p-4">
          <h3 className="text-sm font-semibold text-slate-100 mb-3">Community Reports & Inspections</h3>
          <div className="space-y-2 max-h-60 overflow-y-auto">
            {twin.community_reports.map((c: any) => (
              <div key={c.id} className="p-2.5 rounded-lg bg-charcoal border border-border text-xs flex justify-between gap-2">
                <div>
                  <div className="font-medium text-slate-200">{c.title}</div>
                  <div className="text-[11px] text-slate-500">{c.category} · {c.reporter_alias}</div>
                </div>
                <StatusPill label={c.status} variant={c.status === 'verified' ? 'emerald' : 'amber'} />
              </div>
            ))}
            {twin.community_reports.length === 0 && (
              <p className="text-xs text-slate-500">No community reports recorded for this water body yet.</p>
            )}
          </div>
        </div>
      </div>

      <DisclaimerBanner text={p.source_notes} />
    </div>
  );
}
