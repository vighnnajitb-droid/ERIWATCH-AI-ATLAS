import React, { useState } from 'react';
import { Bot, Download, Lock } from 'lucide-react';
import { apiFetch } from '../../api';
import { DisclaimerBanner, StatusPill } from '../Badges';
import { AuthUser, NavKey } from '../../types';

interface WatershedInvestigatorProps {
  watersheds: any[];
  lakes: any[];
  rivers: any[];
  user: AuthUser | null;
  onNavigate: (nav: NavKey) => void;
}

export function WatershedInvestigator({
  watersheds,
  lakes,
  rivers,
  user,
  onNavigate,
}: WatershedInvestigatorProps) {
  const [targetType, setTargetType] = useState<'watershed' | 'lake' | 'river'>('watershed');
  const [targetId, setTargetId] = useState<string>(watersheds[0]?.watershed_id || 'WS-TN-PLR');
  const [report, setReport] = useState<any>(null);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState('');

  const handleTypeChange = (next: 'watershed' | 'lake' | 'river') => {
    setTargetType(next);
    setError('');
    if (next === 'watershed') setTargetId(watersheds[0]?.watershed_id || '');
    else if (next === 'lake') setTargetId(lakes[0]?.id || '');
    else setTargetId(rivers[0]?.id || '');
  };

  const runInvestigation = async () => {
    setRunning(true);
    setError('');
    try {
      const res = await apiFetch('/watershed/investigate', {
        method: 'POST',
        body: JSON.stringify({ target_type: targetType, target_id: targetId }),
      });
      setReport(res);
    } catch (e: any) {
      setError(e.message || 'Investigation failed.');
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
    a.download = `eriwatch_watershed_investigation_${id}.md`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const downloadJson = (rep: any) => {
    const blob = new Blob([JSON.stringify(rep, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `eriwatch_watershed_investigation_${rep.id}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const canInvestigate = user && (user.role === 'authority' || user.role === 'analyst');

  return (
    <div className="bg-surface border border-border rounded-xl p-4 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="text-sm font-semibold text-slate-100 flex items-center gap-1.5">
            <Bot className="w-4 h-4 text-emerald-400" /> AI Watershed Risk Investigator
          </h3>
          <p className="text-[11px] text-slate-400">
            Generate an RBAC-protected, evidence-backed risk assessment for a watershed, lake, or river segment.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select
            value={targetType}
            onChange={(e) => handleTypeChange(e.target.value as 'watershed' | 'lake' | 'river')}
            className="px-2.5 py-1.5 rounded-lg bg-charcoal border border-border text-xs text-slate-200"
          >
            <option value="watershed">Watershed</option>
            <option value="lake">Lake / Reservoir</option>
            <option value="river">River / Channel</option>
          </select>

          <select
            value={targetId}
            onChange={(e) => setTargetId(e.target.value)}
            className="px-2.5 py-1.5 rounded-lg bg-charcoal border border-border text-xs text-slate-200 max-w-[240px]"
          >
            {targetType === 'watershed' &&
              watersheds.map((w) => (
                <option key={w.watershed_id} value={w.watershed_id}>
                  {w.name} ({w.watershed_id})
                </option>
              ))}
            {targetType === 'lake' &&
              lakes.map((l) => (
                <option key={l.id} value={l.id}>
                  {l.name} ({l.id})
                </option>
              ))}
            {targetType === 'river' &&
              rivers.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.name} ({r.id})
                </option>
              ))}
          </select>

          <button
            onClick={runInvestigation}
            disabled={running}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-500/20 border border-emerald-500/40 text-emerald-300 text-xs font-medium hover:bg-emerald-500/30 disabled:opacity-50"
          >
            <Bot className="w-3.5 h-3.5" /> {running ? 'Investigating…' : 'Run Investigator'}
          </button>
        </div>
      </div>

      {!canInvestigate && (
        <div className="flex flex-wrap items-center justify-between gap-2 p-3 rounded-lg bg-amber-500/5 border border-amber-500/25 text-xs text-amber-200">
          <span className="flex items-center gap-1.5">
            <Lock className="w-4 h-4 shrink-0" />
            Protected action: Sign in as an <strong>Authority</strong> or <strong>Analyst</strong> to generate persisted watershed investigation reports.
          </span>
          <button
            onClick={() => onNavigate('authority')}
            className="px-2.5 py-1 rounded bg-charcoal border border-border text-slate-200 hover:border-emerald-500/40"
          >
            Open Sign-In
          </button>
        </div>
      )}

      {error && <DisclaimerBanner tone="warning" text={error} />}

      {report && (
        <div className="space-y-3 border-t border-border pt-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <h4 className="text-sm font-semibold text-slate-100">{report.title}</h4>
              <StatusPill
                label={`PRIORITY: ${report.priority_level.toUpperCase()}`}
                variant={report.priority_level === 'high' ? 'rose' : report.priority_level === 'medium' ? 'amber' : 'emerald'}
              />
            </div>
            <div className="flex items-center gap-2">
              <button
                onClick={() => downloadMarkdown(report.id)}
                className="flex items-center gap-1 px-2.5 py-1 rounded bg-charcoal border border-border text-xs text-slate-200 hover:border-emerald-500/40"
              >
                <Download className="w-3.5 h-3.5" /> Markdown
              </button>
              <button
                onClick={() => downloadJson(report)}
                className="flex items-center gap-1 px-2.5 py-1 rounded bg-charcoal border border-border text-xs text-slate-200 hover:border-emerald-500/40"
              >
                <Download className="w-3.5 h-3.5" /> JSON
              </button>
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
            <div className="p-3 rounded-lg bg-charcoal border border-border">
              <div className="text-[10px] uppercase text-emerald-400 font-semibold mb-1">Observation Summary</div>
              <p className="text-slate-200">{report.observation_summary}</p>
            </div>
            <div className="p-3 rounded-lg bg-charcoal border border-border">
              <div className="text-[10px] uppercase text-lime-400 font-semibold mb-1">Risk Assessment</div>
              <p className="text-slate-200">{report.ai_assessment}</p>
            </div>
          </div>

          {/* Structured findings when returned by watershed/river investigator */}
          {Array.isArray(report.structured_payload?.findings) && report.structured_payload.findings.length > 0 && (
            <div className="space-y-2">
              <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                Evidence-Backed Findings
              </div>
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-2.5">
                {report.structured_payload.findings.map((f: any, idx: number) => (
                  <div key={idx} className="p-3 rounded-lg bg-charcoal border border-border text-xs space-y-1">
                    <div className="font-semibold text-slate-100">{f.finding}</div>
                    <div className="text-slate-300 text-[11px]">{f.supporting_observation}</div>
                    <div className="text-[10px] font-mono text-slate-400">
                      Date: {f.observation_date} · Source: {f.data_source}
                    </div>
                    <div className="text-[10px] text-amber-300/90">Uncertainty: {f.confidence_uncertainty}</div>
                    <div className="text-[11px] text-emerald-300">Action: {f.recommended_verification_action}</div>
                  </div>
                ))}
              </div>
            </div>
          )}

          <DisclaimerBanner tone="warning" text={report.uncertainty_statement} />
        </div>
      )}
    </div>
  );
}
