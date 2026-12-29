import React, { useEffect, useState } from 'react';
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { apiFetch } from '../api';
import { DisclaimerBanner, MetricCard, SectionHeader, StatusPill } from '../components/Badges';
import { WaterBodySummary } from '../types';

export function ChangeDetectionPage({
  waterBodies,
  selectedId,
  onSelectWaterBody,
}: {
  waterBodies: WaterBodySummary[];
  selectedId: string;
  onSelectWaterBody: (id: string) => void;
}) {
  const [data, setData] = useState<any>(null);

  useEffect(() => {
    if (!selectedId) return;
    apiFetch(`/change-detection/${selectedId}`).then(setData).catch(() => {});
  }, [selectedId]);

  const a = data?.analysis;
  const chartData = (data?.history || []).map((o: any) => ({
    month: o.observation_date.slice(0, 7),
    area: o.water_area_km2,
    cloud: o.cloud_cover_pct,
  }));

  return (
    <div className="space-y-5">
      <SectionHeader
        title="Multi-Temporal Change Detection"
        subtitle="Compare water-spread observations across seasons and years, accounting for cloud reliability."
        action={
          <select
            value={selectedId}
            onChange={(e) => onSelectWaterBody(e.target.value)}
            className="px-3 py-1.5 rounded-lg bg-surface border border-border text-xs text-slate-200"
          >
            {waterBodies.map((wb) => (
              <option key={wb.id} value={wb.id}>{wb.name}</option>
            ))}
          </select>
        }
      />

      {a && a.status === 'ok' && (
        <>
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-3.5">
            <MetricCard label="Baseline Area" value={`${a.baseline_area_km2} km²`} sublabel={a.baseline_date.slice(0, 10)} accent="slate" />
            <MetricCard label="Comparison Area" value={`${a.comparison_area_km2} km²`} sublabel={a.comparison_date.slice(0, 10)} accent="emerald" />
            <MetricCard
              label="Variation (%)"
              value={`${a.delta_pct >= 0 ? '+' : ''}${a.delta_pct}%`}
              sublabel={`${a.delta_area_km2 >= 0 ? '+' : ''}${a.delta_area_km2} km²`}
              accent={a.delta_pct < -10 ? 'rose' : a.delta_pct > 10 ? 'lime' : 'emerald'}
            />
            <MetricCard
              label="Seasonal Deviation"
              value={`${a.seasonal_deviation_pct >= 0 ? '+' : ''}${a.seasonal_deviation_pct}%`}
              sublabel={`Median: ${a.seasonal_median_km2} km²`}
              accent={a.seasonal_deviation_pct < -15 ? 'amber' : 'emerald'}
            />
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <StatusPill
              label={`Classification: ${a.change_type.replace('_', ' ')}`}
              variant={a.change_type === 'unusual_reduction' ? 'rose' : a.change_type === 'reduction' ? 'amber' : 'emerald'}
            />
            <StatusPill label={a.persistent_decline ? 'Persistent declining trend' : 'No persistent decline'} variant={a.persistent_decline ? 'rose' : 'neutral'} />
            <StatusPill label={`Recent slope: ${a.recent_slope_km2_per_month} km²/mo`} variant="neutral" />
          </div>

          <DisclaimerBanner text={`Data Quality Note: ${a.reliability_note}`} />
        </>
      )}

      <div className="bg-surface border border-border rounded-xl p-4">
        <h3 className="text-sm font-semibold text-slate-100 mb-3">Historical Water-Spread & Cloud Cover</h3>
        <div className="h-[320px]">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={chartData}>
              <CartesianGrid stroke="rgb(var(--line))" strokeDasharray="3 3" />
              <XAxis dataKey="month" tick={{ fill: 'rgb(var(--sub))', fontSize: 10 }} />
              <YAxis yAxisId="left" tick={{ fill: 'rgb(var(--acc))', fontSize: 10 }} width={40} />
              <YAxis yAxisId="right" orientation="right" tick={{ fill: 'rgb(var(--sub))', fontSize: 10 }} width={32} />
              <Tooltip contentStyle={{ background: 'rgb(var(--surface))', border: '1px solid rgb(var(--line))', borderRadius: 8, fontSize: 12 }} />
              <Line yAxisId="left" type="monotone" dataKey="area" name="Water Area (km²)" stroke="rgb(var(--acc))" strokeWidth={2.5} dot={{ r: 2.5 }} />
              <Line yAxisId="right" type="monotone" dataKey="cloud" name="Cloud %" stroke="rgb(var(--sub))" strokeDasharray="4 4" strokeWidth={1.5} dot={false} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  );
}
