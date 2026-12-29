import React, { useState } from 'react';
import { Layers, Search } from 'lucide-react';
import { SectionHeader, StatusPill } from '../components/Badges';
import { WaterMap } from '../components/WaterMap';
import { NavKey, WaterBodySummary } from '../types';

export function MapPage({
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
  const [search, setSearch] = useState('');
  const [category, setCategory] = useState('all');
  const [showBoundaries, setShowBoundaries] = useState(true);
  const [showCatchments, setShowCatchments] = useState(false);

  const filtered = waterBodies.filter((wb) => {
    const matchText =
      wb.name.toLowerCase().includes(search.toLowerCase()) ||
      wb.district.toLowerCase().includes(search.toLowerCase()) ||
      wb.id.toLowerCase().includes(search.toLowerCase());
    const matchCat = category === 'all' || wb.category === category;
    return matchText && matchCat;
  });

  const selected = waterBodies.find((w) => w.id === selectedId) || filtered[0];

  return (
    <div className="space-y-4">
      <SectionHeader
        title="Water Intelligence Map"
        subtitle="Interactive Leaflet GIS monitoring of reservoirs, lakes, irrigation tanks, and wetlands across Tamil Nadu."
        action={
          <div className="flex flex-wrap items-center gap-2">
            <label className="flex items-center gap-1.5 text-xs text-slate-300 bg-surface border border-border px-2.5 py-1.5 rounded-lg cursor-pointer">
              <input type="checkbox" checked={showBoundaries} onChange={(e) => setShowBoundaries(e.target.checked)} className="accent-emerald-500" />
              Boundaries
            </label>
            <label className="flex items-center gap-1.5 text-xs text-slate-300 bg-surface border border-border px-2.5 py-1.5 rounded-lg cursor-pointer">
              <input type="checkbox" checked={showCatchments} onChange={(e) => setShowCatchments(e.target.checked)} className="accent-emerald-500" />
              Catchments
            </label>
          </div>
        }
      />

      <div className="grid grid-cols-1 xl:grid-cols-4 gap-4">
        <div className="xl:col-span-3 space-y-3">
          <div className="flex flex-wrap gap-2 items-center">
            <div className="relative flex-1 min-w-[200px]">
              <Search className="w-3.5 h-3.5 text-slate-500 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Filter by water body name, district, or ID…"
                className="w-full pl-8 pr-3 py-1.5 rounded-lg bg-surface border border-border text-xs text-slate-100 placeholder-slate-500 focus:outline-none focus:border-emerald-500/60"
              />
            </div>
            <select
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              className="px-3 py-1.5 rounded-lg bg-surface border border-border text-xs text-slate-200 focus:outline-none focus:border-emerald-500/60"
            >
              <option value="all">All Categories</option>
              <option value="reservoir">Reservoir</option>
              <option value="lake">Lake</option>
              <option value="tank">Traditional Tank</option>
              <option value="wetland">Wetland</option>
            </select>
            <span className="text-[11px] text-slate-500 flex items-center gap-1">
              <Layers className="w-3.5 h-3.5" /> {filtered.length} visible
            </span>
          </div>

          <WaterMap
            waterBodies={filtered}
            selectedId={selected?.id}
            showBoundaries={showBoundaries}
            showCatchments={showCatchments}
            height="540px"
            onSelectWaterBody={(id) => onSelectWaterBody(id)}
          />
          <div className="flex flex-wrap items-center gap-4 text-[11px] text-slate-400">
            <span className="flex items-center gap-1.5"><span className="w-2.5 h-2.5 rounded-full bg-emerald-500" /> Within normal range</span>
            <span className="flex items-center gap-1.5"><span className="w-2.5 h-2.5 rounded-full bg-amber-500" /> Moderate watch / anomaly</span>
            <span className="flex items-center gap-1.5"><span className="w-2.5 h-2.5 rounded-full bg-rose-500" /> High-priority inspection</span>
          </div>
        </div>

        <div className="bg-surface border border-border rounded-xl p-4 space-y-3 h-fit">
          <h3 className="text-sm font-semibold text-slate-100">Selected Water Body</h3>
          {selected ? (
            <div className="space-y-3">
              <div>
                <div className="text-base font-semibold text-emerald-300">{selected.name}</div>
                <div className="text-xs text-slate-400">{selected.id} · {selected.district} · {selected.category}</div>
              </div>
              <div className="grid grid-cols-2 gap-2 text-xs">
                <div className="p-2.5 rounded-lg bg-charcoal border border-border">
                  <div className="text-[10px] text-slate-500 uppercase">Latest Spread</div>
                  <div className="font-mono font-semibold text-slate-100 mt-0.5">
                    {selected.latest_observation?.water_area_km2 ?? 'n/a'} km²
                  </div>
                </div>
                <div className="p-2.5 rounded-lg bg-charcoal border border-border">
                  <div className="text-[10px] text-slate-500 uppercase">Fill Ratio</div>
                  <div className="font-mono font-semibold text-emerald-400 mt-0.5">
                    {selected.latest_observation?.fill_ratio_pct ?? 'n/a'}%
                  </div>
                </div>
                <div className="p-2.5 rounded-lg bg-charcoal border border-border">
                  <div className="text-[10px] text-slate-500 uppercase">Health Index</div>
                  <div className="font-mono font-semibold text-lime-400 mt-0.5">
                    {selected.health_score ?? 'n/a'} / 100
                  </div>
                </div>
                <div className="p-2.5 rounded-lg bg-charcoal border border-border">
                  <div className="text-[10px] text-slate-500 uppercase">Open Alerts</div>
                  <div className="font-mono font-semibold text-slate-100 mt-0.5">{selected.open_alerts ?? 0}</div>
                </div>
              </div>
              <div className="flex flex-wrap gap-1.5">
                <StatusPill
                  label={selected.health_rating || 'Unknown'}
                  variant={(selected.health_score ?? 0) >= 75 ? 'emerald' : (selected.health_score ?? 0) >= 55 ? 'amber' : 'rose'}
                />
                {selected.is_anomalous && <StatusPill label={`Anomaly: ${selected.anomaly_severity}`} variant="rose" />}
              </div>
              <div className="text-[11px] text-slate-500 font-mono">
                {selected.latitude.toFixed(4)}°N, {selected.longitude.toFixed(4)}°E
              </div>
              <div className="space-y-2 pt-1">
                <button
                  onClick={() => onNavigate('digital-twins')}
                  className="w-full py-2 rounded-lg bg-emerald-500/20 border border-emerald-500/40 text-emerald-300 text-xs font-medium hover:bg-emerald-500/30 transition-colors"
                >
                  Open Digital Twin
                </button>
                <button
                  onClick={() => onNavigate('agent')}
                  className="w-full py-2 rounded-lg bg-charcoal border border-border text-slate-200 text-xs font-medium hover:border-emerald-500/40 transition-colors"
                >
                  Run AI Investigation
                </button>
              </div>
            </div>
          ) : (
            <p className="text-xs text-slate-500">Select a water body from the map.</p>
          )}
        </div>
      </div>
    </div>
  );
}
