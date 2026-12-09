import {
  Activity,
  Bot,
  Database,
  LayoutDashboard,
  Menu,
  Search,
  Settings,
  Table2,
  X,
} from 'lucide-react';
import { useState, type ReactNode } from 'react';
import type { PageId } from '../types/api';

interface LayoutProps {
  activePage: PageId;
  onNavigate: (page: PageId) => void;
  dbConnected: boolean | null;
  activeDatasetLabel: string | null;
  children: ReactNode;
}

const NAV_ITEMS: {
  id: PageId;
  label: string;
  subtitle: string;
  icon: typeof LayoutDashboard;
}[] = [
  {
    id: 'dashboard',
    label: 'Tableau de bord',
    subtitle: 'Vue globale & métriques',
    icon: LayoutDashboard,
  },
  {
    id: 'datasets',
    label: 'Gestion des données',
    subtitle: 'Import CSV/JSON & profilage',
    icon: Database,
  },
  {
    id: 'assistant',
    label: 'Assistant IA',
    subtitle: 'NL2SQL Gemini & synthèses',
    icon: Bot,
  },
  {
    id: 'semantic',
    label: 'Recherche sémantique',
    subtitle: 'Publications arXiv & pgvector',
    icon: Search,
  },
  {
    id: 'explorer',
    label: 'Explorateur de données',
    subtitle: 'Pagination serveur & stats',
    icon: Table2,
  },
  {
    id: 'status',
    label: 'État du système',
    subtitle: 'PostgreSQL, IA & diagnostics',
    icon: Settings,
  },
];

export function Layout({
  activePage,
  onNavigate,
  dbConnected,
  activeDatasetLabel,
  children,
}: LayoutProps) {
  const [mobileOpen, setMobileOpen] = useState(false);

  const currentNav = NAV_ITEMS.find((item) => item.id === activePage) ?? NAV_ITEMS[0];

  const handleSelect = (id: PageId) => {
    onNavigate(id);
    setMobileOpen(false);
  };

  const sidebarContent = (
    <div className="flex h-full flex-col bg-slate-950 text-slate-100">
      <div className="flex items-center justify-between border-b border-slate-800/80 px-5 py-4">
        <div className="flex items-center gap-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-indigo-600 text-white shadow-sm">
            <Activity className="h-5 w-5" />
          </div>
          <div>
            <div className="text-base font-semibold tracking-tight text-white">
              DataSense
            </div>
            <div className="text-[11px] font-medium uppercase tracking-wider text-slate-400">
              Analytics &amp; RAG Studio
            </div>
          </div>
        </div>
        <button
          type="button"
          className="rounded-md p-1 text-slate-400 hover:bg-slate-800 hover:text-white lg:hidden"
          onClick={() => setMobileOpen(false)}
          aria-label="Fermer le menu"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      <nav aria-label="Navigation principale" className="mt-4 flex-1 space-y-1 px-3">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const isActive = item.id === activePage;
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => handleSelect(item.id)}
              className={`flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-left transition-colors ${
                isActive
                  ? 'bg-indigo-600/90 text-white shadow-sm'
                  : 'text-slate-300 hover:bg-slate-800/80 hover:text-white'
              }`}
            >
              <Icon
                className={`h-4 w-4 shrink-0 ${
                  isActive ? 'text-white' : 'text-slate-400'
                }`}
              />
              <div className="min-w-0">
                <div className="truncate text-sm font-medium">{item.label}</div>
                <div
                  className={`truncate text-[11px] ${
                    isActive ? 'text-indigo-100' : 'text-slate-400'
                  }`}
                >
                  {item.subtitle}
                </div>
              </div>
            </button>
          );
        })}
      </nav>

      <div className="border-t border-slate-800/80 p-4 text-xs text-slate-400">
        <div className="flex items-center justify-between">
          <span>PostgreSQL + pgvector</span>
          <span
            className={`inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-[11px] font-medium ${
              dbConnected === true
                ? 'bg-emerald-500/15 text-emerald-300'
                : dbConnected === false
                  ? 'bg-rose-500/15 text-rose-300'
                  : 'bg-slate-800 text-slate-300'
            }`}
          >
            <span
              className={`h-1.5 w-1.5 rounded-full ${
                dbConnected === true
                  ? 'bg-emerald-400'
                  : dbConnected === false
                    ? 'bg-rose-400'
                    : 'bg-slate-400'
              }`}
            />
            {dbConnected === true
              ? 'Connecté'
              : dbConnected === false
                ? 'Hors ligne'
                : 'Vérification'}
          </span>
        </div>
        {activeDatasetLabel && (
          <div className="mt-2 truncate rounded bg-slate-900 px-2.5 py-1.5 text-[11px] text-slate-300">
            Dataset actif : <span className="font-medium text-white">{activeDatasetLabel}</span>
          </div>
        )}
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-slate-50">
      <aside className="hidden w-68 shrink-0 lg:block">{sidebarContent}</aside>

      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-slate-900/60"
            onClick={() => setMobileOpen(false)}
          />
          <aside className="relative z-10 w-72 max-w-full">{sidebarContent}</aside>
        </div>
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 flex h-16 items-center justify-between border-b border-slate-200 bg-white/95 px-4 backdrop-blur sm:px-6">
          <div className="flex items-center gap-3">
            <button
              type="button"
              className="rounded-lg border border-slate-200 p-2 text-slate-600 hover:bg-slate-100 lg:hidden"
              onClick={() => setMobileOpen(true)}
              aria-label="Ouvrir le menu"
            >
              <Menu className="h-4 w-4" />
            </button>
            <div>
              <h1 className="text-base font-semibold text-slate-900 sm:text-lg">
                {currentNav.label}
              </h1>
              <p className="hidden text-xs text-slate-500 sm:block">
                DataSense · {currentNav.subtitle}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            {activeDatasetLabel && (
              <span className="hidden rounded-full border border-indigo-200 bg-indigo-50 px-3 py-1 text-xs font-medium text-indigo-700 md:inline-flex">
                Actif : {activeDatasetLabel}
              </span>
            )}
            <span
              className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-medium ${
                dbConnected === true
                  ? 'border-emerald-200 bg-emerald-50 text-emerald-700'
                  : dbConnected === false
                    ? 'border-rose-200 bg-rose-50 text-rose-700'
                    : 'border-slate-200 bg-slate-100 text-slate-600'
              }`}
            >
              <span
                className={`h-2 w-2 rounded-full ${
                  dbConnected === true
                    ? 'bg-emerald-500'
                    : dbConnected === false
                      ? 'bg-rose-500'
                      : 'bg-slate-400'
                }`}
              />
              {dbConnected === true ? 'PostgreSQL OK' : dbConnected === false ? 'DB hors ligne' : 'Connexion...'}
            </span>
          </div>
        </header>

        <main className="mx-auto w-full max-w-7xl flex-1 p-4 sm:p-6">{children}</main>
      </div>
    </div>
  );
}
