import {
  AlertTriangle,
  CheckCircle2,
  Edit3,
  HelpCircle,
  MessageSquareText,
  Sparkles,
} from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import { apiClient, ApiError } from '../api/client';
import type { ToastMessage } from '../components/ToastBanner';
import type { DatasetMetadata, PageId, UnderstandingProfile } from '../types/api';

const ROLE_LABELS: Record<string, string> = {
  numeric: 'Nombre',
  categorical: 'Catégorie',
  temporal: 'Date',
  text: 'Texte libre',
  identifier: 'Identifiant',
  boolean: 'Oui / Non',
  empty: 'Vide',
};

interface DatasetOverviewPageProps {
  onNavigate: (page: PageId) => void;
  onAskSuggested: (question: string) => void;
  notify: (type: ToastMessage['type'], text: string) => void;
}

export function DatasetOverviewPage({
  onNavigate,
  onAskSuggested,
  notify,
}: DatasetOverviewPageProps) {
  const [dataset, setDataset] = useState<DatasetMetadata | null>(null);
  const [profile, setProfile] = useState<UnderstandingProfile | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [savingColumn, setSavingColumn] = useState<string | null>(null);
  const [editingCol, setEditingCol] = useState<string | null>(null);
  const [draftDescription, setDraftDescription] = useState('');

  const loadActiveOverview = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const listRes = await apiClient.listDatasets();
      const active =
        listRes.active_dataset || listRes.datasets.find((d) => d.is_active) || listRes.datasets[0] || null;
      if (!active) {
        setDataset(null);
        setProfile(null);
        return;
      }
      setDataset(active);
      const res = await apiClient.getDatasetProfile(active.dataset_id);
      setProfile(res.profile);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Impossible de charger l'aperçu du jeu de données.",
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadActiveOverview();
  }, [loadActiveOverview]);

  const handleConfirmAmbiguity = async (
    column: string,
    meaning: string | undefined,
    ambiguityId: string,
  ) => {
    if (!dataset) return;
    setSavingColumn(column);
    try {
      const res = await apiClient.confirmDatasetColumn(dataset.dataset_id, {
        column,
        meaning,
        ambiguity_id: ambiguityId,
      });
      setProfile(res.profile);
      notify('success', 'Merci ! Votre précision a bien été enregistrée pour les prochaines analyses.');
    } catch (err) {
      notify(
        'error',
        err instanceof ApiError ? err.message : "Impossible d'enregistrer votre choix.",
      );
    } finally {
      setSavingColumn(null);
    }
  };

  const handleSaveDescription = async (column: string) => {
    if (!dataset) return;
    setSavingColumn(column);
    try {
      const res = await apiClient.confirmDatasetColumn(dataset.dataset_id, {
        column,
        description: draftDescription,
      });
      setProfile(res.profile);
      setEditingCol(null);
      notify('success', `Description de « ${column} » mise à jour.`);
    } catch (err) {
      notify(
        'error',
        err instanceof ApiError ? err.message : "Impossible d'enregistrer la description.",
      );
    } finally {
      setSavingColumn(null);
    }
  };

  if (loading) {
    return (
      <div className="rounded-2xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-600">
        Analyse automatique de votre jeu de données en cours...
      </div>
    );
  }

  if (error) {
    return (
      <div className="rounded-2xl border border-rose-200 bg-rose-50 p-6 text-sm text-rose-900">
        {error}
      </div>
    );
  }

  if (!dataset || !profile) {
    return (
      <div className="rounded-2xl border border-slate-200 bg-white p-8 text-center">
        <h2 className="text-lg font-semibold text-slate-900">
          Aucun jeu de données actif
        </h2>
        <p className="mt-2 text-sm text-slate-600">
          Importez votre premier fichier CSV ou JSON pour découvrir son résumé et vos questions suggérées.
        </p>
        <button
          type="button"
          onClick={() => onNavigate('home')}
          className="mt-4 rounded-xl bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700"
        >
          Importer un fichier
        </button>
      </div>
    );
  }

  const openAmbiguities = profile.ambiguities.filter((a) => !a.resolved);

  return (
    <div className="space-y-6">
      {/* Header Summary */}
      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="space-y-2">
            <div className="flex flex-wrap items-center gap-2">
              <span className="inline-flex items-center gap-1 rounded-full bg-indigo-50 px-2.5 py-0.5 text-xs font-medium text-indigo-700">
                <Sparkles className="h-3 w-3" />
                {profile.domain.label}
              </span>
              <span
                className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-medium ${
                  profile.quality.score >= 85
                    ? 'bg-emerald-50 text-emerald-700'
                    : profile.quality.score >= 65
                      ? 'bg-amber-50 text-amber-700'
                      : 'bg-rose-50 text-rose-700'
                }`}
              >
                Qualité : {profile.quality.label} ({profile.quality.score}/100)
              </span>
            </div>
            <h2 className="text-xl font-bold text-slate-900">
              {profile.dataset_name}
            </h2>
            <p className="text-sm text-slate-600">{profile.description}</p>
          </div>

          <button
            type="button"
            onClick={() => onNavigate('assistant')}
            className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-medium text-white hover:bg-indigo-700"
          >
            <MessageSquareText className="h-4 w-4" />
            Poser une question
          </button>
        </div>

        <div className="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-4">
          <div className="rounded-xl bg-slate-50 p-3.5">
            <div className="text-xs text-slate-500">Enregistrements</div>
            <div className="mt-1 text-lg font-bold text-slate-900">
              {profile.row_count.toLocaleString('fr-FR')}
            </div>
          </div>
          <div className="rounded-xl bg-slate-50 p-3.5">
            <div className="text-xs text-slate-500">Colonnes</div>
            <div className="mt-1 text-lg font-bold text-slate-900">
              {profile.column_count}
            </div>
          </div>
          <div className="rounded-xl bg-slate-50 p-3.5">
            <div className="text-xs text-slate-500">Doublons</div>
            <div className="mt-1 text-lg font-bold text-slate-900">
              {profile.quality.duplicate_rows}
            </div>
          </div>
          <div className="rounded-xl bg-slate-50 p-3.5">
            <div className="text-xs text-slate-500">Valeurs manquantes</div>
            <div className="mt-1 text-lg font-bold text-slate-900">
              {profile.quality.avg_missing_pct} %
            </div>
          </div>
        </div>
      </section>

      {/* Ambiguities / User Confirmation */}
      {openAmbiguities.length > 0 && (
        <section className="rounded-2xl border border-amber-200 bg-amber-50/70 p-6">
          <div className="flex items-center gap-2 text-amber-900">
            <HelpCircle className="h-5 w-5 text-amber-600" />
            <h3 className="text-base font-semibold">
              Une précision rapide pour éviter toute erreur d&apos;interprétation
            </h3>
          </div>
          <div className="mt-4 space-y-4">
            {openAmbiguities.map((amb) => (
              <div
                key={amb.id}
                className="rounded-xl border border-amber-200 bg-white p-4"
              >
                <p className="text-sm font-medium text-slate-900">{amb.question}</p>
                <div className="mt-3 flex flex-wrap gap-2">
                  {amb.options
                    .filter((opt) => opt.value !== '__none__')
                    .map((opt) => {
                      const targetCol =
                        amb.kind === 'primary_measure' || amb.kind === 'primary_date'
                          ? opt.value
                          : amb.columns[0];
                      const targetMeaning =
                        amb.kind === 'primary_measure'
                          ? 'revenue'
                          : amb.kind === 'column_meaning'
                            ? opt.value
                            : undefined;
                      return (
                        <button
                          key={opt.value}
                          type="button"
                          disabled={savingColumn === targetCol}
                          onClick={() =>
                            void handleConfirmAmbiguity(targetCol, targetMeaning, amb.id)
                          }
                          className="rounded-lg border border-indigo-200 bg-indigo-50 px-3 py-1.5 text-xs font-medium text-indigo-800 hover:bg-indigo-100 disabled:opacity-50"
                        >
                          {opt.label}
                        </button>
                      );
                    })}
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Suggested Questions */}
      {profile.suggested_questions.length > 0 && (
        <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
          <h3 className="text-base font-semibold text-slate-900">
            Questions suggérées à partir de vos données
          </h3>
          <div className="mt-3 grid grid-cols-1 gap-2.5 sm:grid-cols-2">
            {profile.suggested_questions.map((question) => (
              <button
                key={question}
                type="button"
                onClick={() => onAskSuggested(question)}
                className="flex items-center justify-between rounded-xl border border-slate-200 px-4 py-3 text-left text-sm text-slate-800 transition-colors hover:border-indigo-300 hover:bg-indigo-50/40"
              >
                <span>{question}</span>
                <MessageSquareText className="h-4 w-4 shrink-0 text-indigo-500" />
              </button>
            ))}
          </div>
        </section>
      )}

      {/* Quality & Anomalies */}
      {profile.anomalies.length > 0 && (
        <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
          <h3 className="text-base font-semibold text-slate-900">
            Points d&apos;attention détectés
          </h3>
          <ul className="mt-3 space-y-2">
            {profile.anomalies.map((item, idx) => (
              <li
                key={idx}
                className="flex items-start gap-2.5 rounded-xl bg-slate-50 px-3.5 py-2.5 text-sm text-slate-700"
              >
                <AlertTriangle
                  className={`mt-0.5 h-4 w-4 shrink-0 ${
                    item.severity === 'warning' ? 'text-amber-500' : 'text-indigo-500'
                  }`}
                />
                <span>{item.message}</span>
              </li>
            ))}
          </ul>
        </section>
      )}

      {/* Columns Understanding */}
      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
        <h3 className="text-base font-semibold text-slate-900">
          Compréhension des colonnes
        </h3>
        <p className="mt-1 text-xs text-slate-500">
          Vous pouvez ajuster la description d&apos;une colonne pour améliorer la précision de l&apos;assistant.
        </p>

        <div className="mt-4 grid grid-cols-1 gap-3 md:grid-cols-2">
          {profile.columns.map((col) => (
            <div
              key={col.name}
              className="rounded-xl border border-slate-200 p-4"
            >
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="text-sm font-semibold text-slate-900">
                      {col.label}
                    </span>
                    <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-700">
                      {ROLE_LABELS[col.role] || col.role}
                    </span>
                    {col.confirmed && (
                      <CheckCircle2
                        className="h-4 w-4 text-emerald-600"
                        aria-label="Confirmé"
                      />
                    )}
                  </div>
                  <div className="mt-0.5 text-xs text-slate-500">
                    Nom d&apos;origine : {col.name} · {col.unique_count} valeur(s) unique(s)
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => {
                    setEditingCol(col.name);
                    setDraftDescription(col.user_description || '');
                  }}
                  className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
                  title="Préciser cette colonne"
                >
                  <Edit3 className="h-4 w-4" />
                </button>
              </div>

              {col.user_description && editingCol !== col.name && (
                <p className="mt-2 rounded-lg bg-indigo-50/60 px-2.5 py-1.5 text-xs text-indigo-900">
                  {col.user_description}
                </p>
              )}

              {editingCol === col.name && (
                <div className="mt-3 space-y-2">
                  <input
                    type="text"
                    value={draftDescription}
                    onChange={(e) => setDraftDescription(e.target.value)}
                    placeholder="Décrivez ce que représente cette colonne..."
                    className="w-full rounded-lg border border-slate-200 px-3 py-1.5 text-xs focus:border-indigo-500 focus:outline-none"
                  />
                  <div className="flex gap-2">
                    <button
                      type="button"
                      disabled={savingColumn === col.name}
                      onClick={() => void handleSaveDescription(col.name)}
                      className="rounded-lg bg-indigo-600 px-3 py-1 text-xs font-medium text-white hover:bg-indigo-700"
                    >
                      Enregistrer
                    </button>
                    <button
                      type="button"
                      onClick={() => setEditingCol(null)}
                      className="rounded-lg border border-slate-200 px-3 py-1 text-xs font-medium text-slate-600 hover:bg-slate-50"
                    >
                      Annuler
                    </button>
                  </div>
                </div>
              )}
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
