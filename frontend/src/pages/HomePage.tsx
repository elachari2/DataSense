import {
  ArrowRight,
  Compass,
  FileSpreadsheet,
  FolderOpen,
  MessageSquareText,
  Sparkles,
  Upload,
} from 'lucide-react';
import { useCallback, useEffect, useRef, useState, type ChangeEvent, type DragEvent } from 'react';
import { apiClient, ApiError } from '../api/client';
import type { ToastMessage } from '../components/ToastBanner';
import type { DatasetMetadata, PageId } from '../types/api';

interface HomePageProps {
  onNavigate: (page: PageId) => void;
  onDatasetChanged: () => void;
  notify: (type: ToastMessage['type'], text: string) => void;
}

export function HomePage({ onNavigate, onDatasetChanged, notify }: HomePageProps) {
  const [datasets, setDatasets] = useState<DatasetMetadata[]>([]);
  const [activeDataset, setActiveDataset] = useState<DatasetMetadata | null>(null);
  const [uploading, setUploading] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const loadData = useCallback(async () => {
    try {
      const res = await apiClient.listDatasets();
      setDatasets(res.datasets);
      setActiveDataset(res.active_dataset);
    } catch {
      // Keep UI graceful if API is starting up
    }
  }, []);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const handleUpload = async (file: File) => {
    setUploading(true);
    setError(null);
    try {
      const res = await apiClient.importDataset(file);
      notify(
        'success',
        `« ${res.dataset.display_name || res.dataset.original_filename} » est prêt à être analysé.`,
      );
      onDatasetChanged();
      await loadData();
      onNavigate('overview');
    } catch (err) {
      const msg =
        err instanceof ApiError
          ? err.message
          : "Impossible d'importer ce fichier. Vérifiez qu'il est bien au format CSV ou JSON.";
      setError(msg);
      notify('error', msg);
    } finally {
      setUploading(false);
    }
  };

  const onFileChange = (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (file) {
      void handleUpload(file);
      event.target.value = '';
    }
  };

  const onDrop = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    setDragging(false);
    const file = event.dataTransfer.files?.[0];
    if (file) {
      void handleUpload(file);
    }
  };

  const handleSelectAndOpen = async (ds: DatasetMetadata, target: PageId) => {
    try {
      await apiClient.selectDataset(ds.dataset_id);
      onDatasetChanged();
      onNavigate(target);
    } catch (err) {
      notify(
        'error',
        err instanceof ApiError ? err.message : 'Impossible de sélectionner ce jeu de données.',
      );
    }
  };

  return (
    <div className="space-y-8">
      {/* Hero & Upload CTA */}
      <section className="rounded-3xl border border-slate-200 bg-white p-6 shadow-xs sm:p-8">
        <div className="grid grid-cols-1 gap-8 lg:grid-cols-12 lg:items-center">
          <div className="space-y-4 lg:col-span-7">
            <span className="inline-flex items-center gap-1.5 rounded-full bg-indigo-50 px-3 py-1 text-xs font-medium text-indigo-700">
              <Sparkles className="h-3.5 w-3.5" />
              Analyse conversationnelle sans compétences techniques
            </span>
            <h2 className="text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">
              Importez vos données, posez vos questions naturellement.
            </h2>
            <p className="text-sm leading-relaxed text-slate-600 sm:text-base">
              DataSense analyse automatiquement la structure de votre fichier, détecte les
              indicateurs importants et répond à vos questions en français ou en anglais avec
              des chiffres vérifiés et des graphiques clairs.
            </p>

            {activeDataset && (
              <div className="flex flex-wrap items-center gap-3 pt-2">
                <button
                  type="button"
                  onClick={() => onNavigate('assistant')}
                  className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-medium text-white shadow-xs hover:bg-indigo-700"
                >
                  <MessageSquareText className="h-4 w-4" />
                  Discuter avec « {activeDataset.display_name || activeDataset.original_filename} »
                </button>
                <button
                  type="button"
                  onClick={() => onNavigate('overview')}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
                >
                  Voir l&apos;aperçu
                  <ArrowRight className="h-4 w-4" />
                </button>
              </div>
            )}
          </div>

          <div className="lg:col-span-5">
            <div
              onDragOver={(e) => {
                e.preventDefault();
                setDragging(true);
              }}
              onDragLeave={() => setDragging(false)}
              onDrop={onDrop}
              onClick={() => fileInputRef.current?.click()}
              role="button"
              tabIndex={0}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                  fileInputRef.current?.click();
                }
              }}
              className={`flex cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed p-6 text-center transition-colors ${
                dragging
                  ? 'border-indigo-500 bg-indigo-50/70'
                  : 'border-slate-300 bg-slate-50/70 hover:border-indigo-400 hover:bg-indigo-50/30'
              }`}
            >
              <input
                ref={fileInputRef}
                type="file"
                accept=".csv,.json"
                onChange={onFileChange}
                className="hidden"
                aria-label="Importer un fichier CSV ou JSON"
              />
              <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-indigo-600 text-white shadow-xs">
                <Upload className="h-5 w-5" />
              </div>
              <div className="mt-3 text-sm font-semibold text-slate-900">
                {uploading ? 'Analyse en cours...' : 'Importer votre fichier CSV ou JSON'}
              </div>
              <p className="mt-1 text-xs text-slate-500">
                Glissez-déposez un fichier ici ou cliquez pour le choisir
              </p>
            </div>
            {error && (
              <div className="mt-3 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs text-rose-800">
                {error}
              </div>
            )}
          </div>
        </div>
      </section>

      {/* 3 Simple Steps */}
      <section className="grid grid-cols-1 gap-4 md:grid-cols-3">
        {[
          {
            step: '1',
            title: 'Importez votre fichier',
            desc: 'Déposez vos ventes, avis clients, dépenses ou catalogue au format CSV ou JSON.',
            icon: FileSpreadsheet,
          },
          {
            step: '2',
            title: 'Vérifiez la compréhension',
            desc: 'DataSense résume vos colonnes, la qualité des données et vous demande confirmation si un terme est ambigu.',
            icon: Sparkles,
          },
          {
            step: '3',
            title: 'Obtenez des réponses fiables',
            desc: 'Posez vos questions en langage courant et explorez graphiques, tableaux et commentaires associés.',
            icon: MessageSquareText,
          },
        ].map((item) => {
          const Icon = item.icon;
          return (
            <div
              key={item.step}
              className="rounded-2xl border border-slate-200 bg-white p-5 shadow-2xs"
            >
              <div className="flex items-center gap-3">
                <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-slate-900 text-xs font-bold text-white">
                  {item.step}
                </span>
                <Icon className="h-4 w-4 text-indigo-600" />
                <h3 className="text-sm font-semibold text-slate-900">{item.title}</h3>
              </div>
              <p className="mt-2.5 text-xs leading-relaxed text-slate-600">{item.desc}</p>
            </div>
          );
        })}
      </section>

      {/* Recent Personal Datasets */}
      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="text-base font-semibold text-slate-900">
              Vos jeux de données récents
            </h3>
            <p className="text-xs text-slate-500">
              Sélectionnez un fichier pour consulter son aperçu ou démarrer une conversation.
            </p>
          </div>
          <button
            type="button"
            onClick={() => onNavigate('datasets')}
            className="inline-flex items-center gap-1.5 text-xs font-medium text-indigo-600 hover:text-indigo-700"
          >
            <FolderOpen className="h-3.5 w-3.5" />
            Tout gérer
          </button>
        </div>

        {datasets.length === 0 ? (
          <div className="mt-4 rounded-xl border border-dashed border-slate-200 bg-slate-50 p-6 text-center text-sm text-slate-600">
            Vous n&apos;avez pas encore importé de fichier personnel. Déposez un CSV ou JSON ci-dessus pour commencer.
          </div>
        ) : (
          <div className="mt-4 grid grid-cols-1 gap-3 md:grid-cols-2">
            {datasets.slice(0, 4).map((ds) => (
              <div
                key={ds.dataset_id}
                className="flex items-center justify-between gap-3 rounded-xl border border-slate-200 p-4 hover:border-indigo-200 hover:bg-slate-50/50"
              >
                <div className="min-w-0">
                  <div className="flex items-center gap-2">
                    <span className="truncate text-sm font-semibold text-slate-900">
                      {ds.display_name || ds.original_filename}
                    </span>
                    {ds.is_active && (
                      <span className="rounded-full bg-emerald-50 px-2 py-0.5 text-[10px] font-medium text-emerald-700">
                        Actif
                      </span>
                    )}
                  </div>
                  <div className="mt-1 text-xs text-slate-500">
                    {ds.row_count.toLocaleString('fr-FR')} lignes · {ds.column_count} colonnes
                  </div>
                </div>
                <div className="flex shrink-0 items-center gap-2">
                  <button
                    type="button"
                    onClick={() => void handleSelectAndOpen(ds, 'overview')}
                    className="rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
                  >
                    Aperçu
                  </button>
                  <button
                    type="button"
                    onClick={() => void handleSelectAndOpen(ds, 'assistant')}
                    className="rounded-lg bg-indigo-600 px-2.5 py-1.5 text-xs font-medium text-white hover:bg-indigo-700"
                  >
                    Analyser
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* Subtle Optional Demo Space CTA */}
      <section className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-slate-200 bg-slate-900 px-6 py-5 text-white">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-white/10">
            <Compass className="h-5 w-5 text-indigo-300" />
          </div>
          <div>
            <div className="text-sm font-semibold">
              Vous souhaitez tester avant d&apos;importer vos fichiers ?
            </div>
            <p className="text-xs text-slate-300">
              Des exemples de démonstration (e-commerce et publications scientifiques) sont disponibles en option.
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={() => onNavigate('demos')}
          className="inline-flex items-center gap-1.5 rounded-xl bg-white px-4 py-2 text-xs font-semibold text-slate-900 hover:bg-slate-100"
        >
          Voir les exemples
          <ArrowRight className="h-3.5 w-3.5" />
        </button>
      </section>
    </div>
  );
}
