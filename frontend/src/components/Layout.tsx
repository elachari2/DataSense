import {
  Compass,
  FolderOpen,
  Home,
  LogIn,
  LogOut,
  Menu,
  MessageSquareText,
  Settings,
  ShieldCheck,
  Sparkles,
  UserCircle2,
  X,
} from 'lucide-react';
import { useState, type ReactNode } from 'react';
import type { PageId, PrivacyStatus, UserInfo } from '../types/api';

interface LayoutProps {
  activePage: PageId;
  onNavigate: (page: PageId) => void;
  activeDatasetLabel: string | null;
  privacy: PrivacyStatus | null;
  user: UserInfo | null;
  onOpenAuth: () => void;
  onLogout: () => void;
  children: ReactNode;
}

const BASE_NAV_ITEMS: {
  id: PageId;
  label: string;
  subtitle: string;
  icon: typeof Home;
}[] = [
  {
    id: 'home',
    label: 'Accueil',
    subtitle: 'Importer et démarrer',
    icon: Home,
  },
  {
    id: 'overview',
    label: 'Aperçu des données',
    subtitle: 'Compréhension & qualité',
    icon: Sparkles,
  },
  {
    id: 'assistant',
    label: 'Assistant',
    subtitle: 'Questions & graphiques',
    icon: MessageSquareText,
  },
  {
    id: 'datasets',
    label: 'Mes données',
    subtitle: 'Fichiers & aperçu',
    icon: FolderOpen,
  },
  {
    id: 'demos',
    label: 'Démonstrations',
    subtitle: 'Exemples optionnels',
    icon: Compass,
  },
];

export function Layout({
  activePage,
  onNavigate,
  activeDatasetLabel,
  privacy,
  user,
  onOpenAuth,
  onLogout,
  children,
}: LayoutProps) {
  const [mobileOpen, setMobileOpen] = useState(false);

  const navItems =
    user?.role === 'admin'
      ? [
          ...BASE_NAV_ITEMS,
          {
            id: 'admin' as PageId,
            label: 'Administration',
            subtitle: 'Diagnostics techniques',
            icon: Settings,
          },
        ]
      : BASE_NAV_ITEMS;

  const currentNav = navItems.find((item) => item.id === activePage) ?? navItems[0];

  const handleSelect = (id: PageId) => {
    onNavigate(id);
    setMobileOpen(false);
  };

  const sidebarContent = (
    <div className="flex h-full flex-col bg-slate-950 text-slate-100">
      <div className="flex items-center justify-between border-b border-slate-800/80 px-5 py-4">
        <div className="flex items-center gap-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-indigo-600 text-white shadow-sm">
            <Sparkles className="h-5 w-5" />
          </div>
          <div>
            <div className="text-base font-semibold tracking-tight text-white">
              DataSense
            </div>
            <div className="text-[11px] font-medium text-slate-400">
              Votre analyste personnel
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
        {navItems.map((item) => {
          const Icon = item.icon;
          const isActive = item.id === activePage;
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => handleSelect(item.id)}
              className={`flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-left transition-colors ${
                isActive
                  ? 'bg-indigo-600 text-white shadow-sm'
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

      <div className="space-y-2.5 border-t border-slate-800/80 p-4 text-xs text-slate-300">
        {activeDatasetLabel && (
          <div className="rounded-xl bg-slate-900 px-3 py-2">
            <div className="text-[10px] uppercase tracking-wider text-slate-400">
              Jeu de données actif
            </div>
            <div className="mt-0.5 truncate font-medium text-white">
              {activeDatasetLabel}
            </div>
          </div>
        )}

        {privacy && (
          <div
            className="flex items-center gap-2 rounded-xl bg-slate-900/70 px-3 py-2 text-[11px] text-slate-300"
            title={privacy.mode_description}
          >
            <ShieldCheck
              className={`h-4 w-4 shrink-0 ${
                privacy.active_provider_local ? 'text-emerald-400' : 'text-indigo-400'
              }`}
            />
            <span className="truncate">{privacy.mode_label}</span>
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
                {currentNav.subtitle}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            {activeDatasetLabel && (
              <button
                type="button"
                onClick={() => onNavigate('overview')}
                className="hidden items-center gap-1.5 rounded-full border border-indigo-200 bg-indigo-50 px-3 py-1 text-xs font-medium text-indigo-700 hover:bg-indigo-100 md:inline-flex"
              >
                <Sparkles className="h-3.5 w-3.5" />
                {activeDatasetLabel}
              </button>
            )}

            {user ? (
              <div className="flex items-center gap-2">
                <span className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs font-medium text-slate-700">
                  <UserCircle2 className="h-4 w-4 text-indigo-600" />
                  {user.display_name}
                </span>
                <button
                  type="button"
                  onClick={onLogout}
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-600 hover:bg-slate-100"
                  title="Se déconnecter"
                >
                  <LogOut className="h-3.5 w-3.5" />
                  <span className="hidden sm:inline">Déconnexion</span>
                </button>
              </div>
            ) : (
              <button
                type="button"
                onClick={onOpenAuth}
                className="inline-flex items-center gap-1.5 rounded-xl bg-slate-900 px-3.5 py-1.5 text-xs font-medium text-white hover:bg-slate-800"
              >
                <LogIn className="h-3.5 w-3.5" />
                Connexion
              </button>
            )}
          </div>
        </header>

        <main className="mx-auto w-full max-w-6xl flex-1 p-4 sm:p-6">{children}</main>
      </div>
    </div>
  );
}
