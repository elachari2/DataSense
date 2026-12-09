import {
  AlertTriangle,
  CheckCircle2,
  Database,
  Eye,
  FileSpreadsheet,
  UploadCloud,
} from 'lucide-react';
import { useCallback, useEffect, useState, type ChangeEvent } from 'react';
import { apiClient, ApiError } from '../api/client';
import type {
  DatasetMetadata,
  DatasetProfile,
  PageId,
} from '../types/api';

interface DataManagementPageProps {
  onDatasetChanged: () => void;
  onNavigate: (page: PageId) => void;
  notify: (type: 'success' | 'error' | 'info', text: string) => void;
}

export function DataManagementPage({
  onDatasetChanged,
  onNavigate,
  notify,
}: DataManagementPageProps) {
  const [datasets, setDatasets] = useState<DatasetMetadata[]>([]);
  const [activeDataset, setActiveDataset] = useState<DatasetMetadata | null>(null);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [profilePreview, setProfilePreview] = useState<{
    filename: string;
    profile: DatasetProfile;
  } | null>(null);
  const [loadingList, setLoadingList] = useState(true);
  const [busyAction, setBusyAction] = useState<'profile' | 'import' | string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadDatasets = useCallback(async () => {
    setLoadingList(true);
    try {
      const response = await apiClient.listDatasets();
      setDatasets(response.datasets);
      setActiveDataset(response.active_dataset);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : 'Impossible de charger la liste des datasets.',
      );
    } finally {
      setLoadingList(false);
    }
  }, []);

  useEffect(() => {
    void loadDatasets();
  }, [loadDatasets]);

  const handleFileChange = (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0] ?? null;
    setSelectedFile(file);
    setError(null);
  };

  const handleProfileOnly = async () => {
    if (!selectedFile) return;
    setBusyAction('profile');
    setError(null);
    try {
      const result = await apiClient.profileDataset(selectedFile);
      setProfilePreview(result);
      notify('info', `Profilage terminé pour ${result.filename}.`);
    } catch (err) {
      const msg = err instanceof ApiError ? err.message : 'Erreur lors du profilage.';
      setError(msg);
      notify('error', msg);
    } finally {
      setBusyAction(null);
    }
  };

  const handleImport = async () => {
    if (!selectedFile) return;
    setBusyAction('import');
    setError(null);
    try {
      const result = await apiClient.importDataset(selectedFile);
      setProfilePreview({
        filename: result.dataset.original_filename,
        profile: result.profile,
      });
      notify(
        'success',
        `Dataset ${result.dataset.original_filename} importé dans PostgreSQL et défini comme actif.`,
      );
      await loadDatasets();
      onDatasetChanged();
    } catch (err) {
      const msg = err instanceof ApiError ? err.message : "Erreur lors de l'importation.";
      setError(msg);
      notify('error', msg);
    } finally {
      setBusyAction(null);
    }
  };

  const handleSelectActive = async (datasetId: string) => {
    setBusyAction(datasetId);
    setError(null);
    try {
      const updated = await apiClient.selectDataset(datasetId);
      notify('success', `${updated.original_filename} est maintenant le dataset actif.`);
      await loadDatasets();
      onDatasetChanged();
    } catch (err) {
      const msg = err instanceof ApiError ? err.message : 'Impossible de sélectionner ce dataset.';
      setError(msg);
      notify('error', msg);
    } finally {
      setBusyAction(null);
    }
  };

  return (
    <div className="space-y-6">
      <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
        <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
          <div>
            <h2 className="text-lg font-semibold text-slate-900">
              Importer et profiler un dataset (CSV ou JSON)
            </h2>
            <p className="mt-1 text-sm text-slate-600">
              Chaque dataset est validé, profilé et stocké dans une table isolée du schéma PostgreSQL{' '}
              <code className="rounded bg-slate-100 px-1.5 py-0.5 text-xs">user_datasets</code>.
            </p>
          </div>
          {activeDataset && (
            <div className="inline-flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs font-medium text-emerald-800">
              <CheckCircle2 className="h-4 w-4 text-emerald-600" />
              Actif : {activeDataset.original_filename}
            </div>
          )}
        </div>

        <div className="mt-5 flex flex-col gap-4 rounded-xl border-2 border-dashed border-slate-200 bg-slate-50/70 p-5 sm:flex-row sm:items-center sm:justify-between">
          <label className="flex cursor-pointer items-center gap-3">
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-indigo-50 text-indigo-600">
              <UploadCloud className="h-5 w-5" />
            </div>
            <div>
              <div className="text-sm font-medium text-slate-900">
                {selectedFile ? selectedFile.name : 'Choisir un fichier .csv ou .json'}
              </div>
              <div className="text-xs text-slate-500">
                {selectedFile
                  ? `${Math.max(1, Math.round(selectedFile.size / 1024))} Ko sélectionnés`
                  : 'Encodage UTF-8 recommandé · Détection automatique des erreurs de format'}
              </div>
            </div>
            <input
              type="file"
              accept=".csv,.json"
              onChange={handleFileChange}
              className="sr-only"
              aria-label="Sélectionner un fichier CSV ou JSON"
            />
          </label>

          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={!selectedFile || busyAction !== null}
              onClick={() => void handleProfileOnly()}
              className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 transition hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50"
            >
              <Eye className="h-4 w-4" />
              {busyAction === 'profile' ? 'Profilage...' : 'Profiler sans importer'}
            </button>
            <button
              type="button"
              disabled={!selectedFile || busyAction !== null}
              onClick={() => void handleImport()}
              className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white shadow-xs transition hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-50"
            >
              <Database className="h-4 w-4" />
              {busyAction === 'import' ? 'Importation...' : 'Importer dans PostgreSQL'}
            </button>
          </div>
        </div>

        {error && (
          <div className="mt-4 flex items-start gap-2 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-900">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
            <span>{error}</span>
          </div>
        )}
      </div>

      {profilePreview && (
        <div className="space-y-5 rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="text-base font-semibold text-slate-900">
                Profil statistique · {profilePreview.filename}
              </h3>
              <p className="text-xs text-slate-500">
                Analyse des colonnes, types, valeurs manquantes et doublons
              </p>
            </div>
            <div className="flex gap-3 text-xs">
              <span className="rounded-lg bg-slate-100 px-3 py-1.5 font-medium text-slate-800">
                {profilePreview.profile.row_count} lignes
              </span>
              <span className="rounded-lg bg-slate-100 px-3 py-1.5 font-medium text-slate-800">
                {profilePreview.profile.column_count} colonnes
              </span>
              <span className="rounded-lg bg-amber-50 px-3 py-1.5 font-medium text-amber-800">
                {profilePreview.profile.duplicate_rows} doublon(s)
              </span>
            </div>
          </div>

          {profilePreview.profile.recommendations.length > 0 && (
            <div className="rounded-xl border border-amber-200 bg-amber-50/70 p-4">
              <div className="text-xs font-semibold uppercase tracking-wide text-amber-800">
                Recommandations qualité
              </div>
              <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-amber-950">
                {profilePreview.profile.recommendations.map((rec, idx) => (
                  <li key={idx}>{rec}</li>
                ))}
              </ul>
            </div>
          )}

          <div className="overflow-x-auto rounded-xl border border-slate-200">
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead className="bg-slate-50 text-left text-xs font-semibold uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-3">Colonne</th>
                  <th className="px-4 py-3">Type</th>
                  <th className="px-4 py-3">Valeurs uniques</th>
                  <th className="px-4 py-3">Manquantes</th>
                  <th className="px-4 py-3">Exemples</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 bg-white">
                {profilePreview.profile.columns.map((col) => (
                  <tr key={col.name}>
                    <td className="px-4 py-2.5 font-medium text-slate-900">{col.name}</td>
                    <td className="px-4 py-2.5 font-mono text-xs text-slate-600">{col.dtype}</td>
                    <td className="px-4 py-2.5 tabular-nums text-slate-700">{col.unique_count}</td>
                    <td className="px-4 py-2.5 tabular-nums text-slate-700">
                      {col.missing_count} ({col.missing_percentage}%)
                    </td>
                    <td className="px-4 py-2.5 text-xs text-slate-500">
                      {col.sample_values.map((val) => JSON.stringify(val)).join(', ') || '—'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {profilePreview.profile.preview.length > 0 && (
            <div>
              <h4 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
                Aperçu des premières lignes
              </h4>
              <div className="overflow-x-auto rounded-xl border border-slate-200">
                <table className="min-w-full divide-y divide-slate-200 text-xs">
                  <thead className="bg-slate-50 text-left font-semibold text-slate-600">
                    <tr>
                      {Object.keys(profilePreview.profile.preview[0]).map((key) => (
                        <th key={key} className="px-3 py-2">
                          {key}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 bg-white">
                    {profilePreview.profile.preview.map((row, idx) => (
                      <tr key={idx}>
                        {Object.values(row).map((val, cIdx) => (
                          <td key={cIdx} className="max-w-xs truncate px-3 py-2 text-slate-700">
                            {val === null || val === undefined ? 'NULL' : String(val)}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      )}

      <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
        <div className="mb-4 flex items-center justify-between">
          <div>
            <h3 className="text-base font-semibold text-slate-900">
              Datasets utilisateurs enregistrés dans PostgreSQL
            </h3>
            <p className="text-xs text-slate-500">
              Sélectionnez le dataset actif utilisé par l’Assistant IA et l’Explorateur.
            </p>
          </div>
          <FileSpreadsheet className="h-5 w-5 text-slate-400" />
        </div>

        {loadingList ? (
          <div className="h-32 animate-pulse rounded-xl bg-slate-100" />
        ) : datasets.length === 0 ? (
          <div className="rounded-xl border border-dashed border-slate-200 p-8 text-center text-sm text-slate-500">
            Aucun dataset utilisateur n’a encore été importé dans PostgreSQL.
          </div>
        ) : (
          <div className="overflow-x-auto rounded-xl border border-slate-200">
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead className="bg-slate-50 text-left text-xs font-semibold uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-3">Fichier</th>
                  <th className="px-4 py-3">Table PostgreSQL</th>
                  <th className="px-4 py-3">Lignes</th>
                  <th className="px-4 py-3">Colonnes</th>
                  <th className="px-4 py-3">Statut</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 bg-white">
                {datasets.map((ds) => (
                  <tr key={ds.dataset_id}>
                    <td className="px-4 py-3 font-medium text-slate-900">
                      {ds.original_filename}
                    </td>
                    <td className="px-4 py-3 font-mono text-xs text-slate-600">
                      {ds.schema_name}.{ds.table_name}
                    </td>
                    <td className="px-4 py-3 tabular-nums text-slate-700">{ds.row_count}</td>
                    <td className="px-4 py-3 tabular-nums text-slate-700">{ds.column_count}</td>
                    <td className="px-4 py-3">
                      {ds.is_active ? (
                        <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-medium text-emerald-700">
                          Actif
                        </span>
                      ) : (
                        <span className="inline-flex rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-600">
                          Disponible
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <div className="flex justify-end gap-2">
                        {!ds.is_active && (
                          <button
                            type="button"
                            disabled={busyAction !== null}
                            onClick={() => void handleSelectActive(ds.dataset_id)}
                            className="rounded-lg border border-indigo-200 bg-indigo-50 px-3 py-1.5 text-xs font-medium text-indigo-700 transition hover:bg-indigo-100 disabled:opacity-50"
                          >
                            {busyAction === ds.dataset_id ? 'Activation...' : 'Activer'}
                          </button>
                        )}
                        <button
                          type="button"
                          onClick={() => onNavigate('explorer')}
                          className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 transition hover:bg-slate-50"
                        >
                          Explorer
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
