import React, { useEffect, useState } from 'react';
import {
  Area,
  Bar,
  BarChart,
  CartesianGrid,
  ComposedChart,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { apiFetch } from '../api';
import { DisclaimerBanner, MetricCard, SectionHeader, StatusPill } from '../components/Badges';
import { WaterBodySummary } from '../types';

export function PredictionCenterPage({
  waterBodies,
  selectedId,
  onSelectWaterBody,
}: {
  waterBodies: WaterBodySummary[];
  selectedId: string;
  onSelectWaterBody: (id: string) => void;
}) {
  const [data, setData] = useState<any>(null);
  const [horizon, setHorizon] = useState(3);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!selectedId) return;
    setError('');
    apiFetch(`/predictions/${selectedId}?horizon_months=${horizon}`)
      .then(setData)
      .catch((e: any) => setError(e.message || 'Failed to load predictions.'));
  }, [selectedId, horizon]);

  if (error) return <DisclaimerBanner tone="warning" text={error} />;
  if (!data) return <div className="text-sm text-slate-400 py-10">Running anomaly detection & experimental forecast…</div>;

  const fc = data.forecast;
  const chartRows = [
    ...data.history.map((h: any) => ({
      date: h.observation_date.slice(0, 7),
      actual: h.water_area_km2,
      predicted: null,
      band: null,
    })),
    ...(fc.forecasts || []).map((f: any) => ({
      date: f.target_date.slice(0, 7),
      actual: null,
      predicted: f.predicted_area_km2,
      band: [f.lower_bound_km2, f.upper_bound_km2],
    })),
  ];

  const factors = data.explainability?.top_contributing_factors || [];
  const latestAnom = data.latest_anomaly;

  return (
    <div className="space-y-5">
      <SectionHeader
        title="AI Prediction Center"
        subtitle="Hybrid Isolation Forest anomaly detection & experimental Random Forest / XGBoost water-spread forecasting."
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
            <select
              value={horizon}
              onChange={(e) => setHorizon(Number(e.target.value))}
              className="px-3 py-1.5 rounded-lg bg-surface border border-border text-xs text-slate-200"
            >
              <option value={1}>1-month horizon</option>
              <option value={3}>3-month horizon</option>
              <option value={6}>6-month horizon</option>
            </select>
          </div>
        }
      />

      <DisclaimerBanner tone="warning" text={fc.confidence_note} />

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3.5">
        <MetricCard label="Forecast Model" value={fc.model_name.replace('Regressor', '')} sublabel={`${fc.model_version} (experimental)`} accent="lime" />
        <MetricCard label="Holdout MAE" value={fc.metrics?.mae_km2 != null ? `${fc.metrics.mae_km2} km²` : 'n/a'} sublabel={`RMSE: ${fc.metrics?.rmse_km2 ?? 'n/a'} km²`} accent="emerald" />
        <MetricCard
          label="Latest Anomaly Score"
          value={latestAnom ? latestAnom.anomaly_score.toFixed(3) : 'n/a'}
          sublabel={latestAnom ? `Severity: ${latestAnom.severity}` : ''}
          accent={latestAnom?.severity === 'high' ? 'rose' : latestAnom?.severity === 'moderate' ? 'amber' : 'emerald'}
        />
        <MetricCard
          label="Seasonal Z-Score"
          value={latestAnom ? latestAnom.seasonal_z_score.toFixed(2) : 'n/a'}
          sublabel={latestAnom?.is_anomaly ? 'Flagged unusual' : 'Within envelope'}
          accent={latestAnom?.is_anomaly ? 'rose' : 'emerald'}
        />
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-3 gap-4">
        <div className="xl:col-span-2 bg-surface border border-border rounded-xl p-4">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-semibold text-slate-100">Historical Spread & Experimental Forecast</h3>
            <StatusPill label="EXPERIMENTAL" variant="amber" />
          </div>
          <div className="h-[300px]">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={chartRows}>
                <CartesianGrid stroke="rgb(var(--line))" strokeDasharray="3 3" />
                <XAxis dataKey="date" tick={{ fill: 'rgb(var(--sub))', fontSize: 10 }} />
                <YAxis tick={{ fill: 'rgb(var(--sub))', fontSize: 10 }} width={38} />
                <Tooltip contentStyle={{ background: 'rgb(var(--surface))', border: '1px solid rgb(var(--line))', borderRadius: 8, fontSize: 12 }} />
                <Area dataKey="band" name="Uncertainty Range" stroke="none" fill="rgb(var(--acc2) / 0.14)" />
                <Line type="monotone" dataKey="actual" name="Observed (km²)" stroke="rgb(var(--acc))" strokeWidth={2.5} dot={{ r: 2.5 }} />
                <Line type="monotone" dataKey="predicted" name="Forecast (km²)" stroke="rgb(var(--acc2))" strokeDasharray="5 5" strokeWidth={2.5} dot={{ r: 3.5 }} />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-surface border border-border rounded-xl p-4 space-y-3">
          <h3 className="text-sm font-semibold text-slate-100">Anomaly Feature Attribution</h3>
          <p className="text-[11px] text-slate-400">{data.explainability?.method}</p>
          <div className="h-[190px]">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={factors} layout="vertical">
                <CartesianGrid stroke="rgb(var(--line))" strokeDasharray="3 3" />
                <XAxis type="number" domain={[0, 1]} tick={{ fill: 'rgb(var(--sub))', fontSize: 10 }} />
                <YAxis type="category" dataKey="feature" tick={{ fill: 'rgb(var(--ink2))', fontSize: 10 }} width={110} />
                <Tooltip contentStyle={{ background: 'rgb(var(--surface))', border: '1px solid rgb(var(--line))', borderRadius: 8, fontSize: 12 }} />
                <Bar dataKey="relative_weight" name="Relative Weight" fill="rgb(var(--acc))" radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
          <p className="text-[11px] text-slate-500 leading-relaxed">{data.explainability?.causal_caveat}</p>
        </div>
      </div>
    </div>
  );
}
