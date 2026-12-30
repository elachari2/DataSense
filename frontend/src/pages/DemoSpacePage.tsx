import { ArrowRight, BookOpen, ExternalLink, Search, ShoppingBag } from 'lucide-react';
import { useState, type FormEvent } from 'react';
import { apiClient, ApiError } from '../api/client';
import type { SemanticPaper } from '../types/api';

interface DemoSpacePageProps {
  onLaunchDemoAssistant: (demoMode: 'olist' | 'arxiv', initialQuestion?: string) => void;
}

export function DemoSpacePage({ onLaunchDemoAssistant }: DemoSpacePageProps) {
  const [query, setQuery] = useState('');
  const [searching, setSearching] = useState(false);
  const [papers, setPapers] = useState<SemanticPaper[]>([]);
  const [searchError, setSearchError] = useState<string | null>(null);

  const handlePaperSearch = async (event: FormEvent) => {
    event.preventDefault();
    if (!query.trim()) return;
    setSearching(true);
    setSearchError(null);
    try {
      const res = await apiClient.searchSemantic({ query: query.trim(), top_k: 5 });
      setPapers(res.results);
    } catch (err) {
      setSearchError(
        err instanceof ApiError ? err.message : 'Recherche momentanément indisponible.',
      );
    } finally {
      setSearching(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
        <span className="inline-flex rounded-full bg-slate-100 px-3 py-0.5 text-xs font-medium text-slate-700">
          Environnements optionnels
        </span>
        <h2 className="mt-2 text-lg font-bold text-slate-900">
          Espace de démonstration et de validation
        </h2>
        <p className="mt-1 text-sm text-slate-600">
          Ces jeux de données prêts à l&apos;emploi permettent d&apos;explorer les capacités d&apos;analyse
          chiffrée, de recherche thématique et de croisement hybride sans importer de fichier.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Olist Demo */}
        <section className="flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
          <div>
            <div className="flex items-center gap-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-amber-50 text-amber-600">
                <ShoppingBag className="h-5 w-5" />
              </div>
              <div>
                <h3 className="text-base font-semibold text-slate-900">
                  E-commerce — Exemple Olist
                </h3>
                <p className="text-xs text-slate-500">
                  Commandes, produits, paiements et avis clients réels
                </p>
              </div>
            </div>

            <div className="mt-4 space-y-2">
              {[
                'Combien de commandes ont été enregistrées au total ?',
                'Trouve les commentaires clients exprimant une insatisfaction sur la livraison.',
                'Quels produits génèrent le plus de chiffre d’affaires mais ont aussi des avis négatifs ?',
              ].map((q) => (
                <button
                  key={q}
                  type="button"
                  onClick={() => onLaunchDemoAssistant('olist', q)}
                  className="flex w-full items-center justify-between rounded-xl border border-slate-200 px-3.5 py-2.5 text-left text-xs text-slate-700 hover:border-indigo-300 hover:bg-indigo-50/40"
                >
                  <span>{q}</span>
                  <ArrowRight className="h-3.5 w-3.5 shrink-0 text-indigo-500" />
                </button>
              ))}
            </div>
          </div>

          <button
            type="button"
            onClick={() => onLaunchDemoAssistant('olist')}
            className="mt-5 inline-flex items-center justify-center gap-2 rounded-xl bg-slate-900 px-4 py-2.5 text-xs font-medium text-white hover:bg-slate-800"
          >
            Ouvrir la démo E-commerce
            <ArrowRight className="h-3.5 w-3.5" />
          </button>
        </section>

        {/* arXiv Demo */}
        <section className="flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
          <div>
            <div className="flex items-center gap-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-50 text-indigo-600">
                <BookOpen className="h-5 w-5" />
              </div>
              <div>
                <h3 className="text-base font-semibold text-slate-900">
                  Publications scientifiques — Exemple arXiv
                </h3>
                <p className="text-xs text-slate-500">
                  Tendances annuelles, catégories et résumés scientifiques
                </p>
              </div>
            </div>

            <div className="mt-4 space-y-2">
              {[
                'Combien de publications sont indexées par année ?',
                'Quelles sont les 5 catégories les plus représentées ?',
                'Trouve les publications sur les modèles de langage et l’attention.',
              ].map((q) => (
                <button
                  key={q}
                  type="button"
                  onClick={() => onLaunchDemoAssistant('arxiv', q)}
                  className="flex w-full items-center justify-between rounded-xl border border-slate-200 px-3.5 py-2.5 text-left text-xs text-slate-700 hover:border-indigo-300 hover:bg-indigo-50/40"
                >
                  <span>{q}</span>
                  <ArrowRight className="h-3.5 w-3.5 shrink-0 text-indigo-500" />
                </button>
              ))}
            </div>
          </div>

          <button
            type="button"
            onClick={() => onLaunchDemoAssistant('arxiv')}
            className="mt-5 inline-flex items-center justify-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-xs font-medium text-white hover:bg-indigo-700"
          >
            Ouvrir la démo Publications
            <ArrowRight className="h-3.5 w-3.5" />
          </button>
        </section>
      </div>

      {/* Quick Paper Search inside Demo Space */}
      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
        <h3 className="text-base font-semibold text-slate-900">
          Recherche rapide dans les publications scientifiques (démo)
        </h3>
        <form onSubmit={(e) => void handlePaperSearch(e)} className="mt-3 flex gap-2">
          <div className="relative flex-1">
            <Search className="pointer-events-none absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Ex. réseaux neuronaux, vision par ordinateur, climat..."
              className="w-full rounded-xl border border-slate-200 py-2.5 pr-4 pl-10 text-sm focus:border-indigo-500 focus:outline-none"
            />
          </div>
          <button
            type="submit"
            disabled={searching}
            className="rounded-xl bg-slate-900 px-4 py-2.5 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50"
          >
            {searching ? 'Recherche...' : 'Rechercher'}
          </button>
        </form>

        {searchError && (
          <div className="mt-3 rounded-xl border border-rose-200 bg-rose-50 px-4 py-2.5 text-xs text-rose-800">
            {searchError}
          </div>
        )}

        {papers.length > 0 && (
          <div className="mt-4 space-y-3">
            {papers.map((paper) => (
              <div key={paper.arxiv_id} className="rounded-xl border border-slate-200 p-4">
                <div className="flex items-start justify-between gap-2">
                  <h4 className="text-sm font-semibold text-slate-900">{paper.title}</h4>
                  <span className="shrink-0 rounded-full bg-indigo-50 px-2.5 py-0.5 text-xs font-medium text-indigo-700">
                    {Math.round(paper.similarity * 100)} % pertinent
                  </span>
                </div>
                <p className="mt-1.5 line-clamp-3 text-xs leading-relaxed text-slate-600">
                  {paper.abstract}
                </p>
                {paper.arxiv_url && (
                  <a
                    href={paper.arxiv_url}
                    target="_blank"
                    rel="noreferrer"
                    className="mt-2 inline-flex items-center gap-1 text-xs font-medium text-indigo-600 hover:text-indigo-700"
                  >
                    Consulter la publication
                    <ExternalLink className="h-3 w-3" />
                  </a>
                )}
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
