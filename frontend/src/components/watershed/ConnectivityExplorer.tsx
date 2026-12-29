import React from 'react';
import { ArrowRight, ExternalLink, GitFork, RotateCcw } from 'lucide-react';
import { DisclaimerBanner, StatusPill } from '../Badges';

interface ConnectivityExplorerProps {
  lakes: any[];
  selectedLakeId: string | null;
  connectivity: any;
  loading: boolean;
  onSelectLakeId: (id: string) => void;
  onReset: () => void;
  onOpenDigitalTwin: (id: string) => void;
}

export function ConnectivityExplorer({
  lakes,
  selectedLakeId,
  connectivity,
  loading,
  onSelectLakeId,
  onReset,
  onOpenDigitalTwin,
}: ConnectivityExplorerProps) {
  return (
    <div className="bg-surface border border-border rounded-xl p-4 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="text-sm font-semibold text-slate-100 flex items-center gap-1.5">
            <GitFork className="w-4 h-4 text-emerald-400" /> River Connectivity Explorer
          </h3>
          <p className="text-[11px] text-slate-400">
            Select a water body to highlight its connected upstream/downstream schematic network on the map above.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <select
            value={selectedLakeId || ''}
            onChange={(e) => e.target.value && onSelectLakeId(e.target.value)}
            className="px-3 py-1.5 rounded-lg bg-charcoal border border-border text-xs text-slate-200"
          >
            <option value="">Select lake…</option>
            {lakes.map((l) => (
              <option key={l.id} value={l.id}>
                {l.name} ({l.id})
              </option>
            ))}
          </select>
          <button
            onClick={onReset}
            className="flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-charcoal border border-border text-xs text-slate-300 hover:border-emerald-500/40"
          >
            <RotateCcw className="w-3.5 h-3.5" /> Reset
          </button>
        </div>
      </div>

      {loading && <div className="text-xs text-slate-400">Tracing schematic river connectivity…</div>}

      {!loading && connectivity && (
        <div className="space-y-3">
          <DisclaimerBanner text={connectivity.caveat} />

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-3">
            {/* Segments & Relationship Details */}
            <div className="space-y-2">
              <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                Connected River &amp; Channel Segments ({connectivity.connected_segments.length})
              </div>
              {connectivity.connected_segments.length === 0 ? (
                <div className="text-xs text-slate-500 p-3 rounded-lg bg-charcoal border border-border">
                  No mapped schematic segments found for this water body.
                </div>
              ) : (
                connectivity.connected_segments.map((seg: any) => (
                  <div key={seg.id} className="p-3 rounded-lg bg-charcoal border border-border space-y-1.5">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="text-xs font-semibold text-sky-300">{seg.name}</span>
                      <div className="flex items-center gap-1.5">
                        <StatusPill label={seg.segment_type.replace(/_/g, ' ')} variant="neutral" />
                        <StatusPill label={seg.role_relative_to_selected.replace(/_/g, ' ')} variant="emerald" />
                      </div>
                    </div>
                    <div className="text-[11px] text-slate-400 flex flex-wrap items-center gap-1.5">
                      <span>{seg.upstream_ref}</span>
                      <ArrowRight className="w-3 h-3 text-sky-400" />
                      <span>{seg.downstream_ref}</span>
                    </div>
                    <div className="text-[10px] text-amber-300/90 font-mono">
                      Live flow: {seg.flow_status} · Source: {seg.data_source_type}
                    </div>
                  </div>
                ))
              )}
            </div>

            {/* Paths & Clickable Connected Lakes */}
            <div className="space-y-3">
              <div className="space-y-2">
                <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                  Connected Water Bodies ({connectivity.connected_water_body_ids.length})
                </div>
                {connectivity.connectivity_paths.length === 0 ? (
                  <div className="text-xs text-slate-500 p-3 rounded-lg bg-charcoal border border-border">
                    No other monitored water bodies are linked to {connectivity.water_body_name} in the current schematic network.
                  </div>
                ) : (
                  <div className="space-y-2">
                    {connectivity.connectivity_paths.map((p: any) => (
                      <button
                        key={p.to_id}
                        onClick={() => onOpenDigitalTwin(p.to_id)}
                        className="w-full text-left p-3 rounded-lg bg-charcoal border border-border hover:border-emerald-500/40 transition-colors space-y-1"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-xs font-semibold text-emerald-300">{p.to_name}</span>
                          <span className="text-[10px] text-slate-400 flex items-center gap-1">
                            Open Digital Twin <ExternalLink className="w-3 h-3" />
                          </span>
                        </div>
                        <div className="text-[11px] text-slate-300 flex flex-wrap items-center gap-1">
                          {p.node_path.map((n: string, idx: number) => (
                            <React.Fragment key={idx}>
                              <span>{n}</span>
                              {idx < p.node_path.length - 1 && <ArrowRight className="w-3 h-3 text-lime-400" />}
                            </React.Fragment>
                          ))}
                        </div>
                        <div className="text-[10px] text-slate-500 font-mono">
                          {p.hops} hop(s) via {p.via_segments.join(', ')} · {p.status}
                        </div>
                      </button>
                    ))}
                  </div>
                )}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
