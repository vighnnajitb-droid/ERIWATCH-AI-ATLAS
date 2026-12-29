import React, { useEffect, useState } from 'react';
import { apiFetch } from '../api';
import { DisclaimerBanner, SectionHeader, StatusPill } from '../components/Badges';

export function EncroachmentPage() {
  const [items, setItems] = useState<any[]>([]);

  useEffect(() => {
    apiFetch('/encroachment').then(setItems).catch(() => {});
  }, []);

  return (
    <div className="space-y-5">
      <SectionHeader
        title="Encroachment & Boundary Screening"
        subtitle="Geospatial screening comparing historical and recent peak water-body extents to prioritize field verification."
      />

      <DisclaimerBanner
        tone="warning"
        text="LEGAL DISCLAIMER: Satellite imagery screening can identify possible surface-extent contractions or land-cover changes near water-body boundaries. It CANNOT establish legal encroachment or unlawful occupation. Independent cadastral surveys and field verification are strictly required."
      />

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {items.map((item) => {
          const s = item.screening;
          const variant =
            s.screening_status === 'priority_field_verification'
              ? 'rose'
              : s.screening_status === 'monitor_boundary'
              ? 'amber'
              : 'emerald';
          return (
            <div key={item.water_body_id} className="bg-surface border border-border rounded-xl p-4 space-y-2.5">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <h3 className="text-sm font-semibold text-slate-100">{item.name}</h3>
                  <div className="text-[11px] text-slate-500">{item.water_body_id} · {item.district}</div>
                </div>
                <StatusPill label={s.screening_status?.replace(/_/g, ' ') || 'n/a'} variant={variant} />
              </div>
              <div className="grid grid-cols-3 gap-2 text-xs">
                <div className="p-2 rounded bg-charcoal border border-border">
                  <div className="text-[10px] text-slate-500">Early Peak</div>
                  <div className="font-mono text-slate-200">{s.early_peak_area_km2} km²</div>
                </div>
                <div className="p-2 rounded bg-charcoal border border-border">
                  <div className="text-[10px] text-slate-500">Recent Peak</div>
                  <div className="font-mono text-slate-200">{s.recent_peak_area_km2} km²</div>
                </div>
                <div className="p-2 rounded bg-charcoal border border-border">
                  <div className="text-[10px] text-slate-500">Peak Shift</div>
                  <div className={`font-mono ${s.peak_extent_delta_pct < -10 ? 'text-rose-400' : 'text-emerald-400'}`}>
                    {s.peak_extent_delta_pct >= 0 ? '+' : ''}{s.peak_extent_delta_pct}%
                  </div>
                </div>
              </div>
              <p className="text-xs text-slate-400 leading-relaxed">{s.summary}</p>
            </div>
          );
        })}
      </div>
    </div>
  );
}
