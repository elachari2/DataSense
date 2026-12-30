import {
  CheckCircle2,
  Cpu,
  Database,
  RefreshCw,
  Server,
  Shield,
  XCircle,
} from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import { apiClient, ApiError } from '../api/client';
import type { SystemStatusResponse } from '../types/api';

function StatusBadge({ ok, trueLabel, falseLabel }: { ok: boolean; trueLabel: string; falseLabel: string }) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium ${
        ok ? 'bg-emerald-50 text-emerald-700' : 'bg-rose-50 text-rose-700'
      }`}
    >
      {ok ? <CheckCircle2 className="h-3.5 w-3.5" /> : <XCircle className="h-3.5 w-3.5" />}
      {ok ? trueLabel : falseLabel}
    </span>
  );
}

export function SystemStatusPage() {
  const [status, setStatus] = useState<SystemStatusResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadStatus = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiClient.getAdminSystemStatus();
      setStatus(res);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Impossible de joindre l'API FastAPI.",
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadStatus();
  }, [loadStatus]);

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
        <div>
          <h2 className="text-lg font-semibold text-slate-900">
            Diagnostic technique &amp; état des services
          </h2>
          <p className="mt-1 text-sm text-slate-600">
            État en direct de FastAPI, PostgreSQL, pgvector, Gemini et des corpus chargés (sans exposition de secrets).
          </p>
        </div>
        <button
          type="button"
          onClick={() => void loadStatus()}
          className="inline-flex items-center gap-2 rounded-xl border border-slate-200 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
        >
          <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
          Actualiser
        </button>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-900">
          {error}
        </div>
      )}

      {status && (
        <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 font-semibold text-slate-900">
                <Database className="h-5 w-5 text-indigo-600" />
                PostgreSQL &amp; pgvector
              </div>
              <StatusBadge
                ok={status.database_connected}
                trueLabel="Connecté"
                falseLabel="Hors ligne"
              />
            </div>
            <dl className="mt-4 space-y-2.5 text-sm">
              <div className="flex justify-between gap-4">
                <dt className="text-slate-500">Base de données</dt>
                <dd className="font-mono text-slate-900">{status.database_name}</dd>
              </div>
              <div className="flex justify-between gap-4">
                <dt className="text-slate-500">Extension pgvector</dt>
                <dd>
                  <StatusBadge
                    ok={status.pgvector_enabled}
                    trueLabel="Activée"
                    falseLabel="Absente"
                  />
                </dd>
              </div>
              <div className="flex justify-between gap-4">
                <dt className="text-slate-500">Version moteur</dt>
                <dd className="max-w-xs truncate text-right text-xs text-slate-700">
                  {status.postgres_version || '—'}
                </dd>
              </div>
            </dl>
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 font-semibold text-slate-900">
                <Server className="h-5 w-5 text-indigo-600" />
                Backend FastAPI &amp; IA Gemini
              </div>
              <StatusBadge
                ok={status.llm_configured}
                trueLabel="Clé configurée"
                falseLabel="Clé manquante"
              />
            </div>
            <dl className="mt-4 space-y-2.5 text-sm">
              <div className="flex justify-between gap-4">
                <dt className="text-slate-500">Version DataSense</dt>
                <dd className="font-mono text-slate-900">v{status.version}</dd>
              </div>
              <div className="flex justify-between gap-4">
                <dt className="text-slate-500">Fournisseur LLM</dt>
                <dd className="text-slate-900">{status.llm_provider}</dd>
              </div>
              <div className="flex justify-between gap-4">
                <dt className="text-slate-500">Modèle principal</dt>
                <dd className="font-mono text-xs text-slate-900">{status.llm_primary_model}</dd>
              </div>
              <div className="flex justify-between gap-4">
                <dt className="text-slate-500">Modèles de repli</dt>
                <dd className="text-right font-mono text-xs text-slate-700">
                  {status.llm_fallback_enabled
                    ? status.llm_fallback_models.join(', ') || 'Aucun'
                    : 'Désactivé'}
                </dd>
              </div>
            </dl>
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 font-semibold text-slate-900">
                <Cpu className="h-5 w-5 text-emerald-600" />
                Moteur de recherche sémantique
              </div>
              <StatusBadge
                ok={status.semantic_search.ready}
                trueLabel="Opérationnel"
                falseLabel="Non prêt"
              />
            </div>
            <dl className="mt-4 space-y-2.5 text-sm">
              <div className="flex justify-between gap-4">
                <dt className="text-slate-500">Modèle d’embeddings</dt>
                <dd className="font-mono text-xs text-slate-900">
                  {status.semantic_search.model_name}
                </dd>
              </div>
              <div className="flex justify-between gap-4">
                <dt className="text-slate-500">Dimension des vecteurs</dt>
                <dd className="text-slate-900">
                  {status.semantic_search.embedding_dimension ?? '—'}
                </dd>
              </div>
              <div className="flex justify-between gap-4">
                <dt className="text-slate-500">Embeddings indexés</dt>
                <dd className="tabular-nums text-slate-900">
                  {status.semantic_search.embedding_count}
                </dd>
              </div>
            </dl>
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
            <div className="flex items-center gap-2 font-semibold text-slate-900">
              <Shield className="h-5 w-5 text-indigo-600" />
              Données &amp; Sécurité SQL
            </div>
            <dl className="mt-4 space-y-2.5 text-sm">
              <div className="flex justify-between gap-4">
                <dt className="text-slate-500">Publications arXiv</dt>
                <dd className="tabular-nums text-slate-900">{status.arxiv_paper_count}</dd>
              </div>
              <div className="flex justify-between gap-4">
                <dt className="text-slate-500">Commandes Olist</dt>
                <dd className="tabular-nums text-slate-900">{status.olist_order_count}</dd>
              </div>
              <div className="flex justify-between gap-4">
                <dt className="text-slate-500">Datasets utilisateurs</dt>
                <dd className="tabular-nums text-slate-900">{status.user_dataset_count}</dd>
              </div>
              <div className="flex justify-between gap-4">
                <dt className="text-slate-500">Validation SQL</dt>
                <dd className="text-xs font-medium text-emerald-700">
                  SQLGlot AST · Transactions READ ONLY
                </dd>
              </div>
            </dl>
          </div>
        </div>
      )}
    </div>
  );
}
