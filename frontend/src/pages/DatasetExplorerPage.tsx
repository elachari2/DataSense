import {
  ArrowDown,
  ArrowUp,
  BarChart3,
  ChevronLeft,
  ChevronRight,
  Search,
  Table2,
} from 'lucide-react';
import { useCallback, useEffect, useState, type FormEvent } from 'react';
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
  ExplorableTableInfo,
  TableExplorationResponse,
  TableStatsResponse,
} from '../types/api';

export function DatasetExplorerPage() {
  const [tables, setTables] = useState<ExplorableTableInfo[]>([]);
  const [selectedKey, setSelectedKey] = useState<string>('');
  const [exploration, setExploration] = useState<TableExplorationResponse | null>(null);
  const [stats, setStats] = useState<TableStatsResponse | null>(null);

  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(25);
  const [searchInput, setSearchInput] = useState('');
  const [searchQuery, setSearchQuery] = useState('');
  const [filterColumn, setFilterColumn] = useState('');
  const [filterValueInput, setFilterValueInput] = useState('');
  const [filterValue, setFilterValue] = useState('');
  const [sortBy, setSortBy] = useState('');
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('asc');

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    async function loadTables() {
      try {
        const res = await apiClient.listExplorableTables();
        if (!active) return;
        setTables(res.tables);
        if (res.tables.length > 0) {
          const first = res.tables[0];
          setSelectedKey(`${first.mode}::${first.table_name}`);
        } else {
          setLoading(false);
        }
      } catch (err) {
        if (!active) return;
        setError(
          err instanceof ApiError
            ? err.message
            : 'Impossible de charger les tables explorables.',
        );
        setLoading(false);
      }
    }
    void loadTables();
    return () => {
      active = false;
    };
  }, []);

  const selectedTable = tables.find(
    (item) => `${item.mode}::${item.table_name}` === selectedKey,
  );

  const loadData = useCallback(async () => {
    if (!selectedTable) return;
    setLoading(true);
    setError(null);
    try {
      const data = await apiClient.exploreModeTable(
        selectedTable.mode,
        selectedTable.table_name,
        {
          page,
          pageSize,
          search: searchQuery || undefined,
          filterColumn: filterColumn || undefined,
          filterValue: filterValue || undefined,
          sortBy: sortBy || undefined,
          sortDir,
        },
      );
      setExploration(data);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : 'Erreur lors du chargement des données.',
      );
    } finally {
      setLoading(false);
    }
  }, [
    selectedTable,
    page,
    pageSize,
    searchQuery,
    filterColumn,
    filterValue,
    sortBy,
    sortDir,
  ]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  useEffect(() => {
    if (!selectedTable) return;
    let active = true;
    async function loadStats() {
      try {
        const res = await apiClient.getModeTableStats(
          selectedTable!.mode,
          selectedTable!.table_name,
        );
        if (active) setStats(res);
      } catch {
        if (active) setStats(null);
      }
    }
    void loadStats();
    return () => {
      active = false;
    };
  }, [selectedTable]);

  const handleSelectTable = (key: string) => {
    setSelectedKey(key);
    setPage(1);
    setSearchInput('');
    setSearchQuery('');
    setFilterColumn('');
    setFilterValueInput('');
    setFilterValue('');
    setSortBy('');
    setSortDir('asc');
  };

  const handleFilterSubmit = (event: FormEvent) => {
    event.preventDefault();
    setPage(1);
    setSearchQuery(searchInput.trim());
    setFilterValue(filterValueInput.trim());
  };

  const toggleSort = (colName: string) => {
    setPage(1);
    if (sortBy === colName) {
      setSortDir((prev) => (prev === 'asc' ? 'desc' : 'asc'));
    } else {
      setSortBy(colName);
      setSortDir('asc');
    }
  };

  return (
    <div className="space-y-6">
      <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
        <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
          <div>
            <h2 className="text-lg font-semibold text-slate-900">
              Explorateur paginé côté serveur
            </h2>
            <p className="mt-1 text-sm text-slate-600">
              Parcourez les datasets utilisateurs, les publications arXiv et les tables Olist sans charger l’intégralité des lignes dans le navigateur.
            </p>
          </div>
          <div className="min-w-64">
            <select
              value={selectedKey}
              onChange={(e) => handleSelectTable(e.target.value)}
              aria-label="Choisir une table à explorer"
              className="w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-sm text-slate-900"
            >
              {tables.map((t) => (
                <option
                  key={`${t.mode}::${t.table_name}`}
                  value={`${t.mode}::${t.table_name}`}
                >
                  {t.label}
                </option>
              ))}
            </select>
          </div>
        </div>

        <form onSubmit={handleFilterSubmit} className="mt-5 grid grid-cols-1 gap-3 md:grid-cols-12">
          <div className="relative md:col-span-4">
            <Search className="pointer-events-none absolute top-2.5 left-3 h-4 w-4 text-slate-400" />
            <input
              type="text"
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
              placeholder="Recherche globale dans la table..."
              className="w-full rounded-xl border border-slate-300 bg-white py-2 pr-3 pl-9 text-sm"
            />
          </div>
          <div className="md:col-span-3">
            <select
              value={filterColumn}
              onChange={(e) => setFilterColumn(e.target.value)}
              aria-label="Colonne à filtrer"
              className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              <option value="">Filtrer une colonne...</option>
              {(exploration?.columns || []).map((col) => (
                <option key={col.name} value={col.name}>
                  {col.name}
                </option>
              ))}
            </select>
          </div>
          <div className="md:col-span-3">
            <input
              type="text"
              value={filterValueInput}
              onChange={(e) => setFilterValueInput(e.target.value)}
              disabled={!filterColumn}
              placeholder="Valeur du filtre..."
              className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm disabled:bg-slate-100"
            />
          </div>
          <div className="md:col-span-2">
            <button
              type="submit"
              className="w-full rounded-xl bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700"
            >
              Appliquer
            </button>
          </div>
        </form>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-900">
          {error}
        </div>
      )}

      {exploration && (
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-3 text-xs text-slate-600">
            <div className="flex items-center gap-2">
              <Table2 className="h-4 w-4 text-indigo-600" />
              <span className="font-mono font-medium text-slate-900">
                {exploration.schema_name}.{exploration.table_name}
              </span>
              <span>
                · {exploration.filtered_rows} ligne(s) filtrée(s) sur {exploration.total_rows}
              </span>
            </div>
            <div className="flex items-center gap-2">
              <label htmlFor="page-size-select">Lignes/page :</label>
              <select
                id="page-size-select"
                value={String(pageSize)}
                onChange={(e) => {
                  setPage(1);
                  setPageSize(Number(e.target.value));
                }}
                className="rounded-lg border border-slate-200 px-2 py-1"
              >
                {[10, 25, 50, 100].map((size) => (
                  <option key={size} value={String(size)}>
                    {size}
                  </option>
                ))}
              </select>
            </div>
          </div>

          {loading ? (
            <div className="h-56 animate-pulse rounded-xl bg-slate-100" />
          ) : exploration.rows.length === 0 ? (
            <div className="rounded-xl border border-dashed border-slate-200 p-8 text-center text-sm text-slate-500">
              Aucune ligne ne correspond aux critères de recherche.
            </div>
          ) : (
            <div className="overflow-x-auto rounded-xl border border-slate-200">
              <table className="min-w-full divide-y divide-slate-200 text-xs">
                <thead className="bg-slate-50 text-left font-semibold text-slate-600">
                  <tr>
                    {exploration.columns.map((col) => (
                      <th key={col.name} className="px-3 py-2.5">
                        <button
                          type="button"
                          onClick={() => toggleSort(col.name)}
                          className="inline-flex items-center gap-1 hover:text-indigo-700"
                        >
                          <span>{col.name}</span>
                          {sortBy === col.name &&
                            (sortDir === 'asc' ? (
                              <ArrowUp className="h-3 w-3" />
                            ) : (
                              <ArrowDown className="h-3 w-3" />
                            ))}
                        </button>
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 bg-white">
                  {exploration.rows.map((row, idx) => (
                    <tr key={idx}>
                      {exploration.columns.map((col) => {
                        const raw = row[col.name];
                        const display =
                          raw === null || raw === undefined
                            ? 'NULL'
                            : typeof raw === 'object'
                              ? JSON.stringify(raw)
                              : String(raw);
                        return (
                          <td
                            key={col.name}
                            title={display}
                            className="max-w-xs truncate px-3 py-2 text-slate-700"
                          >
                            {display}
                          </td>
                        );
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          <div className="mt-4 flex items-center justify-between text-xs text-slate-600">
            <span>
              Page {exploration.page} sur {exploration.total_pages}
            </span>
            <div className="flex gap-2">
              <button
                type="button"
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-3 py-1.5 font-medium hover:bg-slate-50 disabled:opacity-40"
              >
                <ChevronLeft className="h-3.5 w-3.5" /> Précédent
              </button>
              <button
                type="button"
                disabled={page >= exploration.total_pages}
                onClick={() => setPage((p) => Math.min(exploration.total_pages, p + 1))}
                className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-3 py-1.5 font-medium hover:bg-slate-50 disabled:opacity-40"
              >
                Suivant <ChevronRight className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>
        </div>
      )}

      {stats && (
        <div className="space-y-6 rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
          <div className="flex items-center justify-between">
            <div>
              <h3 className="text-base font-semibold text-slate-900">
                Statistiques descriptives des colonnes
              </h3>
              <p className="text-xs text-slate-500">
                Calculées directement dans PostgreSQL ({stats.total_rows} lignes · {stats.column_count} colonnes)
              </p>
            </div>
            <BarChart3 className="h-5 w-5 text-indigo-600" />
          </div>

          <div className="overflow-x-auto rounded-xl border border-slate-200">
            <table className="min-w-full divide-y divide-slate-200 text-xs">
              <thead className="bg-slate-50 text-left font-semibold text-slate-600">
                <tr>
                  <th className="px-3 py-2.5">Colonne</th>
                  <th className="px-3 py-2.5">Type PostgreSQL</th>
                  <th className="px-3 py-2.5">Non nulles</th>
                  <th className="px-3 py-2.5">Manquantes</th>
                  <th className="px-3 py-2.5">Distinctes</th>
                  <th className="px-3 py-2.5">Min / Max / Moyenne</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 bg-white">
                {stats.columns.map((col) => (
                  <tr key={col.name}>
                    <td className="px-3 py-2 font-medium text-slate-900">{col.name}</td>
                    <td className="px-3 py-2 font-mono text-slate-600">{col.type}</td>
                    <td className="px-3 py-2 tabular-nums">{col.non_null_count}</td>
                    <td className="px-3 py-2 tabular-nums">{col.missing_count}</td>
                    <td className="px-3 py-2 tabular-nums">{col.distinct_count}</td>
                    <td className="px-3 py-2 tabular-nums text-slate-600">
                      {col.numeric
                        ? `${col.min ?? '—'} / ${col.max ?? '—'} / moy=${col.mean ?? '—'}`
                        : '—'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {stats.categorical_charts.length > 0 && (
            <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
              {stats.categorical_charts.map((chart) => (
                <div key={chart.column} className="rounded-xl border border-slate-200 p-4">
                  <div className="mb-2 text-xs font-semibold text-slate-800">
                    Distribution · {chart.column}
                  </div>
                  <div className="h-56 w-full">
                    <ResponsiveContainer width="100%" height="100%" minWidth={1} minHeight={180}>
                      <BarChart data={chart.items}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                        <XAxis dataKey="label" tick={{ fontSize: 11 }} />
                        <YAxis tick={{ fontSize: 11 }} />
                        <Tooltip />
                        <Bar dataKey="count" name="Occurrences" fill="#4f46e5" radius={[4, 4, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
