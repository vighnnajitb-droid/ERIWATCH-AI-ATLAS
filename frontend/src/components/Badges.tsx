import React from 'react';
import { AlertTriangle, Info } from 'lucide-react';

export function MetricCard({
  label,
  value,
  sublabel,
  accent = 'emerald',
  icon,
}: {
  label: string;
  value: string | number;
  sublabel?: string;
  accent?: 'emerald' | 'lime' | 'amber' | 'rose' | 'slate';
  icon?: React.ReactNode;
}) {
  const accentColor = {
    emerald: 'text-emerald-400',
    lime: 'text-lime-400',
    amber: 'text-amber-400',
    rose: 'text-rose-400',
    slate: 'text-slate-200',
  }[accent];

  return (
    <div className="bg-surface border border-border rounded-xl p-4 flex flex-col justify-between hover:border-border-strong transition-colors">
      <div className="flex items-center justify-between gap-2 mb-2">
        <span className="text-[11px] uppercase tracking-wider text-slate-400 font-medium">{label}</span>
        {icon && <span className="text-slate-500">{icon}</span>}
      </div>
      <div className={`text-2xl font-semibold font-mono tracking-tight ${accentColor}`}>{value}</div>
      {sublabel && <div className="text-[11px] text-slate-500 mt-1">{sublabel}</div>}
    </div>
  );
}

export function StatusPill({
  label,
  variant = 'neutral',
}: {
  label: string;
  variant?: 'emerald' | 'lime' | 'amber' | 'rose' | 'neutral';
}) {
  const styles = {
    emerald: 'bg-lime-500/10 text-lime-300 border-lime-500/30',
    lime: 'bg-lime-500/10 text-lime-300 border-lime-500/30',
    amber: 'bg-amber-500/10 text-amber-300 border-amber-500/30',
    rose: 'bg-rose-500/10 text-rose-300 border-rose-500/30',
    neutral: 'bg-slate-500/10 text-slate-300 border-slate-500/30',
  }[variant];

  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-medium border ${styles}`}>
      {label}
    </span>
  );
}

export function DisclaimerBanner({
  text,
  tone = 'info',
}: {
  text: string;
  tone?: 'info' | 'warning';
}) {
  const isWarn = tone === 'warning';
  return (
    <div
      className={`flex items-start gap-2.5 px-3.5 py-2.5 rounded-lg border text-xs leading-relaxed ${
        isWarn
          ? 'bg-amber-500/5 border-amber-500/25 text-amber-200/90'
          : 'bg-emerald-500/5 border-emerald-500/20 text-slate-300'
      }`}
    >
      {isWarn ? (
        <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
      ) : (
        <Info className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
      )}
      <span>{text}</span>
    </div>
  );
}

export function SectionHeader({
  title,
  subtitle,
  action,
}: {
  title: string;
  subtitle: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 mb-5">
      <div>
        <h2 className="text-xl font-semibold text-slate-100 tracking-tight">{title}</h2>
        <p className="text-xs text-slate-400 mt-0.5">{subtitle}</p>
      </div>
      {action}
    </div>
  );
}
