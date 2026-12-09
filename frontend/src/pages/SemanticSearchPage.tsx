import {
  AlertTriangle,
  BookOpen,
  Calendar,
  ExternalLink,
  Filter,
  Search,
  Sparkles,
  Tag,
  Users,
} from 'lucide-react';
import { useEffect, useState, type FormEvent } from 'react';
import { apiClient, ApiError } from '../api/client';
import type {
  ArxivFiltersResponse,
  SemanticPaper,
  SemanticReadiness,
} from '../types/api';

const SUGGESTED_QUERIES = [
  'réseaux neuronaux et apprentissage profond',
  'large language models reasoning and alignment',
  'transformer attention mechanisms for NLP',
];

export function SemanticSearchPage() {
  const [status, setStatus] = useState<SemanticReadiness | null>(null);
  const [filters, setFilters] = useState<ArxivFiltersResponse>({ categories: [], years: [] });
  const [query, setQuery] = useState('');
  const [topK, setTopK] = useState(6);
  const [selectedCategory, setSelectedCategory] = useState<string>('');
  const [selectedYear, setSelectedYear] = useState<string>('');
  const [results, setResults] = useState<SemanticPaper[]>([]);
  const [hasSearched, setHasSearched] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    async function loadMeta() {
      try {
        const [semStatus, arxivFilters] = await Promise.all([
          apiClient.getSemanticStatus(),
          apiClient.getArxivFilters(),
        ]);
        if (!active) return;
        setStatus(semStatus);
        setFilters(arxivFilters);
      } catch (err) {
        if (!active) return;
        setError(
          err instanceof ApiError
            ? err.message
            : 'Impossible de vérifier le moteur sémantique.',
        );
      }
    }
    void loadMeta();
    return () => {
      active = false;
    };
  }, []);

  const runSearch = async (searchText: string) => {
    const trimmed = searchText.trim();
    if (!trimmed) return;
    setLoading(true);
    setError(null);
    setHasSearched(true);
    try {
      const response = await apiClient.searchSemantic({
        query: trimmed,
        top_k: topK,
        category: selectedCategory || null,
        year: selectedYear ? Number(selectedYear) : null,
      });
      setResults(response.results);
    } catch (err) {
      setResults([]);
      setError(
        err instanceof ApiError
          ? err.message
          : 'La recherche sémantique a échoué.',
      );
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault();
    void runSearch(query);
  };

  return (
    <div className="space-y-6">
      <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-medium text-emerald-700">
              <Sparkles className="h-3.5 w-3.5" /> Recherche Vectorielle pgvector (384D)
            </span>
            <h2 className="mt-2 text-lg font-semibold text-slate-900">
              Exploration sémantique des publications arXiv
            </h2>
            <p className="mt-1 text-sm text-slate-600">
              Interrogez les résumés indexés en français ou en anglais via le modèle multilingue{' '}
              <code className="rounded bg-slate-100 px-1.5 py-0.5 text-xs">
                {status?.model_name || 'paraphrase-multilingual-MiniLM-L12-v2'}
              </code>
              .
            </p>
          </div>
          {status && (
            <div className="rounded-xl border border-slate-200 bg-slate-50 px-4 py-2.5 text-xs">
              <div className="font-semibold text-slate-800">
                {status.ready ? 'Index opérationnel' : 'Index non prêt'}
              </div>
              <div className="text-slate-500">
                {status.embedding_count} vecteurs · dim {status.embedding_dimension ?? '—'}
              </div>
            </div>
          )}
        </div>

        {status && !status.ready && (
          <div className="mt-4 flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
            <div>
              Les embeddings pgvector ne sont pas encore générés dans{' '}
              <code>public.papers_semantic</code>. Exécutez{' '}
              <code>python scripts/08_generate_paper_embeddings.py</code> avant d’effectuer une recherche.
            </div>
          </div>
        )}

        <form onSubmit={handleSubmit} className="mt-5 space-y-3">
          <div className="flex flex-col gap-2 sm:flex-row">
            <div className="relative flex-1">
              <Search className="pointer-events-none absolute top-3 left-3.5 h-4 w-4 text-slate-400" />
              <input
                type="text"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Ex : architectures transformeurs pour le traitement du langage..."
                className="w-full rounded-xl border border-slate-300 bg-white py-2.5 pr-4 pl-10 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none"
              />
            </div>
            <button
              type="submit"
              disabled={!query.trim() || loading || (status !== null && !status.ready)}
              className="inline-flex items-center justify-center gap-2 rounded-xl bg-indigo-600 px-5 py-2.5 text-sm font-medium text-white shadow-xs transition hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-50"
            >
              <Search className="h-4 w-4" />
              {loading ? 'Recherche...' : 'Rechercher'}
            </button>
          </div>

          <div className="flex flex-wrap items-center gap-3 text-xs">
            <span className="inline-flex items-center gap-1 font-medium text-slate-600">
              <Filter className="h-3.5 w-3.5" /> Filtres :
            </span>
            <select
              value={selectedCategory}
              onChange={(e) => setSelectedCategory(e.target.value)}
              aria-label="Filtrer par catégorie"
              className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-slate-700"
            >
              <option value="">Toutes les catégories</option>
              {filters.categories.map((cat) => (
                <option key={cat} value={cat}>
                  {cat}
                </option>
              ))}
            </select>
            <select
              value={selectedYear}
              onChange={(e) => setSelectedYear(e.target.value)}
              aria-label="Filtrer par année"
              className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-slate-700"
            >
              <option value="">Toutes les années</option>
              {filters.years.map((yr) => (
                <option key={yr} value={String(yr)}>
                  {yr}
                </option>
              ))}
            </select>
            <select
              value={String(topK)}
              onChange={(e) => setTopK(Number(e.target.value))}
              aria-label="Nombre de résultats"
              className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-slate-700"
            >
              {[3, 6, 10, 15].map((k) => (
                <option key={k} value={String(k)}>
                  Top {k}
                </option>
              ))}
            </select>
          </div>
        </form>

        <div className="mt-4 flex flex-wrap gap-2">
          {SUGGESTED_QUERIES.map((example) => (
            <button
              key={example}
              type="button"
              onClick={() => {
                setQuery(example);
                void runSearch(example);
              }}
              className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-1 text-xs font-medium text-slate-600 hover:border-indigo-300 hover:bg-indigo-50 hover:text-indigo-700"
            >
              {example}
            </button>
          ))}
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-900">
          {error}
        </div>
      )}

      {loading ? (
        <div className="space-y-4">
          {[1, 2, 3].map((idx) => (
            <div
              key={idx}
              className="h-36 animate-pulse rounded-xl border border-slate-200 bg-white"
            />
          ))}
        </div>
      ) : hasSearched && results.length === 0 && !error ? (
        <div className="rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center text-sm text-slate-500">
          <BookOpen className="mx-auto mb-2 h-7 w-7 text-slate-400" />
          Aucune publication ne correspond à cette recherche avec les filtres sélectionnés.
        </div>
      ) : (
        <div className="space-y-4">
          {results.map((paper) => (
            <article
              key={paper.arxiv_id}
              className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs transition hover:border-slate-300"
            >
              <div className="flex flex-col justify-between gap-2 sm:flex-row sm:items-start">
                <h3 className="text-base font-semibold text-slate-900">{paper.title}</h3>
                <span className="inline-flex shrink-0 items-center rounded-full bg-emerald-50 px-3 py-1 text-xs font-semibold tabular-nums text-emerald-700">
                  Similarité : {(paper.similarity * 100).toFixed(1)}%
                </span>
              </div>

              <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1.5 text-xs text-slate-600">
                {paper.authors && (
                  <span className="inline-flex items-center gap-1">
                    <Users className="h-3.5 w-3.5 text-slate-400" />
                    <span className="max-w-md truncate">{paper.authors}</span>
                  </span>
                )}
                {paper.update_date && (
                  <span className="inline-flex items-center gap-1">
                    <Calendar className="h-3.5 w-3.5 text-slate-400" />
                    {paper.update_date}
                  </span>
                )}
                {paper.categories && (
                  <span className="inline-flex items-center gap-1">
                    <Tag className="h-3.5 w-3.5 text-slate-400" />
                    {paper.categories}
                  </span>
                )}
              </div>

              <p className="mt-3 text-sm leading-relaxed text-slate-700">{paper.abstract}</p>

              <div className="mt-4 flex flex-wrap items-center gap-3 border-t border-slate-100 pt-3 text-xs">
                <span className="font-mono text-slate-500">arXiv:{paper.arxiv_id}</span>
                {paper.arxiv_url && (
                  <a
                    href={paper.arxiv_url}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1 font-medium text-indigo-600 hover:underline"
                  >
                    Ouvrir sur arXiv <ExternalLink className="h-3.5 w-3.5" />
                  </a>
                )}
                {paper.doi && paper.doi_url && (
                  <a
                    href={paper.doi_url}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1 font-medium text-slate-600 hover:underline"
                  >
                    DOI : {paper.doi} <ExternalLink className="h-3.5 w-3.5" />
                  </a>
                )}
              </div>
            </article>
          ))}
        </div>
      )}
    </div>
  );
}
