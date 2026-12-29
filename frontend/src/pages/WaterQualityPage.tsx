import React, { useEffect, useState } from 'react';
import { apiFetch } from '../api';
import { DisclaimerBanner, SectionHeader, StatusPill } from '../components/Badges';

export function WaterQualityPage() {
  const [items, setItems] = useState<any[]>([]);

  useEffect(() => {
    apiFetch('/water-quality').then(setItems).catch(() => {});
  }, []);

  const pillVariant = (cls: string) =>
    cls === 'elevated_proxy' ? 'rose' : cls === 'moderate_proxy' ? 'amber' : 'emerald';

  return (
    <div className="space-y-5">
      <SectionHeader
        title="Water Quality Spectral Proxies"
        subtitle="Experimental remote-sensing indicators for turbidity (NDTI), surface vegetation (NDVI), and possible algal activity."
      />

      <DisclaimerBanner
        tone="warning"
        text="EXPERIMENTAL MODULE: These indicators are satellite-derived spectral proxies ONLY — NOT laboratory-confirmed water quality measurements. ERIWATCH AI does NOT certify drinking-water safety."
      />

      <div className="bg-surface border border-border rounded-xl overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="text-left text-slate-400 border-b border-border bg-charcoal">
                <th className="p-3">Water Body</th>
                <th className="p-3">Date</th>
                <th className="p-3">Turbidity Proxy (NDTI)</th>
                <th className="p-3">Vegetation Proxy (NDVI)</th>
                <th className="p-3">Algal Proxy (NDCI-like)</th>
              </tr>
            </thead>
            <tbody>
              {items.map((item) => {
                const ind = item.proxies?.indicators;
                if (!ind) return null;
                return (
                  <tr key={item.water_body_id} className="border-b border-border/50 text-slate-200 hover:bg-charcoal/50">
                    <td className="p-3">
                      <div className="font-medium">{item.name}</div>
                      <div className="text-[11px] text-slate-500">{item.district}</div>
                    </td>
                    <td className="p-3 font-mono text-slate-400">{item.proxies.observation_date?.slice(0, 10)}</td>
                    <td className="p-3">
                      <div className="flex items-center gap-2">
                        <span className="font-mono">{ind.turbidity_proxy.value}</span>
                        <StatusPill label={ind.turbidity_proxy.classification.replace('_', ' ')} variant={pillVariant(ind.turbidity_proxy.classification)} />
                      </div>
                    </td>
                    <td className="p-3">
                      <div className="flex items-center gap-2">
                        <span className="font-mono">{ind.surface_vegetation_proxy.value}</span>
                        <StatusPill label={ind.surface_vegetation_proxy.classification.replace('_', ' ')} variant={pillVariant(ind.surface_vegetation_proxy.classification)} />
                      </div>
                    </td>
                    <td className="p-3">
                      <div className="flex items-center gap-2">
                        <span className="font-mono">{ind.algal_bloom_proxy.value}</span>
                        <StatusPill label={ind.algal_bloom_proxy.classification.replace('_', ' ')} variant={pillVariant(ind.algal_bloom_proxy.classification)} />
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
