import React, { useEffect, useState } from 'react';
import { Database, ExternalLink, Globe2, Search } from 'lucide-react';
import { apiFetch, apiUrl } from '../../api';
import { DisclaimerBanner, StatusPill } from '../Badges';

export function SouthIndiaInventory({
  onOpenDigitalTwin,
}: {
  onOpenDigitalTwin: (id: string) => void;
}) {
  const [regions, setRegions] = useState<any[]>([]);
  const [datasets, setDatasets] = useState<any[]>([]);
  const [activeState, setActiveState] = useState<string>('');
  const [query, setQuery] = useState('');
  const [searchResults, setSearchResults] = useState<any>(null);
  const [inventory, setInventory] = useState<any>(null);
  const [page, setPage] = useState(1);

  useEffect(() => {
    apiFetch('/hydrography/states').then((r) => setRegions(r.regions || [])).catch(() => {});
    apiFetch('/hydrography/datasets').then(setDatasets).catch(() => {});
  }, []);

  useEffect(() => {
    const qState = activeState ? `&state=${encodeURIComponent(activeState)}` : '';
    apiFetch(`/hydrography/water-bodies?page=${page}&page_size=12${qState}`)
      .then(setInventory)
      .catch(() => {});
  }, [activeState, page]);

  const runSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!query.trim()) {
      setSearchResults(null);
      return;
    }
    const qState = activeState ? `&state=${encodeURIComponent(activeState)}` : '';
    const res = await apiFetch(`/hydrography/search?q=${encodeURIComponent(query.trim())}${qState}`);
    setSearchResults(res);
  };

  return (
    <div className="bg-surface border border-border rounded-xl p-4 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="text-sm font-semibold text-slate-100 flex items-center gap-1.5">
            <Globe2 className="w-4 h-4 text-emerald-400" /> South India Hydrographic Inventory (Kerala · Tamil Nadu · Puducherry)
          </h3>
          <p className="text-[11px] text-slate-400">
            Scalable, source-attributed, paginated inventory ready for official NWDP / India-WRIS GeoJSON ingestion.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <a
            href={apiUrl('/hydrography/export/inventory.csv?limit=5000')}
            className="px-2.5 py-1.5 rounded-lg bg-charcoal border border-border text-[11px] text-slate-200 hover:border-emerald-500/40"
          >
            Export CSV
          </a>
          <a
            href={apiUrl('/hydrography/export/provenance.json')}
            target="_blank"
            rel="noreferrer"
            className="px-2.5 py-1.5 rounded-lg bg-charcoal border border-border text-[11px] text-slate-200 hover:border-sky-500/40"
          >
            Provenance JSON
          </a>
          <form onSubmit={runSearch} className="flex items-center gap-1.5">
            <div className="relative">
              <Search className="w-3.5 h-3.5 text-slate-500 absolute left-2.5 top-1/2 -translate-y-1/2" />
              <input
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Global search (name, river, district, ID)…"
                className="pl-8 pr-3 py-1.5 w-56 rounded-lg bg-charcoal border border-border text-xs text-slate-100 placeholder-slate-500 focus:outline-none focus:border-emerald-500/60"
              />
            </div>
            <button
              type="submit"
              className="px-3 py-1.5 rounded-lg bg-emerald-500/20 border border-emerald-500/40 text-emerald-300 text-xs font-medium hover:bg-emerald-500/30"
            >
              Search
            </button>
          </form>
        </div>
      </div>

      {/* Three-region overview */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
        {regions.map((r) => {
          const isSelected = activeState === r.state;
          const badgeVariant =
            r.coverage_status === 'official_imported'
              ? 'emerald'
              : r.coverage_status === 'demonstration_partial'
              ? 'amber'
              : 'rose';
          return (
            <button
              key={r.state}
              onClick={() => {
                setActiveState(isSelected ? '' : r.state);
                setPage(1);
              }}
              className={`text-left p-3.5 rounded-xl border transition-colors space-y-2 ${
                isSelected
                  ? 'bg-emerald-500/10 border-emerald-500/40'
                  : 'bg-charcoal border-border hover:border-border-strong'
              }`}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="text-sm font-semibold text-slate-100">{r.state}</span>
                <StatusPill label={r.coverage_status.replace(/_/g, ' ')} variant={badgeVariant} />
              </div>
              <div className="grid grid-cols-3 gap-2 text-xs font-mono">
                <div>
                  <div className="text-[10px] text-slate-500 font-sans">Water Bodies</div>
                  <div className="text-emerald-300">{r.water_body_count}</div>
                </div>
                <div>
                  <div className="text-[10px] text-slate-500 font-sans">Rivers</div>
                  <div className="text-sky-300">{r.river_segment_count}</div>
                </div>
                <div>
                  <div className="text-[10px] text-slate-500 font-sans">Districts</div>
                  <div className="text-slate-200">{r.district_count}</div>
                </div>
              </div>
              <div className="text-[10px] text-slate-400">
                Geometry: {r.geometry_completeness_pct}% · Official: {r.official_source_count} · Demo: {r.demonstration_count} · Verified: {r.field_verified_count}
              </div>
              {r.missing_notice && (
                <div className="text-[10px] text-amber-300/90 leading-snug">{r.missing_notice}</div>
              )}
            </button>
          );
        })}
      </div>

      {/* Global Search Results */}
      {searchResults && (
        <div className="p-3 rounded-lg bg-charcoal border border-emerald-500/30 space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-emerald-300">
              Search Results for &ldquo;{searchResults.query}&rdquo; ({searchResults.water_bodies.length} water bodies, {searchResults.rivers.length} rivers)
            </span>
            <button onClick={() => setSearchResults(null)} className="text-[11px] text-slate-400 hover:text-slate-200">
              Clear
            </button>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
            {searchResults.water_bodies.map((w: any) => (
              <button
                key={w.id}
                onClick={() => onOpenDigitalTwin(w.id)}
                className="text-left p-2 rounded bg-obsidian border border-border hover:border-emerald-500/40 text-xs flex items-center justify-between"
              >
                <div>
                  <div className="font-medium text-slate-100">{w.name}</div>
                  <div className="text-[10px] text-slate-500">{w.id} · {w.district}, {w.state} · {w.provenance_type}</div>
                </div>
                <ExternalLink className="w-3.5 h-3.5 text-emerald-400" />
              </button>
            ))}
            {searchResults.rivers.map((rv: any) => (
              <div key={rv.id} className="p-2 rounded bg-obsidian border border-border text-xs">
                <div className="font-medium text-sky-300">{rv.name}</div>
                <div className="text-[10px] text-slate-500">{rv.id} · {rv.basin} · {rv.provenance_type}</div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Paginated Inventory Table */}
      {inventory && (
        <div className="space-y-2">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>
              Showing {inventory.items.length} of {inventory.total} record(s)
              {activeState ? ` in ${activeState}` : ' across South India'}
            </span>
            <div className="flex items-center gap-2">
              <button
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                className="px-2 py-0.5 rounded bg-charcoal border border-border disabled:opacity-40"
              >
                Prev
              </button>
              <span className="font-mono text-[11px]">Page {inventory.page}/{inventory.total_pages}</span>
              <button
                disabled={page >= inventory.total_pages}
                onClick={() => setPage((p) => p + 1)}
                className="px-2 py-0.5 rounded bg-charcoal border border-border disabled:opacity-40"
              >
                Next
              </button>
            </div>
          </div>
          {inventory.items.length === 0 ? (
            <DisclaimerBanner text="No records imported for the selected state yet. See the Dataset Registry below for official NWDP GeoJSON URLs and the CLI ingestion command." />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-xs">
                <thead>
                  <tr className="text-left text-slate-400 border-b border-border bg-charcoal">
                    <th className="p-2">Name / ID</th>
                    <th className="p-2">State / District</th>
                    <th className="p-2">Category</th>
                    <th className="p-2">Area (km²)</th>
                    <th className="p-2">Source</th>
                    <th className="p-2">Verification</th>
                  </tr>
                </thead>
                <tbody>
                  {inventory.items.map((w: any) => (
                    <tr key={w.id} className="border-b border-border/50 text-slate-200 hover:bg-charcoal/50">
                      <td className="p-2">
                        <button onClick={() => onOpenDigitalTwin(w.id)} className="text-emerald-300 hover:underline font-medium text-left">
                          {w.name}
                        </button>
                        <div className="text-[10px] font-mono text-slate-500">{w.id}</div>
                      </td>
                      <td className="p-2">{w.state} · {w.district}</td>
                      <td className="p-2">{w.category}</td>
                      <td className="p-2 font-mono">{w.area_km2}</td>
                      <td className="p-2"><StatusPill label={w.provenance_type} variant={w.provenance_type === 'official_source' ? 'emerald' : 'amber'} /></td>
                      <td className="p-2"><StatusPill label={w.verification_status} variant={w.verification_status === 'field_verified' ? 'emerald' : 'neutral'} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* Official Dataset Registry */}
      <div className="space-y-2 pt-2 border-t border-border">
        <div className="text-xs font-semibold text-slate-200 flex items-center gap-1.5">
          <Database className="w-4 h-4 text-sky-400" /> Official Dataset Registry ({datasets.length})
        </div>
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-2.5">
          {datasets.map((ds) => (
            <div key={ds.dataset_key} className="p-3 rounded-lg bg-charcoal border border-border text-xs space-y-1">
              <div className="flex items-start justify-between gap-2">
                <span className="font-semibold text-slate-100">{ds.dataset_name}</span>
                <StatusPill
                  label={ds.import_status.replace(/_/g, ' ')}
                  variant={ds.import_status === 'imported' ? 'emerald' : ds.import_status === 'demonstration' ? 'amber' : 'neutral'}
                />
              </div>
              <div className="text-[11px] text-slate-400">
                {ds.publisher} · {ds.geographic_coverage} · {ds.crs} · Min size: {ds.min_feature_size || 'n/a'}
              </div>
              <div className="text-[10px] text-slate-500">{ds.known_limitations}</div>
              <div className="flex items-center justify-between pt-0.5 text-[10px]">
                <span className="text-slate-400">Features: {ds.feature_count}</span>
                {ds.source_url.startsWith('http') && (
                  <a href={ds.source_url} target="_blank" rel="noreferrer" className="text-sky-400 hover:underline flex items-center gap-1">
                    Portal Link <ExternalLink className="w-3 h-3" />
                  </a>
                )}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
