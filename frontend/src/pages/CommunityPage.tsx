import React, { useEffect, useState } from 'react';
import { Send } from 'lucide-react';
import { apiFetch } from '../api';
import { DisclaimerBanner, SectionHeader, StatusPill } from '../components/Badges';
import { WaterBodySummary } from '../types';

export function CommunityPage({ waterBodies }: { waterBodies: WaterBodySummary[] }) {
  const [reports, setReports] = useState<any[]>([]);
  const [wbId, setWbId] = useState(waterBodies[0]?.id || 'WB-TN-007');
  const [category, setCategory] = useState('pollution');
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [alias, setAlias] = useState('');
  const [photo, setPhoto] = useState<File | null>(null);
  const [feedback, setFeedback] = useState('');
  const [err, setErr] = useState('');

  const loadReports = () => {
    apiFetch('/community-reports').then(setReports).catch(() => {});
  };

  useEffect(loadReports, []);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setFeedback('');
    setErr('');
    const wb = waterBodies.find((w) => w.id === wbId);
    const fd = new FormData();
    fd.append('water_body_id', wbId);
    fd.append('category', category);
    fd.append('title', title);
    fd.append('description', description);
    fd.append('latitude', String(wb?.latitude ?? 13.0));
    fd.append('longitude', String(wb?.longitude ?? 80.1));
    fd.append('reporter_alias', alias || 'Anonymous Citizen');
    if (photo) fd.append('photo', photo);

    try {
      const res = await apiFetch('/community-reports', { method: 'POST', body: fd });
      setFeedback(
        `${res.message}${res.possible_duplicate_of_id ? ` (Flagged as potential duplicate of report #${res.possible_duplicate_of_id}.)` : ''}`
      );
      setTitle('');
      setDescription('');
      setPhoto(null);
      loadReports();
    } catch (ex: any) {
      setErr(ex.message);
    }
  };

  return (
    <div className="space-y-5">
      <SectionHeader
        title="Community Intelligence Portal"
        subtitle="Submit field observations with optional photos. Unverified submissions enter moderation before influencing decisions."
      />

      <DisclaimerBanner text="Community observations are treated as verification leads only until reviewed and verified by authorized analysts or field officers." />

      <div className="grid grid-cols-1 xl:grid-cols-5 gap-5">
        <form onSubmit={submit} className="xl:col-span-2 bg-surface border border-border rounded-xl p-4 space-y-3 h-fit">
          <h3 className="text-sm font-semibold text-slate-100">Submit Environmental Observation</h3>
          {feedback && <div className="text-xs text-emerald-300 bg-emerald-500/10 border border-emerald-500/30 rounded-lg p-2.5">{feedback}</div>}
          {err && <div className="text-xs text-rose-300 bg-rose-500/10 border border-rose-500/30 rounded-lg p-2.5">{err}</div>}
          <div>
            <label className="block text-[11px] text-slate-400 mb-1">Water Body</label>
            <select value={wbId} onChange={(e) => setWbId(e.target.value)} className="w-full px-3 py-1.5 rounded-lg bg-charcoal border border-border text-xs text-slate-200">
              {waterBodies.map((wb) => (
                <option key={wb.id} value={wb.id}>{wb.name}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-[11px] text-slate-400 mb-1">Observation Category</label>
            <select value={category} onChange={(e) => setCategory(e.target.value)} className="w-full px-3 py-1.5 rounded-lg bg-charcoal border border-border text-xs text-slate-200">
              <option value="pollution">Visible Pollution</option>
              <option value="water_level">Unusual Water Spread / Level</option>
              <option value="vegetation">Algae / Aquatic Vegetation</option>
              <option value="boundary_change">Possible Boundary Change</option>
              <option value="maintenance">Bund / Outlet Maintenance</option>
            </select>
          </div>
          <div>
            <label className="block text-[11px] text-slate-400 mb-1">Short Title</label>
            <input required value={title} onChange={(e) => setTitle(e.target.value)} placeholder="e.g., Foam observed near north inlet" className="w-full px-3 py-1.5 rounded-lg bg-charcoal border border-border text-xs text-slate-200" />
          </div>
          <div>
            <label className="block text-[11px] text-slate-400 mb-1">Details</label>
            <textarea required rows={3} value={description} onChange={(e) => setDescription(e.target.value)} placeholder="Describe what you observed and approximate time…" className="w-full px-3 py-1.5 rounded-lg bg-charcoal border border-border text-xs text-slate-200" />
          </div>
          <div>
            <label className="block text-[11px] text-slate-400 mb-1">Your Display Alias (Optional)</label>
            <input value={alias} onChange={(e) => setAlias(e.target.value)} placeholder="Anonymous Citizen" className="w-full px-3 py-1.5 rounded-lg bg-charcoal border border-border text-xs text-slate-200" />
          </div>
          <div>
            <label className="block text-[11px] text-slate-400 mb-1">Photo Attachment (JPG/PNG/WEBP, max 5MB)</label>
            <input type="file" accept=".jpg,.jpeg,.png,.webp" onChange={(e) => setPhoto(e.target.files?.[0] || null)} className="w-full text-xs text-slate-400" />
          </div>
          <button type="submit" className="w-full flex items-center justify-center gap-1.5 py-2 rounded-lg bg-emerald-500/20 border border-emerald-500/40 text-emerald-300 text-xs font-medium hover:bg-emerald-500/30">
            <Send className="w-3.5 h-3.5" /> Submit Observation
          </button>
        </form>

        <div className="xl:col-span-3 space-y-3">
          {reports.map((r) => (
            <div key={r.id} className="bg-surface border border-border rounded-xl p-4 space-y-1.5">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <h4 className="text-sm font-semibold text-slate-100">{r.title}</h4>
                  <div className="text-[11px] text-slate-500">{r.water_body_name} · {r.category} · {r.reporter_alias}</div>
                </div>
                <div className="flex items-center gap-1.5">
                  {r.duplicate_of_id && <StatusPill label={`dup #${r.duplicate_of_id}`} variant="amber" />}
                  <StatusPill label={r.status} variant={r.status === 'verified' ? 'emerald' : r.status === 'dismissed' ? 'rose' : 'amber'} />
                </div>
              </div>
              <p className="text-xs text-slate-300 leading-relaxed">{r.description}</p>
              {r.moderator_note && <div className="text-[11px] text-emerald-400/90 pt-1">Moderator note: {r.moderator_note}</div>}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
