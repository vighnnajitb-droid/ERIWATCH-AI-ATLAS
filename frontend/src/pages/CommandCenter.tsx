import React, { useEffect, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  Droplets,
  FileSearch,
  MapPin,
  Satellite,
  ShieldCheck,
} from 'lucide-react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { apiFetch } from '../api';
import { DisclaimerBanner, MetricCard, SectionHeader, StatusPill } from '../components/Badges';
import { WaterMap } from '../components/WaterMap';
import { NavKey, WaterBodySummary } from '../types';

export function CommandCenter({
  waterBodies,
  onSelectWaterBody,
  onNavigate,
}: {
  waterBodies: WaterBodySummary[];
  onSelectWaterBody: (id: string) => void;
  onNavigate: (nav: NavKey) => void;
}) {
  const [summary, setSummary] = useState<any>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    apiFetch('/dashboard/summary').then(setSummary).catch((e) => setError(e.message));
  }, []);

  if (error) return <DisclaimerBanner tone="warning" text={`Failed to load dashboard: ${error}`} />;
  if (!summary) return <div className="text-sm text-slate-400 py-10">Loading environmental telemetry…</div>;

  const k = summary.kpis;
  const spreadBars = summary.water_bodies.map((w: any) => ({
    name: w.name.split(' ')[0],
    fillPct: w.fill_ratio_pct ?? 0,
    health: w.health_score ?? 0,
  }));

  return (
    <div className="space-y-5">
      <SectionHeader
        title="Command Center"
        subtitle="Real-time synthesis of monitored Tamil Nadu reservoirs, tanks, wetlands, and inspection priorities."
        action={
          <div className="flex items-center gap-2">
            <StatusPill label="DEMO DATASET" variant="amber" />
            <button
              onClick={() => onNavigate('agent')}
              className="px-3 py-1.5 rounded-lg bg-emerald-500/15 border border-emerald-500/40 text-emerald-300 text-xs font-medium hover:bg-emerald-500/25 transition-colors"
            >
              Launch AI Agent
            </button>
          </div>
        }
      />

      <DisclaimerBanner text={summary.data_disclaimer} />

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3.5">
        <MetricCard
          label="Monitored Digital Twins"
          value={k.total_water_bodies}
          sublabel={`${(k.total_inventory_water_bodies ?? k.total_water_bodies).toLocaleString()} total South India inventory`}
          accent="emerald"
          icon={<Droplets className="w-4 h-4" />}
        />
        <MetricCard
          label="Satellite Observations"
          value={k.total_satellite_observations}
          sublabel={`${k.total_scenes} Sentinel-2-structured scenes`}
          accent="lime"
          icon={<Satellite className="w-4 h-4" />}
        />
        <MetricCard
          label="Latest Water Spread"
          value={`${k.latest_total_spread_km2} km²`}
          sublabel={`${k.aggregate_fill_pct}% of reference surface area`}
          accent="emerald"
          icon={<Activity className="w-4 h-4" />}
        />
        <MetricCard
          label="Inspection Priorities"
          value={k.high_priority_inspections}
          sublabel={`${k.open_alerts} open rule-based alert(s)`}
          accent={k.high_priority_inspections > 0 ? 'rose' : 'emerald'}
          icon={<AlertTriangle className="w-4 h-4" />}
        />
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-3 gap-4">
        <div className="xl:col-span-2 bg-surface border border-border rounded-xl p-4">
          <div className="flex items-center justify-between mb-3">
            <div>
              <h3 className="text-sm font-semibold text-slate-100">Geographic Monitoring Overview</h3>
              <p className="text-[11px] text-slate-400">Click any polygon or marker to open its Digital Twin profile</p>
            </div>
            <button
              onClick={() => onNavigate('map')}
              className="text-xs text-emerald-400 hover:text-emerald-300 flex items-center gap-1"
            >
              <MapPin className="w-3.5 h-3.5" /> Full Map
            </button>
          </div>
          <WaterMap
            waterBodies={waterBodies}
            height="320px"
            onSelectWaterBody={(id) => {
              onSelectWaterBody(id);
              onNavigate('digital-twins');
            }}
          />
        </div>

        <div className="bg-surface border border-border rounded-xl p-4 flex flex-col">
          <h3 className="text-sm font-semibold text-slate-100 mb-1">Aggregate Water-Spread Trend</h3>
          <p className="text-[11px] text-slate-400 mb-3">Combined surface extent (km²) across 8 sites (Jan 2025 – Dec 2026)</p>
          <div className="flex-1 min-h-[260px]">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={summary.aggregate_series}>
                <defs>
                  <linearGradient id="spreadGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="rgb(var(--acc))" stopOpacity={0.32} />
                    <stop offset="95%" stopColor="rgb(var(--acc))" stopOpacity={0.02} />
                  </linearGradient>
                </defs>
                <CartesianGrid stroke="rgb(var(--line))" strokeDasharray="3 3" />
                <XAxis dataKey="month" tick={{ fill: 'rgb(var(--sub))', fontSize: 10 }} tickFormatter={(v) => v.slice(2)} />
                <YAxis tick={{ fill: 'rgb(var(--sub))', fontSize: 10 }} width={36} />
                <Tooltip
                  contentStyle={{ background: 'rgb(var(--surface))', border: '1px solid rgb(var(--line))', borderRadius: 8, fontSize: 12 }}
                />
                <Area type="monotone" dataKey="total_area_km2" name="Total km²" stroke="rgb(var(--acc))" strokeWidth={2} fill="url(#spreadGrad)" />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-3 gap-4">
        <div className="bg-surface border border-border rounded-xl p-4">
          <h3 className="text-sm font-semibold text-slate-100 mb-1">Fill Ratio vs Health Index</h3>
          <p className="text-[11px] text-slate-400 mb-3">Latest observation snapshot per water body</p>
          <div className="h-[220px]">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={spreadBars}>
                <CartesianGrid stroke="rgb(var(--line))" strokeDasharray="3 3" />
                <XAxis dataKey="name" tick={{ fill: 'rgb(var(--sub))', fontSize: 10 }} />
                <YAxis domain={[0, 100]} tick={{ fill: 'rgb(var(--sub))', fontSize: 10 }} width={28} />
                <Tooltip contentStyle={{ background: 'rgb(var(--surface))', border: '1px solid rgb(var(--line))', borderRadius: 8, fontSize: 12 }} />
                <Bar dataKey="fillPct" name="Fill %" fill="rgb(var(--acc))" radius={[4, 4, 0, 0]} />
                <Bar dataKey="health" name="Health Score" fill="rgb(var(--ok))" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-surface border border-border rounded-xl p-4">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-semibold text-slate-100 flex items-center gap-1.5">
              <FileSearch className="w-4 h-4 text-emerald-400" /> Recent Community Reports
            </h3>
            <button onClick={() => onNavigate('community')} className="text-xs text-emerald-400 hover:text-emerald-300">
              View All
            </button>
          </div>
          <div className="space-y-2.5">
            {summary.recent_community_reports.map((r: any) => (
              <div key={r.id} className="p-2.5 rounded-lg bg-charcoal border border-border flex items-start justify-between gap-2">
                <div>
                  <div className="text-xs font-medium text-slate-200">{r.title}</div>
                  <div className="text-[11px] text-slate-500 mt-0.5">{r.water_body_id} · {r.category}</div>
                </div>
                <StatusPill label={r.status} variant={r.status === 'verified' ? 'emerald' : 'amber'} />
              </div>
            ))}
          </div>
        </div>

        <div className="bg-surface border border-border rounded-xl p-4">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-semibold text-slate-100 flex items-center gap-1.5">
              <ShieldCheck className="w-4 h-4 text-lime-400" /> Latest Activity Log
            </h3>
            <span className="text-[11px] text-slate-500">Avg Health: {k.avg_health_score}</span>
          </div>
          <div className="space-y-2">
            {summary.recent_activity.map((log: any) => (
              <div key={log.id} className="text-xs p-2 rounded-lg bg-charcoal border border-border flex justify-between gap-2">
                <div>
                  <span className="font-mono text-emerald-400 text-[11px]">{log.action}</span>
                  <div className="text-[11px] text-slate-500">{log.actor} · {log.entity_type}</div>
                </div>
                <span className="text-[10px] text-slate-500 shrink-0">{log.created_at?.slice(0, 10)}</span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
