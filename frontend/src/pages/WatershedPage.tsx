import React, { useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle,
  ArrowRight,
  Droplets,
  ExternalLink,
  GitBranch,
  Layers,
  MapPin,
  Radio,
  Search,
  Waves,
} from 'lucide-react';
import {
  Area,
  Bar,
  BarChart,
  CartesianGrid,
  ComposedChart,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { apiFetch } from '../api';
import { DisclaimerBanner, MetricCard, SectionHeader, StatusPill } from '../components/Badges';
import { HydroLayerFlags, HydrologicalMap } from '../components/HydrologicalMap';
import { ConnectivityExplorer } from '../components/watershed/ConnectivityExplorer';
import { HistoricalComparison } from '../components/watershed/HistoricalComparison';
import { SouthIndiaInventory } from '../components/watershed/SouthIndiaInventory';
import { WatershedInvestigator } from '../components/watershed/WatershedInvestigator';
import { AuthUser, NavKey } from '../types';

const LAYER_META: { key: keyof HydroLayerFlags; label: string; dot: string }[] = [
  { key: 'watersheds', label: 'Watersheds', dot: 'bg-indigo-400' },
  { key: 'catchments', label: 'Catchments', dot: 'bg-teal-400' },
  { key: 'lakes', label: 'Lakes', dot: 'bg-emerald-400' },
  { key: 'rivers', label: 'Rivers', dot: 'bg-sky-400' },
  { key: 'stations', label: 'Stations', dot: 'bg-violet-400' },
  { key: 'community', label: 'Community', dot: 'bg-amber-400' },
  { key: 'alerts', label: 'Alerts', dot: 'bg-rose-400' },
];

export function WatershedPage({
  user,
  onSelectWaterBody,
  onNavigate,
}: {
  user: AuthUser | null;
  onSelectWaterBody: (id: string) => void;
  onNavigate: (nav: NavKey) => void;
}) {
  const [data, setData] = useState<any>(null);
  const [error, setError] = useState('');
  const [activeBasin, setActiveBasin] = useState<string>('all');
  const [leftTab, setLeftTab] = useState<'lakes' | 'rivers'>('lakes');
  const [search, setSearch] = useState('');
  const [selectedLake, setSelectedLake] = useState<any>(null);
  const [selectedRiver, setSelectedRiver] = useState<any>(null);
  const [connectivity, setConnectivity] = useState<any>(null);
  const [connLoading, setConnLoading] = useState(false);
  const [highlightActive, setHighlightActive] = useState(false);
  const [layers, setLayers] = useState<HydroLayerFlags>({
    watersheds: true,
    catchments: true,
    lakes: true,
    rivers: true,
    stations: true,
    community: true,
    alerts: true,
  });

  useEffect(() => {
    apiFetch('/watershed/intelligence')
      .then((res) => {
        setData(res);
        const firstLake = res.watersheds?.[0]?.water_bodies?.[0];
        if (firstLake) setSelectedLake(firstLake);
      })
      .catch((e: any) => setError(e.message || 'Failed to load hydrological intelligence.'));
  }, []);

  const loadConnectivity = (wbId: string, enableHighlight = true) => {
    setConnLoading(true);
    apiFetch(`/watershed/connectivity/${wbId}`)
      .then((res) => {
        setConnectivity(res);
        if (enableHighlight) setHighlightActive(true);
      })
      .catch(() => setConnectivity(null))
      .finally(() => setConnLoading(false));
  };

  useEffect(() => {
    if (selectedLake?.id && !selectedRiver) {
      loadConnectivity(selectedLake.id, highlightActive);
    }
  }, [selectedLake?.id, selectedRiver]);

  const allLakes = useMemo(() => {
    if (!data) return [];
    return data.watersheds.flatMap((w: any) => w.water_bodies);
  }, [data]);

  const filteredLakes = useMemo(() => {
    return allLakes.filter((l: any) => {
      const matchBasin = activeBasin === 'all' || l.basin === activeBasin;
      const q = search.toLowerCase();
      return (
        matchBasin &&
        (!q ||
          l.name.toLowerCase().includes(q) ||
          l.id.toLowerCase().includes(q) ||
          l.district.toLowerCase().includes(q))
      );
    });
  }, [allLakes, activeBasin, search]);

  const filteredRivers = useMemo(() => {
    if (!data) return [];
    return data.rivers.filter((r: any) => {
      const matchBasin = activeBasin === 'all' || r.basin === activeBasin;
      const q = search.toLowerCase();
      return (
        matchBasin &&
        (!q ||
          r.name.toLowerCase().includes(q) ||
          r.id.toLowerCase().includes(q) ||
          r.basin.toLowerCase().includes(q))
      );
    });
  }, [data, activeBasin, search]);

  const activeWatershedObj = useMemo(() => {
    if (!data) return null;
    if (activeBasin !== 'all') return data.watersheds.find((w: any) => w.name === activeBasin);
    if (selectedLake) return data.watersheds.find((w: any) => w.name === selectedLake.basin);
    return data.watersheds[0];
  }, [data, activeBasin, selectedLake]);

  const openTwin = (wbId: string) => {
    onSelectWaterBody(wbId);
    onNavigate('digital-twins');
  };

  const toggleLayer = (key: keyof HydroLayerFlags) => {
    setLayers((prev) => ({ ...prev, [key]: !prev[key] }));
  };

  if (error) return <DisclaimerBanner tone="warning" text={error} />;
  if (!data) return <div className="text-sm text-slate-400 py-10">Loading Hydrological Intelligence Centre…</div>;

  const s = data.summary;
  const chartSeries = selectedLake?.history || activeWatershedObj?.monthly_series || [];

  return (
    <div className="space-y-5">
      <SectionHeader
        title="Hydrological Intelligence Centre"
        subtitle="Integrated basin, lake, reservoir, river network, catchment, and rainfall intelligence across Tamil Nadu."
        action={
          <div className="flex items-center gap-2">
            <StatusPill label="DEMONSTRATION DATA" variant="amber" />
            <select
              value={activeBasin}
              onChange={(e) => setActiveBasin(e.target.value)}
              className="px-3 py-1.5 rounded-lg bg-surface border border-border text-xs text-slate-200"
            >
              <option value="all">All Watersheds ({s.watershed_count})</option>
              {data.watersheds.map((w: any) => (
                <option key={w.watershed_id} value={w.name}>
                  {w.name} ({w.watershed_id})
                </option>
              ))}
            </select>
          </div>
        }
      />

      <DisclaimerBanner tone="info" text={data.data_integrity.river_note} />

      {/* Top KPI Strip */}
      <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-3">
        <MetricCard label="Watersheds" value={s.watershed_count} sublabel="Mapped basins" accent="emerald" icon={<Waves className="w-4 h-4" />} />
        <MetricCard label="Lakes & Reservoirs" value={s.lake_count} sublabel="Digital Twins linked" accent="lime" icon={<Droplets className="w-4 h-4" />} />
        <MetricCard label="River / Channels" value={s.river_segment_count} sublabel="Schematic network" accent="slate" icon={<GitBranch className="w-4 h-4" />} />
        <MetricCard label="Catchment Area" value={`${s.total_catchment_km2} km²`} sublabel="Simplified envelopes" accent="emerald" icon={<MapPin className="w-4 h-4" />} />
        <MetricCard label="Monitoring Stations" value={s.monitoring_station_count} sublabel="Virtual satellite pts" accent="slate" icon={<Radio className="w-4 h-4" />} />
        <MetricCard label="Active Alerts" value={s.open_alert_count} sublabel="Rule-based triggers" accent={s.open_alert_count > 0 ? 'rose' : 'emerald'} icon={<AlertTriangle className="w-4 h-4" />} />
      </div>

      {/* Main 3-Column Hydrological Workbench */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-4">
        {/* Left: Watershed / Lake / River Selector */}
        <div className="xl:col-span-3 bg-surface border border-border rounded-xl p-3.5 flex flex-col gap-3 max-h-[600px]">
          <div className="relative">
            <Search className="w-3.5 h-3.5 text-slate-500 absolute left-2.5 top-1/2 -translate-y-1/2" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search lake, river, ID…"
              className="w-full pl-8 pr-2.5 py-1.5 rounded-lg bg-charcoal border border-border text-xs text-slate-100 placeholder-slate-500 focus:outline-none focus:border-emerald-500/60"
            />
          </div>

          <div className="grid grid-cols-2 gap-1 bg-charcoal p-1 rounded-lg border border-border">
            <button
              onClick={() => setLeftTab('lakes')}
              className={`py-1.5 rounded text-xs font-medium transition-colors ${
                leftTab === 'lakes' ? 'bg-emerald-500/20 text-emerald-300' : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              Lakes ({filteredLakes.length})
            </button>
            <button
              onClick={() => setLeftTab('rivers')}
              className={`py-1.5 rounded text-xs font-medium transition-colors ${
                leftTab === 'rivers' ? 'bg-sky-500/20 text-sky-300' : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              Rivers ({filteredRivers.length})
            </button>
          </div>

          <div className="flex-1 overflow-y-auto space-y-2 pr-0.5">
            {leftTab === 'lakes' &&
              filteredLakes.map((lake: any) => {
                const active = selectedLake?.id === lake.id && !selectedRiver;
                return (
                  <button
                    key={lake.id}
                    onClick={() => {
                      setSelectedRiver(null);
                      setSelectedLake(lake);
                    }}
                    className={`w-full text-left p-2.5 rounded-lg border transition-colors ${
                      active
                        ? 'bg-emerald-500/10 border-emerald-500/40'
                        : 'bg-charcoal border-border hover:border-border-strong'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-semibold text-slate-100 truncate">{lake.name}</span>
                      <StatusPill
                        label={`${lake.health_score ?? 'n/a'}`}
                        variant={(lake.health_score ?? 0) >= 70 ? 'emerald' : (lake.health_score ?? 0) >= 50 ? 'amber' : 'rose'}
                      />
                    </div>
                    <div className="text-[10px] text-slate-500 mt-0.5">{lake.id} · {lake.district} · {lake.category}</div>
                    <div className="text-[11px] font-mono text-emerald-400/90 mt-1">
                      {lake.latest_area_km2 ?? 'Data unavailable'} km² ({lake.latest_fill_pct ?? '—'}%)
                    </div>
                  </button>
                );
              })}

            {leftTab === 'rivers' &&
              filteredRivers.map((riv: any) => {
                const active = selectedRiver?.id === riv.id;
                return (
                  <button
                    key={riv.id}
                    onClick={() => setSelectedRiver(riv)}
                    className={`w-full text-left p-2.5 rounded-lg border transition-colors ${
                      active
                        ? 'bg-sky-500/10 border-sky-500/40'
                        : 'bg-charcoal border-border hover:border-border-strong'
                    }`}
                  >
                    <div className="text-xs font-semibold text-slate-100">{riv.name}</div>
                    <div className="text-[10px] text-slate-500 mt-0.5">{riv.id} · {riv.segment_type.replace('_', ' ')}</div>
                    <div className="text-[10px] text-amber-300/90 mt-1">Flow gauge: {riv.flow_status}</div>
                  </button>
                );
              })}
          </div>
        </div>

        {/* Center: Multi-Layer Leaflet Hydrological Map */}
        <div className="xl:col-span-6 bg-surface border border-border rounded-xl p-3.5 space-y-2.5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-sm font-semibold text-slate-100 flex items-center gap-1.5">
              <Layers className="w-4 h-4 text-emerald-400" /> Interactive Hydrological Map
            </h3>
            <span className="text-[10px] text-slate-500 font-mono">OpenStreetMap · No API Key</span>
          </div>
          <div className="flex flex-wrap gap-1.5">
            {LAYER_META.map((l) => (
              <button
                key={l.key}
                onClick={() => toggleLayer(l.key)}
                className={`flex items-center gap-1.5 px-2 py-1 rounded-md border text-[11px] transition-colors ${
                  layers[l.key]
                    ? 'bg-charcoal border-border-strong text-slate-100'
                    : 'bg-obsidian border-border text-slate-500 opacity-60'
                }`}
              >
                <span className={`w-2 h-2 rounded-full ${l.dot}`} />
                {l.label}
              </button>
            ))}
          </div>
          <HydrologicalMap
            watersheds={data.watersheds}
            rivers={data.rivers}
            stations={data.monitoring_stations}
            communityLocations={data.community_locations}
            alertLocations={data.alert_locations}
            layers={layers}
            activeBasin={activeBasin}
            selectedLakeId={selectedRiver ? null : selectedLake?.id}
            selectedRiverId={selectedRiver?.id}
            highlightLakeIds={highlightActive && connectivity ? [connectivity.water_body_id, ...connectivity.connected_water_body_ids] : []}
            highlightRiverIds={highlightActive && connectivity ? connectivity.connected_river_ids : []}
            height="470px"
            onSelectLake={(wb) => {
              setSelectedRiver(null);
              setSelectedLake(wb);
            }}
            onSelectRiver={(riv) => setSelectedRiver(riv)}
          />
          <div className="flex flex-wrap items-center gap-4 text-[10px] text-slate-400 pt-0.5">
            <span className="flex items-center gap-1"><span className="w-3 h-0.5 bg-sky-500 inline-block" /> Mainstem river</span>
            <span className="flex items-center gap-1"><span className="w-3 h-0.5 bg-cyan-400 inline-block" /> Tributary</span>
            <span className="flex items-center gap-1"><span className="w-3 h-0.5 border-t border-dashed border-sky-300 inline-block" /> Transfer canal</span>
            <span className="flex items-center gap-1"><span className="w-3 h-0.5 bg-amber-500 inline-block" /> Urban drain</span>
            <span className="flex items-center gap-1"><span className="w-2 h-2 rotate-45 bg-violet-500 inline-block" /> Virtual station</span>
          </div>
        </div>

        {/* Right: Selected Lake / River Intelligence Panel */}
        <div className="xl:col-span-3 bg-surface border border-border rounded-xl p-4 space-y-3 max-h-[600px] overflow-y-auto">
          {selectedRiver ? (
            <div className="space-y-3">
              <div>
                <StatusPill label={selectedRiver.segment_type.replace('_', ' ')} variant="neutral" />
                <h3 className="text-base font-semibold text-sky-300 mt-1.5">{selectedRiver.name}</h3>
                <div className="text-[11px] text-slate-500 font-mono">{selectedRiver.id} · {selectedRiver.basin}</div>
              </div>

              <div className="space-y-2 text-xs">
                <div className="p-2.5 rounded-lg bg-charcoal border border-border">
                  <div className="text-[10px] text-slate-500 uppercase">Upstream</div>
                  <div className="text-slate-200 mt-0.5">{selectedRiver.upstream_ref}</div>
                </div>
                <div className="p-2.5 rounded-lg bg-charcoal border border-border">
                  <div className="text-[10px] text-slate-500 uppercase">Downstream</div>
                  <div className="text-slate-200 mt-0.5">{selectedRiver.downstream_ref}</div>
                </div>
                <div className="grid grid-cols-2 gap-2">
                  <div className="p-2 rounded-lg bg-charcoal border border-border">
                    <div className="text-[10px] text-slate-500">Flow (m³/s)</div>
                    <div className="text-amber-300 text-[11px] font-medium mt-0.5">
                      {selectedRiver.observed_flow_m3s ?? 'Data unavailable'}
                    </div>
                  </div>
                  <div className="p-2 rounded-lg bg-charcoal border border-border">
                    <div className="text-[10px] text-slate-500">Water Level (m)</div>
                    <div className="text-amber-300 text-[11px] font-medium mt-0.5">
                      {selectedRiver.observed_water_level_m ?? 'Data unavailable'}
                    </div>
                  </div>
                </div>
              </div>

              <div className="text-xs text-slate-300 leading-relaxed">
                <span className="text-slate-500 block text-[10px] uppercase mb-0.5">Seasonal Pattern</span>
                {selectedRiver.seasonal_pattern}
              </div>

              <div>
                <div className="text-[10px] text-slate-500 uppercase mb-1.5">Connected Lakes / Reservoirs</div>
                <div className="space-y-1.5">
                  {selectedRiver.connected_water_body_ids.map((id: string) => {
                    const lake = allLakes.find((l: any) => l.id === id);
                    return (
                      <button
                        key={id}
                        onClick={() => openTwin(id)}
                        className="w-full p-2 rounded-lg bg-charcoal border border-border hover:border-emerald-500/40 text-xs flex items-center justify-between text-emerald-300"
                      >
                        <span>{lake?.name || id}</span>
                        <ExternalLink className="w-3.5 h-3.5" />
                      </button>
                    );
                  })}
                </div>
              </div>
              <StatusPill label="demonstration_schematic" variant="amber" />
            </div>
          ) : selectedLake ? (
            <div className="space-y-3">
              <div>
                <div className="flex items-center justify-between gap-2">
                  <StatusPill label={selectedLake.category} variant="emerald" />
                  <StatusPill label="demo data" variant="amber" />
                </div>
                <h3 className="text-base font-semibold text-emerald-300 mt-1.5">{selectedLake.name}</h3>
                <div className="text-[11px] text-slate-500 font-mono">
                  {selectedLake.id} · {selectedLake.latitude.toFixed(4)}°N, {selectedLake.longitude.toFixed(4)}°E
                </div>
              </div>

              <button
                onClick={() => openTwin(selectedLake.id)}
                className="w-full py-2 rounded-lg bg-emerald-500/20 border border-emerald-500/40 text-emerald-300 text-xs font-medium hover:bg-emerald-500/30 flex items-center justify-center gap-1.5"
              >
                Open Digital Twin <ExternalLink className="w-3.5 h-3.5" />
              </button>

              <div className="grid grid-cols-2 gap-2 text-xs">
                <div className="p-2 rounded-lg bg-charcoal border border-border">
                  <div className="text-[10px] text-slate-500">Latest Spread</div>
                  <div className="font-mono text-slate-100">{selectedLake.latest_area_km2 ?? 'Data unavailable'} km²</div>
                </div>
                <div className="p-2 rounded-lg bg-charcoal border border-border">
                  <div className="text-[10px] text-slate-500">Observed Date</div>
                  <div className="font-mono text-slate-200">{selectedLake.latest_observation_date?.slice(0, 10) || 'Data unavailable'}</div>
                </div>
                <div className="p-2 rounded-lg bg-charcoal border border-border">
                  <div className="text-[10px] text-slate-500">Historical Min</div>
                  <div className="font-mono text-slate-200">{selectedLake.historical_min_km2 ?? 'Data unavailable'} km²</div>
                </div>
                <div className="p-2 rounded-lg bg-charcoal border border-border">
                  <div className="text-[10px] text-slate-500">Historical Max</div>
                  <div className="font-mono text-slate-200">{selectedLake.historical_max_km2 ?? 'Data unavailable'} km²</div>
                </div>
                <div className="p-2 rounded-lg bg-charcoal border border-border">
                  <div className="text-[10px] text-slate-500">Seasonal Dev</div>
                  <div className={`font-mono ${(selectedLake.seasonal_deviation_pct ?? 0) < -15 ? 'text-rose-400' : 'text-emerald-400'}`}>
                    {selectedLake.seasonal_deviation_pct != null ? `${selectedLake.seasonal_deviation_pct >= 0 ? '+' : ''}${selectedLake.seasonal_deviation_pct}%` : 'Data unavailable'}
                  </div>
                </div>
                <div className="p-2 rounded-lg bg-charcoal border border-border">
                  <div className="text-[10px] text-slate-500">Health Index</div>
                  <div className="font-mono text-lime-400">{selectedLake.health_score ?? 'Data unavailable'} / 100</div>
                </div>
              </div>

              <div className="space-y-1.5">
                <div className="text-[10px] text-slate-500 uppercase">Environmental Indicators (Derived)</div>
                <div className="flex flex-wrap gap-1.5">
                  <StatusPill
                    label={selectedLake.environmental_indicators?.water_spread_decline ? 'Decline detected' : 'No sharp decline'}
                    variant={selectedLake.environmental_indicators?.water_spread_decline ? 'rose' : 'emerald'}
                  />
                  <StatusPill
                    label={selectedLake.environmental_indicators?.potential_drought_watch ? 'Drought watch' : 'No drought watch'}
                    variant={selectedLake.environmental_indicators?.potential_drought_watch ? 'amber' : 'neutral'}
                  />
                  <StatusPill
                    label={selectedLake.environmental_indicators?.potential_flood_watch ? 'Flood watch' : 'No flood watch'}
                    variant={selectedLake.environmental_indicators?.potential_flood_watch ? 'amber' : 'neutral'}
                  />
                </div>
              </div>

              <div>
                <div className="text-[10px] text-slate-500 uppercase mb-1">Connected Rivers / Channels</div>
                {(selectedLake.connected_channels || []).map((ch: any) => (
                  <button
                    key={ch.id}
                    onClick={() => {
                      const full = data.rivers.find((r: any) => r.id === ch.id);
                      if (full) setSelectedRiver(full);
                    }}
                    className="w-full text-left p-2 rounded bg-charcoal border border-border hover:border-sky-500/40 text-[11px] text-sky-300 mb-1"
                  >
                    {ch.name}
                  </button>
                ))}
              </div>

              <div>
                <div className="text-[10px] text-slate-500 uppercase mb-1">
                  Alerts ({selectedLake.open_alerts_count}) · Inspections ({selectedLake.inspection_count})
                </div>
                {(selectedLake.alerts || []).map((al: any) => (
                  <div key={al.id} className="p-2 rounded bg-rose-500/5 border border-rose-500/25 text-[11px] text-rose-200 mb-1">
                    <strong>{al.priority.toUpperCase()}:</strong> {al.reason}
                  </div>
                ))}
                {selectedLake.open_alerts_count === 0 && (
                  <div className="text-[11px] text-slate-500">No open environmental alerts for this water body.</div>
                )}
              </div>
            </div>
          ) : (
            <p className="text-xs text-slate-500">Select a lake or river segment from the list or map.</p>
          )}
        </div>
      </div>

      {/* South India Hydrographic Expansion Inventory & Global Search */}
      <SouthIndiaInventory onOpenDigitalTwin={openTwin} />

      {/* Feature 1: River Connectivity Explorer */}
      <ConnectivityExplorer
        lakes={allLakes}
        selectedLakeId={selectedLake?.id || null}
        connectivity={connectivity}
        loading={connLoading}
        onSelectLakeId={(id) => {
          const found = allLakes.find((l: any) => l.id === id);
          if (found) {
            setSelectedRiver(null);
            setSelectedLake(found);
            loadConnectivity(id, true);
          }
        }}
        onReset={() => {
          setHighlightActive(false);
          setSelectedRiver(null);
        }}
        onOpenDigitalTwin={openTwin}
      />

      {/* Feature 2: Historical Lake Comparison */}
      <HistoricalComparison lakes={allLakes} />

      {/* Feature 3: AI Watershed Risk Investigator */}
      <WatershedInvestigator
        watersheds={data.watersheds}
        lakes={allLakes}
        rivers={data.rivers}
        user={user}
        onNavigate={onNavigate}
      />

      {/* Connected River Network Diagram */}
      <div className="bg-surface border border-border rounded-xl p-4 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="text-sm font-semibold text-slate-100">Connected River &amp; Lake Network Diagram</h3>
            <p className="text-[11px] text-slate-400">Conceptual upstream → channel → lake → downstream topology per watershed</p>
          </div>
          <StatusPill label="Schematic Topology" variant="amber" />
        </div>
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-3">
          {filteredRivers.map((riv: any) => (
            <div key={riv.id} className="p-3 rounded-lg bg-charcoal border border-border space-y-2">
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-semibold text-sky-300">{riv.name}</span>
                <span className="text-[10px] font-mono text-slate-500">{riv.id}</span>
              </div>
              <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
                <span className="px-2 py-1 rounded bg-obsidian border border-border text-slate-300">{riv.upstream_ref}</span>
                <ArrowRight className="w-3.5 h-3.5 text-sky-400 shrink-0" />
                {riv.connected_water_body_ids.map((id: string) => {
                  const lk = allLakes.find((l: any) => l.id === id);
                  return (
                    <React.Fragment key={id}>
                      <button
                        onClick={() => openTwin(id)}
                        className="px-2 py-1 rounded bg-emerald-500/15 border border-emerald-500/35 text-emerald-300 hover:bg-emerald-500/25"
                      >
                        {lk?.name || id}
                      </button>
                      <ArrowRight className="w-3.5 h-3.5 text-sky-400 shrink-0" />
                    </React.Fragment>
                  );
                })}
                <span className="px-2 py-1 rounded bg-obsidian border border-border text-slate-400">{riv.downstream_ref}</span>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Bottom Rainfall & Catchment Analysis Charts */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
        <div className="bg-surface border border-border rounded-xl p-4">
          <div className="flex items-center justify-between mb-2">
            <div>
              <h3 className="text-sm font-semibold text-slate-100">Water-Spread Response to Rainfall</h3>
              <p className="text-[11px] text-slate-400">
                {selectedLake ? selectedLake.name : activeWatershedObj?.name} · Observed demo series (km² vs mm)
              </p>
            </div>
            {selectedLake?.rainfall_spread_correlation != null && (
              <StatusPill label={`r = ${selectedLake.rainfall_spread_correlation}`} variant="neutral" />
            )}
          </div>
          <div className="h-[260px]">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={chartSeries}>
                <CartesianGrid stroke="rgb(var(--line))" strokeDasharray="3 3" />
                <XAxis dataKey="month" tick={{ fill: 'rgb(var(--sub))', fontSize: 10 }} />
                <YAxis yAxisId="left" tick={{ fill: 'rgb(var(--acc))', fontSize: 10 }} width={36} />
                <YAxis yAxisId="right" orientation="right" tick={{ fill: 'rgb(var(--info))', fontSize: 10 }} width={36} />
                <Tooltip contentStyle={{ background: 'rgb(var(--surface))', border: '1px solid rgb(var(--line))', borderRadius: 8, fontSize: 12 }} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar yAxisId="right" dataKey="rainfall_mm" name="Rainfall (mm)" fill="rgb(var(--line2))" radius={[2, 2, 0, 0]} />
                <Area yAxisId="left" type="monotone" dataKey="area_km2" name="Water Spread (km²)" stroke="rgb(var(--acc))" fill="rgb(var(--acc) / 0.13)" strokeWidth={2} />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-surface border border-border rounded-xl p-4">
          <div className="flex items-center justify-between mb-2">
            <div>
              <h3 className="text-sm font-semibold text-slate-100">Seasonal Rainfall Comparison</h3>
              <p className="text-[11px] text-slate-400">
                Monthly observed vs climatological normal (mm) · Runoff: <strong className="text-amber-300">Data unavailable</strong>
              </p>
            </div>
          </div>
          <div className="h-[260px]">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartSeries.slice(-12)}>
                <CartesianGrid stroke="rgb(var(--line))" strokeDasharray="3 3" />
                <XAxis dataKey="month" tick={{ fill: 'rgb(var(--sub))', fontSize: 10 }} />
                <YAxis tick={{ fill: 'rgb(var(--sub))', fontSize: 10 }} width={36} />
                <Tooltip contentStyle={{ background: 'rgb(var(--surface))', border: '1px solid rgb(var(--line))', borderRadius: 8, fontSize: 12 }} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar dataKey="rainfall_mm" name="Monthly Rain (mm)" fill="rgb(var(--info))" radius={[3, 3, 0, 0]} />
                <Bar dataKey="normal_rain_mm" name="Seasonal Normal (mm)" fill="rgb(var(--line2))" radius={[3, 3, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      <DisclaimerBanner tone="warning" text={data.data_integrity.runoff_note} />
    </div>
  );
}
