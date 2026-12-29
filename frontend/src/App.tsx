import React, { useEffect, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  Bot,
  Brain,
  Droplets,
  FileText,
  FlaskConical,
  GitCompare,
  HeartPulse,
  LayoutDashboard,
  Map,
  Menu,
  Moon,
  Sun,
  MessageSquarePlus,
  Satellite,
  ScanSearch,
  Shield,
  Waves,
  X,
} from 'lucide-react';
import { apiFetch } from './api';
import { AuthUser, NavKey, WaterBodySummary } from './types';
import { CommandCenter } from './pages/CommandCenter';
import { MapPage } from './pages/MapPage';
import { SatellitePage } from './pages/SatellitePage';
import { ChangeDetectionPage } from './pages/ChangeDetectionPage';
import { DigitalTwinPage } from './pages/DigitalTwinPage';
import { PredictionCenterPage } from './pages/PredictionCenterPage';
import { EncroachmentPage } from './pages/EncroachmentPage';
import { WaterQualityPage } from './pages/WaterQualityPage';
import { HealthIndexPage } from './pages/HealthIndexPage';
import { CommunityPage } from './pages/CommunityPage';
import { InvestigationAgentPage } from './pages/InvestigationAgentPage';
import { AlertsPage } from './pages/AlertsPage';
import { WatershedPage } from './pages/WatershedPage';
import { AuthorityPortalPage } from './pages/AuthorityPortalPage';

const NAV_ITEMS: { key: NavKey; label: string; icon: React.ComponentType<{ className?: string }> }[] = [
  { key: 'command-center', label: 'Command Center', icon: LayoutDashboard },
  { key: 'map', label: 'Water Intelligence Map', icon: Map },
  { key: 'satellite', label: 'Satellite Analysis', icon: Satellite },
  { key: 'change-detection', label: 'Change Detection', icon: GitCompare },
  { key: 'digital-twins', label: 'Digital Twins', icon: Droplets },
  { key: 'predictions', label: 'AI Prediction Center', icon: Brain },
  { key: 'encroachment', label: 'Encroachment Intel', icon: ScanSearch },
  { key: 'water-quality', label: 'Water Quality', icon: FlaskConical },
  { key: 'health-index', label: 'Water Health Index', icon: HeartPulse },
  { key: 'community', label: 'Community Reports', icon: MessageSquarePlus },
  { key: 'agent', label: 'AI Investigation Agent', icon: Bot },
  { key: 'alerts', label: 'Alert Center', icon: AlertTriangle },
  { key: 'watershed', label: 'Watershed Intel', icon: Waves },
  { key: 'reports', label: 'Investigation Reports', icon: FileText },
  { key: 'authority', label: 'Authority Portal', icon: Shield },
];

