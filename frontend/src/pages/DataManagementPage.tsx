import {
  Check,
  Edit3,
  Eye,
  FolderOpen,
  Lock,
  Search,
  Trash2,
  Upload,
} from 'lucide-react';
import { useCallback, useEffect, useState, type ChangeEvent } from 'react';
import { apiClient, ApiError } from '../api/client';
import type { ToastMessage } from '../components/ToastBanner';
import type {
  DatasetMetadata,
  PageId,
  TableExplorationResponse,
} from '../types/api';

interface DataManagementPageProps {
  onDatasetChanged: () => void;
  onNavigate: (page: PageId) => void;
  notify: (type: ToastMessage['type'], text: string) => void;
}

export function DataManagementPage({
  onDatasetChanged,
  onNavigate,
  notify,
}: DataManagementPageProps) {
  const [datasets, setDatasets] = useState<DatasetMetadata[]>([]);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [renamingId, setRenamingId] = useState<string | null>(null);
  const [renameValue, setRenameValue] = useState('');
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);

  // Clean paginated data preview state
  const [previewDataset, setPreviewDataset] = useState<DatasetMetadata | null>(null);
  const [previewData, setPreviewData] = useState<TableExplorationResponse | null>(null);
  const [previewPage, setPreviewPage] = useState(1);
  const [previewSearch, setPreviewSearch] = useState('');

  const loadDatasets = useCallback(async () => {
    setLoading(true);
    try {
      const res = await apiClient.listDatasets();
      setDatasets(res.datasets);
    } catch (err) {
      notify(
        'error',
        err instanceof ApiError ? err.message : 'Impossible de charger vos fichiers.',
      );
    } finally {
      setLoading(false);
    }
  }, [notify]);

  useEffect(() => {
    void loadDatasets();
  }, [loadDatasets]);

  const loadPreview = useCallback(
    async (ds: DatasetMetadata, pageNum: number, searchTerm: string) => {
      try {
        const res = await apiClient.exploreUserDataset(ds.dataset_id, {
          page: pageNum,
          pageSize: 15,
          search: searchTerm || undefined,
        });
        setPreviewDataset(ds);
        setPreviewData(res);
        setPreviewPage(pageNum);
      } catch (err) {
        notify(
          'error',
          err instanceof ApiError ? err.message : "Impossible d'afficher l'aperçu.",
        );
      }
    },
    [notify],
  );

  const handleFileUpload = async (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!file) return;
    setUploading(true);
    try {
      const res = await apiClient.importDataset(file);
      notify(
        'success',
        `« ${res.dataset.display_name || res.dataset.original_filename} » importé avec succès.`,
      );
      onDatasetChanged();
      await loadDatasets();
    } catch (err) {
      notify(
        'error',
        err instanceof ApiError ? err.message : "L'importation a échoué.",
      );
    } finally {
      setUploading(false);
      event.target.value = '';
    }
  };

  const handleActivate = async (datasetId: string) => {
    try {
      await apiClient.selectDataset(datasetId);
      notify('success', 'Jeu de données activé.');
      onDatasetChanged();
      await loadDatasets();
    } catch (err) {
      notify(
        'error',
        err instanceof ApiError ? err.message : 'Impossible de sélectionner ce fichier.',
      );
    }
  };

  const handleRenameSubmit = async (datasetId: string) => {
    if (!renameValue.trim()) return;
    try {
      await apiClient.renameDataset(datasetId, renameValue.trim());
      setRenamingId(null);
      notify('success', 'Nom mis à jour.');
      onDatasetChanged();
      await loadDatasets();
    } catch (err) {
      notify(
        'error',
        err instanceof ApiError ? err.message : 'Impossible de renommer ce fichier.',
      );
    }
  };

  const handleDelete = async (datasetId: string) => {
    try {
      await apiClient.deleteDataset(datasetId);
      setConfirmDeleteId(null);
      if (previewDataset?.dataset_id === datasetId) {
        setPreviewDataset(null);
        setPreviewData(null);
      }
      notify('success', 'Jeu de données supprimé.');
      onDatasetChanged();
      await loadDatasets();
    } catch (err) {
      notify(
        'error',
        err instanceof ApiError ? err.message : 'Impossible de supprimer ce fichier.',
      );
    }
  };

  return (
    <div className="space-y-6">
      {/* Upload Bar */}
      <section className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
        <div>
          <h2 className="text-lg font-semibold text-slate-900">
            Mes jeux de données importés
          </h2>
          <p className="mt-1 text-sm text-slate-500">
            Importez vos fichiers CSV ou JSON, renommez-les ou consultez leur contenu.
          </p>
        </div>

        <label className="inline-flex cursor-pointer items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-medium text-white shadow-xs hover:bg-indigo-700">
          <Upload className="h-4 w-4" />
          <span>{uploading ? 'Importation...' : 'Importer CSV / JSON'}</span>
          <input
            type="file"
            accept=".csv,.json"
            onChange={(e) => void handleFileUpload(e)}
            className="hidden"
          />
        </label>
      </section>

      {/* Dataset List */}
      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
        {loading ? (
          <p className="py-6 text-center text-sm text-slate-500">Chargement...</p>
        ) : datasets.length === 0 ? (
          <div className="py-8 text-center">
            <FolderOpen className="mx-auto h-10 w-10 text-slate-300" />
            <p className="mt-2 text-sm text-slate-600">
              Aucun jeu de données personnel pour le moment.
            </p>
          </div>
        ) : (
          <div className="space-y-3">
            {datasets.map((ds) => {
              const title = ds.display_name || ds.original_filename;
              return (
                <div
                  key={ds.dataset_id}
                  className="flex flex-col gap-3 rounded-xl border border-slate-200 p-4 sm:flex-row sm:items-center sm:justify-between"
                >
                  <div className="min-w-0 flex-1">
                    {renamingId === ds.dataset_id ? (
                      <div className="flex items-center gap-2">
                        <input
                          type="text"
                          value={renameValue}
                          onChange={(e) => setRenameValue(e.target.value)}
                          className="rounded-lg border border-slate-300 px-3 py-1 text-sm focus:border-indigo-500 focus:outline-none"
                        />
                        <button
                          type="button"
                          onClick={() => void handleRenameSubmit(ds.dataset_id)}
                          className="rounded-lg bg-indigo-600 px-3 py-1 text-xs font-medium text-white"
                        >
                          Valider
                        </button>
                        <button
                          type="button"
                          onClick={() => setRenamingId(null)}
                          className="rounded-lg border border-slate-200 px-3 py-1 text-xs text-slate-600"
                        >
                          Annuler
                        </button>
                      </div>
                    ) : (
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="text-sm font-semibold text-slate-900">{title}</span>
                        {ds.is_active && (
                          <span className="whitespace-nowrap rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-medium text-emerald-700">
                            Actif
                          </span>
                        )}
                        <span className="inline-flex items-center gap-1 whitespace-nowrap rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-medium text-slate-600">
                          <Lock className="h-3 w-3" />
                          {ds.owner_id ? 'Privé · Votre compte' : 'Espace local'}
                        </span>
                      </div>
                    )}
                    <div className="mt-1 text-xs text-slate-500">
                      {ds.original_filename} · {ds.row_count.toLocaleString('fr-FR')} lignes ·{' '}
                      {ds.column_count} colonnes
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    {!ds.is_active && (
                      <button
                        type="button"
                        onClick={() => void handleActivate(ds.dataset_id)}
                        className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                      >
                        <Check className="h-3.5 w-3.5" />
                        Activer
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={() => {
                        void handleActivate(ds.dataset_id).then(() => onNavigate('overview'));
                      }}
                      className="rounded-lg bg-indigo-50 px-3 py-1.5 text-xs font-medium text-indigo-700 hover:bg-indigo-100"
                    >
                      Compréhension
                    </button>
                    <button
                      type="button"
                      onClick={() => void loadPreview(ds, 1, '')}
                      className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                    >
                      <Eye className="h-3.5 w-3.5" />
                      Voir les lignes
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        setRenamingId(ds.dataset_id);
                        setRenameValue(title);
                      }}
                      className="rounded-lg border border-slate-200 p-1.5 text-slate-500 hover:bg-slate-50"
                      aria-label={`Renommer ${title}`}
                    >
                      <Edit3 className="h-3.5 w-3.5" />
                    </button>
                    <button
                      type="button"
                      onClick={() => setConfirmDeleteId(ds.dataset_id)}
                      className="rounded-lg border border-rose-200 p-1.5 text-rose-600 hover:bg-rose-50"
                      aria-label={`Supprimer ${title}`}
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </section>

      {/* Paginated Preview */}
      {previewDataset && previewData && (
        <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h3 className="text-base font-semibold text-slate-900">
                Contenu de « {previewDataset.display_name || previewDataset.original_filename} »
              </h3>
              <p className="text-xs text-slate-500">
                Page {previewData.page} sur {previewData.total_pages} ·{' '}
                {previewData.filtered_rows.toLocaleString('fr-FR')} ligne(s)
              </p>
            </div>
            <div className="flex items-center gap-2">
              <div className="relative">
                <Search className="pointer-events-none absolute top-1/2 left-3 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
                <input
                  type="text"
                  value={previewSearch}
                  onChange={(e) => setPreviewSearch(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter') {
                      void loadPreview(previewDataset, 1, previewSearch);
                    }
                  }}
                  placeholder="Rechercher dans les lignes..."
                  className="rounded-xl border border-slate-200 py-1.5 pr-3 pl-8 text-xs focus:border-indigo-500 focus:outline-none"
                />
              </div>
              <button
                type="button"
                onClick={() => void loadPreview(previewDataset, 1, previewSearch)}
                className="rounded-xl bg-slate-900 px-3 py-1.5 text-xs font-medium text-white"
              >
                Filtrer
              </button>
            </div>
          </div>

          <div className="mt-4 overflow-x-auto rounded-xl border border-slate-200">
            <table className="min-w-full divide-y divide-slate-200 text-xs">
              <thead className="bg-slate-50 text-left text-slate-600">
                <tr>
                  {previewData.columns.map((c) => (
                    <th key={c.name} className="px-3.5 py-2.5 font-semibold">
                      {c.name}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 text-slate-800">
                {previewData.rows.map((row, idx) => (
                  <tr key={idx} className="hover:bg-slate-50">
                    {previewData.columns.map((c) => (
                      <td key={c.name} className="max-w-xs truncate px-3.5 py-2">
                        {row[c.name] === null || row[c.name] === undefined
                          ? '—'
                          : String(row[c.name])}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="mt-3 flex items-center justify-end gap-2 text-xs">
            <button
              type="button"
              disabled={previewPage <= 1}
              onClick={() => void loadPreview(previewDataset, previewPage - 1, previewSearch)}
              className="rounded-lg border border-slate-200 px-3 py-1.5 disabled:opacity-40"
            >
              Précédent
            </button>
            <button
              type="button"
              disabled={previewPage >= previewData.total_pages}
              onClick={() => void loadPreview(previewDataset, previewPage + 1, previewSearch)}
              className="rounded-lg border border-slate-200 px-3 py-1.5 disabled:opacity-40"
            >
              Suivant
            </button>
          </div>
        </section>
      )}

      {/* Confirm Delete Modal */}
      {confirmDeleteId && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="w-full max-w-sm rounded-2xl border border-slate-200 bg-white p-6 shadow-xl">
            <h3 className="text-base font-semibold text-slate-900">
              Supprimer ce jeu de données ?
            </h3>
            <p className="mt-2 text-xs text-slate-600">
              Ce fichier et son historique d&apos;analyse seront définitivement retirés de votre
              espace. Cette action ne concerne que votre fichier personnel.
            </p>
            <div className="mt-5 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setConfirmDeleteId(null)}
                className="rounded-xl border border-slate-200 px-4 py-2 text-xs font-medium text-slate-700"
              >
                Annuler
              </button>
              <button
                type="button"
                onClick={() => void handleDelete(confirmDeleteId)}
                className="rounded-xl bg-rose-600 px-4 py-2 text-xs font-medium text-white hover:bg-rose-700"
              >
                Supprimer
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
