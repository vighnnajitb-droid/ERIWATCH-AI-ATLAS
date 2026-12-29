import React, { useEffect, useState } from 'react';
import { Bot, Download, FileText, Terminal } from 'lucide-react';
import { apiFetch } from '../api';
import { DisclaimerBanner, SectionHeader, StatusPill } from '../components/Badges';
import { WaterBodySummary } from '../types';

export function InvestigationAgentPage({
  waterBodies,
  selectedId,
  onSelectWaterBody,
  mode = 'agent',
}: {
  waterBodies: WaterBodySummary[];
  selectedId: string;
  onSelectWaterBody: (id: string) => void;
  mode?: 'agent' | 'reports';
}) {
  const [reports, setReports] = useState<any[]>([]);
  const [active, setActive] = useState<any>(null);
  const [running, setRunning] = useState(false);
  const [err, setErr] = useState('');

  const loadReports = async () => {
    try {
      const list = await apiFetch<any[]>('/investigations');
      setReports(list);
      if (!active && list.length > 0) setActive(list[0]);
    } catch (e: any) {
      setErr(e.message);
    }
  };

  useEffect(() => {
    loadReports();
  }, []);

  const runAgent = async () => {
    setRunning(true);
    setErr('');
    try {
      const res = await apiFetch(`/investigations/${selectedId}/run`, { method: 'POST' });
      setActive(res);
      await loadReports();
    } catch (e: any) {
      setErr(e.message);
    } finally {
      setRunning(false);
    }
  };

  const downloadMarkdown = async (id: number) => {
    const md = await apiFetch<string>(`/investigations/${id}/export`);
    const blob = new Blob([md], { type: 'text/markdown' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `eriwatch_investigation_${id}.md`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const downloadJson = (report: any) => {
    const blob = new Blob([JSON.stringify(report, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `eriwatch_investigation_${report.id}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-5">
      <SectionHeader
        title={mode === 'agent' ? 'Explainable AI Investigation Agent' : 'Investigation Reports Archive'}
        subtitle="Auditable tool-calling AI agent retrieving stored observations, rainfall context, anomalies, forecasts, and citizen leads."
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
              onClick={runAgent}
              disabled={running}
              className="flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-emerald-500/20 border border-emerald-500/40 text-emerald-300 text-xs font-medium hover:bg-emerald-500/30 disabled:opacity-50"
            >
              <Bot className="w-3.5 h-3.5" /> {running ? 'Investigating…' : 'Generate Investigation'}
            </button>
          </div>
        }
      />

      {err && <DisclaimerBanner tone="warning" text={err} />}

      <div className="grid grid-cols-1 xl:grid-cols-3 gap-4">
        <div className="bg-surface border border-border rounded-xl p-4 space-y-2.5 h-fit">
          <h3 className="text-sm font-semibold text-slate-100 flex items-center gap-1.5">
            <FileText className="w-4 h-4 text-emerald-400" /> Stored Reports ({reports.length})
          </h3>
          {reports.length === 0 && (
            <p className="text-xs text-slate-500 py-3">
              No investigations generated yet. Select a water body and click <strong>Generate Investigation</strong> to run the tool-calling agent.
            </p>
          )}
          <div className="space-y-2 max-h-[520px] overflow-y-auto">
            {reports.map((r) => (
              <button
                key={r.id}
                onClick={() => setActive(r)}
                className={`w-full text-left p-3 rounded-lg border transition-colors ${
                  active?.id === r.id
                    ? 'bg-emerald-500/10 border-emerald-500/40'
                    : 'bg-charcoal border-border hover:border-border-strong'
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-semibold text-slate-100 truncate">{r.title}</span>
                  <StatusPill
                    label={r.priority_level}
                    variant={r.priority_level === 'high' ? 'rose' : r.priority_level === 'medium' ? 'amber' : 'emerald'}
                  />
                </div>
                <div className="text-[11px] text-slate-500 mt-1">#{r.id} · {r.water_body_id} · {r.created_at?.slice(0, 10)}</div>
              </button>
            ))}
          </div>
        </div>

        <div className="xl:col-span-2 space-y-4">
          {active ? (
            <div className="bg-surface border border-border rounded-xl p-5 space-y-4">
              <div className="flex flex-wrap items-start justify-between gap-3 border-b border-border pb-3">
                <div>
                  <div className="flex items-center gap-2">
                    <h3 className="text-lg font-semibold text-slate-100">{active.title}</h3>
                    <StatusPill
                      label={`PRIORITY: ${active.priority_level.toUpperCase()}`}
                      variant={active.priority_level === 'high' ? 'rose' : active.priority_level === 'medium' ? 'amber' : 'emerald'}
                    />
                  </div>
                  <div className="text-[11px] text-slate-400 mt-1 font-mono">
                    Report #{active.id} · {active.agent_version} · {active.created_at?.slice(0, 19).replace('T', ' ')} UTC
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <button
                    onClick={() => downloadMarkdown(active.id)}
                    className="flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-charcoal border border-border text-xs text-slate-200 hover:border-emerald-500/40"
                  >
                    <Download className="w-3.5 h-3.5" /> Markdown
                  </button>
                  <button
                    onClick={() => downloadJson(active)}
                    className="flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-charcoal border border-border text-xs text-slate-200 hover:border-emerald-500/40"
                  >
                    <Download className="w-3.5 h-3.5" /> JSON
                  </button>
                </div>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                <div className="p-3.5 rounded-lg bg-charcoal border border-border">
                  <div className="text-[10px] uppercase tracking-wider text-emerald-400 font-semibold mb-1">Observation</div>
                  <p className="text-xs text-slate-200 leading-relaxed">{active.observation_summary}</p>
                </div>
                <div className="p-3.5 rounded-lg bg-charcoal border border-border">
                  <div className="text-[10px] uppercase tracking-wider text-lime-400 font-semibold mb-1">AI Assessment</div>
                  <p className="text-xs text-slate-200 leading-relaxed">{active.ai_assessment}</p>
                </div>
              </div>

              <div className="p-3.5 rounded-lg bg-emerald-500/5 border border-emerald-500/25">
                <div className="text-[10px] uppercase tracking-wider text-emerald-300 font-semibold mb-1">Recommended Action</div>
                <p className="text-xs text-slate-100 leading-relaxed">{active.recommended_action}</p>
              </div>

              <div>
                <h4 className="text-xs font-semibold text-slate-200 mb-2">Traceable Evidence Records ({active.evidence?.length || 0})</h4>
                <div className="space-y-2">
                  {(active.evidence || []).map((e: any) => (
                    <div key={e.id} className="p-2.5 rounded-lg bg-charcoal border border-border text-xs">
                      <div className="flex items-center gap-2 mb-0.5">
                        <StatusPill label={e.source_type} variant="emerald" />
                        <span className="font-mono text-[11px] text-slate-400">{e.source_ref}</span>
                      </div>
                      <p className="text-slate-300 text-[11px]">{e.summary}</p>
                    </div>
                  ))}
                </div>
              </div>

              <DisclaimerBanner tone="warning" text={active.uncertainty_statement} />

              <div>
                <h4 className="text-xs font-semibold text-slate-200 mb-2 flex items-center gap-1.5">
                  <Terminal className="w-3.5 h-3.5 text-lime-400" /> Auditable Tool Execution Trace
                </h4>
                <div className="space-y-1.5 font-mono text-[11px]">
                  {(active.tool_trace || []).map((t: any, idx: number) => (
                    <div key={idx} className="p-2 rounded bg-obsidian border border-border flex flex-col sm:flex-row sm:items-center justify-between gap-1">
                      <span className="text-emerald-400">{t.tool}({JSON.stringify(t.arguments)})</span>
                      <span className="text-slate-400">{t.result_summary}</span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          ) : (
            <div className="bg-surface border border-border rounded-xl p-10 text-center text-sm text-slate-400">
              Select a water body above and click <strong>Generate Investigation</strong> to produce an evidence-backed report.
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