export default function App() {
  const [nav, setNav] = useState<NavKey>('command-center');
  const [waterBodies, setWaterBodies] = useState<WaterBodySummary[]>([]);
  const [selectedId, setSelectedId] = useState<string>('WB-TN-006');
  const [user, setUser] = useState<AuthUser | null>(null);
  const [sidebarOpen, setSidebarOpen] = useState(false);

  const [theme, setTheme] = useState(() => document.documentElement.dataset.theme || 'dark');
  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    try { localStorage.setItem('eriwatch-theme', theme); } catch { /* storage blocked */ }
  }, [theme]);

  useEffect(() => {
    apiFetch<WaterBodySummary[]>('/water-bodies')
      .then((list) => {
        setWaterBodies(list);
        if (list.length > 0 && !list.find((w) => w.id === selectedId)) {
          setSelectedId(list[0].id);
        }
      })
      .catch(() => {});

    apiFetch<{ authenticated: boolean; user: AuthUser | null }>('/auth/me')
      .then((res) => setUser(res.user))
      .catch(() => {});
  }, []);

  const renderPage = () => {
    switch (nav) {
      case 'command-center':
        return <CommandCenter waterBodies={waterBodies} onSelectWaterBody={setSelectedId} onNavigate={setNav} />;
      case 'map':
        return <MapPage waterBodies={waterBodies} selectedId={selectedId} onSelectWaterBody={setSelectedId} onNavigate={setNav} />;
      case 'satellite':
        return <SatellitePage waterBodies={waterBodies} selectedId={selectedId} onSelectWaterBody={setSelectedId} />;
      case 'change-detection':
        return <ChangeDetectionPage waterBodies={waterBodies} selectedId={selectedId} onSelectWaterBody={setSelectedId} />;
      case 'digital-twins':
        return <DigitalTwinPage waterBodies={waterBodies} selectedId={selectedId} onSelectWaterBody={setSelectedId} onNavigate={setNav} />;
      case 'predictions':
        return <PredictionCenterPage waterBodies={waterBodies} selectedId={selectedId} onSelectWaterBody={setSelectedId} />;
      case 'encroachment':
        return <EncroachmentPage />;
      case 'water-quality':
        return <WaterQualityPage />;
      case 'health-index':
        return <HealthIndexPage />;
      case 'community':
        return <CommunityPage waterBodies={waterBodies} />;
      case 'agent':
        return <InvestigationAgentPage waterBodies={waterBodies} selectedId={selectedId} onSelectWaterBody={setSelectedId} mode="agent" />;
      case 'reports':
        return <InvestigationAgentPage waterBodies={waterBodies} selectedId={selectedId} onSelectWaterBody={setSelectedId} mode="reports" />;
      case 'alerts':
        return <AlertsPage user={user} />;
      case 'watershed':
        return <WatershedPage user={user} onSelectWaterBody={setSelectedId} onNavigate={setNav} />;
      case 'authority':
        return <AuthorityPortalPage user={user} onAuthChange={setUser} />;
    }
  };

  return (
    <div className="h-screen flex bg-obsidian text-slate-100 overflow-hidden">
      {/* Mobile overlay */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 bg-black/60 z-30 lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Sidebar */}
      <aside
        className={`fixed lg:static inset-y-0 left-0 z-40 w-64 bg-charcoal atlas-contour border-r border-border flex flex-col transform transition-transform duration-200 ${
          sidebarOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'
        }`}
      >
        <div className="h-16 px-4 flex items-center justify-between border-b border-border shrink-0">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-lg bg-emerald-500/15 border border-emerald-500/40 flex items-center justify-center">
              <Activity className="w-4 h-4 text-emerald-400" />
            </div>
            <div>
              <div className="text-sm font-bold tracking-wide text-slate-100">ERIWATCH AI</div>
              <div className="text-[10px] text-emerald-400/90 tracking-wider uppercase">Track 06 · Earth Systems</div>
            </div>
          </div>
          <button onClick={() => setSidebarOpen(false)} className="lg:hidden text-slate-400 hover:text-white">
            <X className="w-4 h-4" />
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto p-2.5 space-y-0.5">
          {NAV_ITEMS.map(({ key, label, icon: Icon }) => {
            const active = nav === key;
            return (
              <button
                key={key}
                onClick={() => {
                  setNav(key);
                  setSidebarOpen(false);
                }}
                className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-lg text-xs font-medium transition-colors ${
                  active
                    ? 'bg-emerald-500/20 text-slate-100 border border-emerald-500/50'
                    : 'text-slate-400 hover:text-slate-100 hover:bg-surface border border-transparent'
                }`}
              >
                <Icon className={`w-4 h-4 shrink-0 ${active ? 'text-emerald-400' : 'text-slate-500'}`} />
                <span className="truncate">{label}</span>
              </button>
            );
          })}
        </nav>

        <div className="p-3 border-t border-border text-[10px] text-slate-500 space-y-1">
          <div className="font-semibold text-slate-400">Observe. Understand. Predict. Protect.</div>
          <div>BEACHHACK Season 08 · MVP</div>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0 overflow-hidden">
        <header className="h-14 px-4 lg:px-6 bg-charcoal/80 backdrop-blur border-b border-border flex items-center justify-between gap-3 shrink-0">
          <div className="flex items-center gap-3">
            <button onClick={() => setSidebarOpen(true)} className="lg:hidden text-slate-300">
              <Menu className="w-5 h-5" />
            </button>
            <span className="text-xs text-slate-400 hidden sm:inline">
              Environmental Intelligence &amp; Water Resource Management Platform
            </span>
          </div>
          <div className="flex items-center gap-2.5">
            <button
              onClick={() => setTheme(theme === 'dark' ? 'light' : 'dark')}
              aria-label={`Switch to ${theme === 'dark' ? 'light' : 'dark'} theme`}
              className="p-1.5 rounded-full border border-border text-emerald-400 hover:border-emerald-500"
            >
              {theme === 'dark' ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
            </button>
            <span className="px-2 py-0.5 rounded-full text-[10px] font-mono bg-amber-500/10 border border-amber-500/30 text-amber-300">
              DEMONSTRATION DATA
            </span>
            <button
              onClick={() => setNav('authority')}
              className="text-xs text-slate-300 hover:text-emerald-300 transition-colors"
            >
              {user ? `${user.full_name} (${user.role})` : 'Sign In'}
            </button>
          </div>
        </header>

        <main className="flex-1 overflow-y-auto p-4 lg:p-6 atlas-grid">
          <div className="max-w-[1440px] mx-auto">{renderPage()}</div>
        </main>
      </div>
    </div>
  );
}
