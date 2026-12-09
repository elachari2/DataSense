import {
  ArrowRight,
  BookOpen,
  Cpu,
  Database,
  Layers,
  ShoppingBag,
  Sparkles,
} from 'lucide-react';
import { useEffect, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { apiClient, ApiError } from '../api/client';
import type {
  ArxivSummaryResponse,
  DashboardSummaryResponse,
  PageId,
} from '../types/api';

interface DashboardPageProps {
  onNavigate: (page: PageId) => void;
}

function formatCount(value: number): string {
  return new Intl.NumberFormat('fr-FR').format(value);
}

export function DashboardPage({ onNavigate }: DashboardPageProps) {
  const [summary, setSummary] = useState<DashboardSummaryResponse | null>(null);
  const [arxivSummary, setArxivSummary] = useState<ArxivSummaryResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      setError(null);
      try {
        const dash = await apiClient.getDashboard();
        if (!active) return;
        setSummary(dash);
        if (dash.arxiv_paper_count > 0) {
          try {
            const arxiv = await apiClient.getArxivSummary();
            if (active) setArxivSummary(arxiv);
          } catch {
            // Non-blocking if arXiv table is absent
          }
        }
      } catch (err) {
        if (!active) return;
        setError(
          err instanceof ApiError
            ? err.message
            : 'Impossible de charger les métriques du tableau de bord.',
        );
      } finally {
        if (active) setLoading(false);
      }
    }
    void load();
    return () => {
      active = false;
    };
  }, []);

  if (loading) {
    return (
      <div className="space-y-6">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {[1, 2, 3, 4].map((idx) => (
            <div
              key={idx}
              className="h-32 animate-pulse rounded-xl border border-slate-200 bg-white p-5"
            />
          ))}
        </div>
        <div className="h-72 animate-pulse rounded-xl border border-slate-200 bg-white" />
      </div>
    );
  }

  if (error || !summary) {
    return (
      <div className="rounded-xl border border-rose-200 bg-rose-50 p-6 text-sm text-rose-900">
        {error || 'Données du tableau de bord indisponibles.'}
      </div>
    );
  }

  const activeDataset = summary.active_user_dataset;

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-xs sm:flex-row sm:items-center">
        <div>
          <span className="inline-flex items-center gap-1.5 rounded-full bg-indigo-50 px-2.5 py-0.5 text-xs font-medium text-indigo-700">
            <Sparkles className="h-3.5 w-3.5" /> Plateforme Multi-Datasets &amp; RAG
          </span>
          <h2 className="mt-2 text-xl font-semibold text-slate-900">
            Vue analytique de DataSense
          </h2>
          <p className="mt-1 text-sm text-slate-600">
            Supervision temps réel de PostgreSQL, des datasets utilisateurs, du corpus arXiv et du schéma Olist.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => onNavigate('assistant')}
            className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white shadow-xs transition hover:bg-indigo-700"
          >
            Ouvrir l’Assistant IA <ArrowRight className="h-4 w-4" />
          </button>
          <button
            type="button"
            onClick={() => onNavigate('datasets')}
            className="inline-flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-4 py-2 text-sm font-medium text-slate-700 transition hover:bg-slate-50"
          >
            Importer un dataset
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <div className="flex items-center justify-between text-xs font-medium uppercase tracking-wide text-slate-500">
            <span>Datasets utilisateurs</span>
            <Database className="h-4 w-4 text-indigo-600" />
          </div>
          <div className="mt-3 text-3xl font-semibold tabular-nums text-slate-900">
            {formatCount(summary.user_dataset_count)}
          </div>
          <p className="mt-2 truncate text-xs text-slate-600">
            {activeDataset
              ? `Actif : ${activeDataset.original_filename} (${formatCount(activeDataset.row_count)} × ${activeDataset.column_count})`
              : 'Aucun dataset utilisateur actif'}
          </p>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <div className="flex items-center justify-between text-xs font-medium uppercase tracking-wide text-slate-500">
            <span>Publications arXiv</span>
            <BookOpen className="h-4 w-4 text-indigo-600" />
          </div>
          <div className="mt-3 text-3xl font-semibold tabular-nums text-slate-900">
            {formatCount(summary.arxiv_paper_count)}
          </div>
          <p className="mt-2 text-xs text-slate-600">
            {arxivSummary?.earliest_update && arxivSummary?.latest_update
              ? `Période : ${arxivSummary.earliest_update.slice(0, 4)} – ${arxivSummary.latest_update.slice(0, 4)}`
              : 'Table public.arxiv_papers'}
          </p>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <div className="flex items-center justify-between text-xs font-medium uppercase tracking-wide text-slate-500">
            <span>Moteur sémantique</span>
            <Cpu className="h-4 w-4 text-emerald-600" />
          </div>
          <div className="mt-3 flex items-baseline gap-2">
            <span className="text-3xl font-semibold tabular-nums text-slate-900">
              {formatCount(summary.semantic_search.embedding_count)}
            </span>
            <span
              className={`rounded-full px-2 py-0.5 text-xs font-medium ${
                summary.semantic_search.ready
                  ? 'bg-emerald-50 text-emerald-700'
                  : 'bg-amber-50 text-amber-700'
              }`}
            >
              {summary.semantic_search.ready ? 'Prêt' : 'Non indexé'}
            </span>
          </div>
          <p className="mt-2 truncate text-xs text-slate-600">
            pgvector {summary.semantic_search.embedding_dimension ?? 384}D · {summary.semantic_search.model_name}
          </p>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <div className="flex items-center justify-between text-xs font-medium uppercase tracking-wide text-slate-500">
            <span>Schéma Olist</span>
            <ShoppingBag className="h-4 w-4 text-amber-600" />
          </div>
          <div className="mt-3 text-3xl font-semibold tabular-nums text-slate-900">
            {summary.olist_available ? formatCount(summary.olist_order_count) : '0'}
          </div>
          <p className="mt-2 text-xs text-slate-600">
            {summary.olist_available
              ? `Commandes · ${formatCount(summary.olist_customer_count)} clients`
              : 'Tables Olist non détectées'}
          </p>
        </div>
      </div>

      {arxivSummary && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
            <div className="mb-4 flex items-center justify-between">
              <div>
                <h3 className="text-sm font-semibold text-slate-900">
                  Publications arXiv par année de mise à jour
                </h3>
                <p className="text-xs text-slate-500">
                  Distribution réelle issue de PostgreSQL (`public.arxiv_papers`)
                </p>
              </div>
              <Layers className="h-4 w-4 text-slate-400" />
            </div>
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%" minWidth={1} minHeight={200}>
                <BarChart data={arxivSummary.yearly_counts}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="year" tick={{ fontSize: 12, fill: '#475569' }} />
                  <YAxis tick={{ fontSize: 12, fill: '#475569' }} />
                  <Tooltip />
                  <Bar dataKey="count" name="Publications" fill="#4f46e5" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
            <div className="mb-4 flex items-center justify-between">
              <div>
                <h3 className="text-sm font-semibold text-slate-900">
                  Catégories arXiv les plus représentées
                </h3>
                <p className="text-xs text-slate-500">
                  Catégories multi-étiquettes sur les {formatCount(arxivSummary.total_papers)} articles
                </p>
              </div>
              <BookOpen className="h-4 w-4 text-slate-400" />
            </div>
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%" minWidth={1} minHeight={200}>
                <BarChart data={arxivSummary.top_categories.slice(0, 8)} layout="vertical">
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis type="number" tick={{ fontSize: 12, fill: '#475569' }} />
                  <YAxis
                    type="category"
                    dataKey="category"
                    width={72}
                    tick={{ fontSize: 12, fill: '#334155' }}
                  />
                  <Tooltip />
                  <Bar dataKey="count" name="Articles" fill="#0f766e" radius={[0, 6, 6, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs lg:col-span-2">
          <h3 className="text-sm font-semibold text-slate-900">Activité récente enregistrée</h3>
          <p className="text-xs text-slate-500">
            Historique issu uniquement de PostgreSQL et du manifeste arXiv local.
          </p>
          {summary.recent_activity.length === 0 ? (
            <div className="mt-4 rounded-lg border border-dashed border-slate-200 p-6 text-center text-sm text-slate-500">
              Aucune activité récente enregistrée.
            </div>
          ) : (
            <ul className="mt-4 divide-y divide-slate-100">
              {summary.recent_activity.map((item, idx) => (
                <li key={`${item.title}-${idx}`} className="flex items-start justify-between gap-4 py-3">
                  <div>
                    <div className="text-sm font-medium text-slate-900">{item.title}</div>
                    <div className="text-xs text-slate-500">{item.detail}</div>
                  </div>
                  {item.timestamp && (
                    <span className="shrink-0 text-xs tabular-nums text-slate-400">
                      {item.timestamp.slice(0, 16).replace('T', ' ')}
                    </span>
                  )}
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <h3 className="text-sm font-semibold text-slate-900">Modes d’analyse disponibles</h3>
          <div className="mt-4 space-y-2.5">
            {[
              { id: 'arxiv' as const, name: 'arXiv + RAG pgvector', page: 'semantic' as const },
              { id: 'olist' as const, name: 'Olist E-commerce (SQL)', page: 'assistant' as const },
              { id: 'user' as const, name: 'Dataset utilisateur actif', page: 'explorer' as const },
            ].map((item) => {
              const enabled = summary.available_modes.includes(item.id);
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => onNavigate(item.page)}
                  className="flex w-full items-center justify-between rounded-lg border border-slate-200 px-3.5 py-2.5 text-left transition hover:bg-slate-50"
                >
                  <span className="text-sm font-medium text-slate-800">{item.name}</span>
                  <span
                    className={`rounded-full px-2 py-0.5 text-[11px] font-medium ${
                      enabled
                        ? 'bg-emerald-50 text-emerald-700'
                        : 'bg-slate-100 text-slate-500'
                    }`}
                  >
                    {enabled ? 'Actif' : 'Indisponible'}
                  </span>
                </button>
              );
            })}
          </div>
        </div>
      </div>
    </div>
  );
}
