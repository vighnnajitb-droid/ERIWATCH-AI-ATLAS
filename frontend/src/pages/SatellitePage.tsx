import React, { useEffect, useState } from 'react';
import { Play, Satellite } from 'lucide-react';
import { apiFetch } from '../api';
import { DisclaimerBanner, MetricCard, SectionHeader, StatusPill } from '../components/Badges';
import { RasterCanvas } from '../components/RasterCanvas';
import { WaterBodySummary } from '../types';

export function SatellitePage({
  waterBodies,
  selectedId,
  onSelectWaterBody,
}: {
  waterBodies: WaterBodySummary[];
  selectedId: string;
  onSelectWaterBody: (id: string) => void;
}) {
  const [bandSpec, setBandSpec] = useState<any>(null);
  const [compareData, setCompareData] = useState<any>(null);
  const [mndwiThreshold, setMndwiThreshold] = useState<string>('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    apiFetch('/satellite/band-spec').then(setBandSpec).catch(() => {});
  }, []);

  const runComparison = async (wbId: string, thr?: string) => {
    setLoading(true);
    setError('');
    try {
      const q = thr && thr !== '' ? `&mndwi_threshold=${thr}` : '';
      const res = await apiFetch(`/satellite/compare?water_body_id=${wbId}${q}`);
      setCompareData(res);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (selectedId) runComparison(selectedId, mndwiThreshold);
  }, [selectedId]);

  return (
    <div className="space-y-5">
      <SectionHeader
        title="Satellite Analysis (NDWI & MNDWI)"
        subtitle="Copernicus Sentinel-2 band processing with SCL cloud masking, Otsu thresholding, and before/after comparison."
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
            <input
              type="number"
              step="0.05"
              min="-0.5"
              max="0.5"
              placeholder="Auto Otsu"
              value={mndwiThreshold}
              onChange={(e) => setMndwiThreshold(e.target.value)}
              className="w-24 px-2.5 py-1.5 rounded-lg bg-surface border border-border text-xs text-slate-200"
            />
            <button
              onClick={() => runComparison(selectedId, mndwiThreshold)}
              disabled={loading}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-500/20 border border-emerald-500/40 text-emerald-300 text-xs font-medium hover:bg-emerald-500/30 disabled:opacity-50"
            >
              <Play className="w-3.5 h-3.5" /> {loading ? 'Processing…' : 'Process Scenes'}
            </button>
          </div>
        }
      />

      <DisclaimerBanner
        tone="warning"
        text="Test rasters processed below are clearly labeled synthetic Sentinel-2-structured multi-band scenes (.npz) demonstrating real NDWI/MNDWI band math and cloud masking. Optical imagery estimates horizontal surface spread ONLY — never water depth or volume."
      />

      {error && <DisclaimerBanner tone="warning" text={error} />}

      {compareData && (
        <>
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-3.5">
            <MetricCard
              label="Baseline Area (MNDWI)"
              value={`${compareData.baseline.mndwi.water_area_km2.toFixed(3)} km²`}
              sublabel={`${compareData.baseline_date.slice(0, 10)} · thr ${compareData.baseline.mndwi.threshold_used}`}
              accent="slate"
            />
            <MetricCard
              label="Latest Area (MNDWI)"
              value={`${compareData.comparison.mndwi.water_area_km2.toFixed(3)} km²`}
              sublabel={`${compareData.comparison_date.slice(0, 10)} · thr ${compareData.comparison.mndwi.threshold_used}`}
              accent="emerald"
            />
            <MetricCard
              label="Net Surface Change"
              value={`${compareData.comparison_diff.delta_pct >= 0 ? '+' : ''}${compareData.comparison_diff.delta_pct}%`}
              sublabel={`${compareData.comparison_diff.delta_area_km2 >= 0 ? '+' : ''}${compareData.comparison_diff.delta_area_km2.toFixed(3)} km² (${compareData.comparison_diff.change_classification})`}
              accent={compareData.comparison_diff.delta_pct < -5 ? 'rose' : 'lime'}
            />
            <MetricCard
              label="Cloud Screening"
              value={`${compareData.comparison.quality.cloud_cover_pct}%`}
              sublabel={`Valid pixels: ${compareData.comparison.quality.valid_pixel_pct}% (${compareData.comparison.quality.quality_flag})`}
              accent={compareData.comparison.quality.cloud_cover_pct > 20 ? 'amber' : 'emerald'}
              icon={<Satellite className="w-4 h-4" />}
            />
          </div>

          <div className="bg-surface border border-border rounded-xl p-5">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-sm font-semibold text-slate-100">Processed Raster Outputs (96×96 test bands, 20m grid)</h3>
              <StatusPill label="synthetic_test_raster" variant="amber" />
            </div>
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 justify-items-center">
              <RasterCanvas grid={compareData.baseline.preview_grids.mndwi} mode="index" label={`Baseline MNDWI (${compareData.baseline_date.slice(0, 7)})`} />
              <RasterCanvas grid={compareData.comparison.preview_grids.mndwi} mode="index" label={`Latest MNDWI (${compareData.comparison_date.slice(0, 7)})`} />
              <RasterCanvas grid={compareData.comparison.preview_grids.water_mask} mode="mask" label="Classified Water Mask (Latest)" />
              <RasterCanvas grid={compareData.comparison_diff.change_grid} mode="change" label="Change Map (Gain/Loss)" />
            </div>
            <div className="flex flex-wrap justify-center gap-5 mt-4 text-[11px] text-slate-400">
              <span className="flex items-center gap-1.5"><span className="w-2.5 h-2.5 rounded bg-[rgb(var(--info))]" /> Persistent water</span>
              <span className="flex items-center gap-1.5"><span className="w-2.5 h-2.5 rounded bg-lime-500" /> Water expansion</span>
              <span className="flex items-center gap-1.5"><span className="w-2.5 h-2.5 rounded bg-rose-500" /> Water reduction</span>
            </div>
          </div>
        </>
      )}

      {bandSpec && (
        <div className="bg-surface border border-border rounded-xl p-4">
          <h3 className="text-sm font-semibold text-slate-100 mb-2">Sentinel-2 Band Reference & Spectral Formulas</h3>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3 mb-3 text-xs font-mono">
            <div className="p-2.5 rounded-lg bg-charcoal border border-border text-emerald-300">NDWI = {bandSpec.formulas.NDWI}</div>
            <div className="p-2.5 rounded-lg bg-charcoal border border-border text-lime-300">MNDWI = {bandSpec.formulas.MNDWI}</div>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="text-left text-slate-500 border-b border-border">
                  <th className="py-2 pr-3">Band</th>
                  <th className="py-2 pr-3">Name</th>
                  <th className="py-2 pr-3">Wavelength</th>
                  <th className="py-2 pr-3">Resolution</th>
                  <th className="py-2">Purpose in ERIWATCH AI</th>
                </tr>
              </thead>
              <tbody>
                {bandSpec.bands.map((b: any) => (
                  <tr key={b.band} className="border-b border-border/50 text-slate-300">
                    <td className="py-2 pr-3 font-mono text-emerald-400">{b.band}</td>
                    <td className="py-2 pr-3">{b.name}</td>
                    <td className="py-2 pr-3 font-mono">{b.wavelength_nm ? `${b.wavelength_nm} nm` : 'Mask'}</td>
                    <td className="py-2 pr-3 font-mono">{b.resolution_m} m</td>
                    <td className="py-2 text-slate-400">{b.use}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
