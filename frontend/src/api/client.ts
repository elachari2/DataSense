import type {
  ArxivFiltersResponse,
  ArxivSummaryResponse,
  AssistantAskResponse,
  AssistantModesResponse,
  DashboardSummaryResponse,
  DatasetImportResponse,
  DatasetListResponse,
  DatasetMetadata,
  DatasetMode,
  DatasetProfileResponse,
  ExplorableTablesResponse,
  HealthResponse,
  SemanticReadiness,
  SemanticSearchResponse,
  SystemStatusResponse,
  TableExplorationResponse,
  TableStatsResponse,
} from '../types/api';

export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
  }
}

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '');

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: {
      ...(init?.body instanceof FormData ? {} : { 'Content-Type': 'application/json' }),
      ...(init?.headers || {}),
    },
  });

  if (!response.ok) {
    let detail = `Erreur HTTP ${response.status}`;
    try {
      const payload = (await response.json()) as { detail?: string };
      if (payload?.detail) {
        detail = payload.detail;
      }
    } catch {
      // Ignore non-JSON error body
    }
    throw new ApiError(detail, response.status);
  }

  return (await response.json()) as T;
}

export const apiClient = {
  getHealth: () => requestJson<HealthResponse>('/api/health'),

  getDashboard: () => requestJson<DashboardSummaryResponse>('/api/dashboard'),

  getSystemStatus: () => requestJson<SystemStatusResponse>('/api/system/status'),

  listDatasets: () => requestJson<DatasetListResponse>('/api/datasets'),

  profileDataset: (file: File) => {
    const body = new FormData();
    body.append('file', file);
    return requestJson<DatasetProfileResponse>('/api/datasets/profile', {
      method: 'POST',
      body,
    });
  },

  importDataset: (file: File) => {
    const body = new FormData();
    body.append('file', file);
    return requestJson<DatasetImportResponse>('/api/datasets/import', {
      method: 'POST',
      body,
    });
  },

  selectDataset: (datasetId: string) =>
    requestJson<DatasetMetadata>(`/api/datasets/${encodeURIComponent(datasetId)}/select`, {
      method: 'POST',
    }),

  listExplorableTables: () =>
    requestJson<ExplorableTablesResponse>('/api/explore/tables'),

  exploreModeTable: (
    mode: DatasetMode,
    tableName: string,
    params: {
      page?: number;
      pageSize?: number;
      search?: string;
      filterColumn?: string;
      filterValue?: string;
      sortBy?: string;
      sortDir?: 'asc' | 'desc';
    },
  ) => {
    const query = new URLSearchParams();
    if (params.page) query.set('page', String(params.page));
    if (params.pageSize) query.set('page_size', String(params.pageSize));
    if (params.search) query.set('search', params.search);
    if (params.filterColumn) query.set('filter_column', params.filterColumn);
    if (params.filterValue) query.set('filter_value', params.filterValue);
    if (params.sortBy) query.set('sort_by', params.sortBy);
    if (params.sortDir) query.set('sort_dir', params.sortDir);
    return requestJson<TableExplorationResponse>(
      `/api/explore/${encodeURIComponent(mode)}/${encodeURIComponent(tableName)}?${query.toString()}`,
    );
  },

  getModeTableStats: (mode: DatasetMode, tableName: string) =>
    requestJson<TableStatsResponse>(
      `/api/explore/${encodeURIComponent(mode)}/${encodeURIComponent(tableName)}/stats`,
    ),

  getAssistantModes: () =>
    requestJson<AssistantModesResponse>('/api/assistant/modes'),

  askAssistant: (payload: {
    question: string;
    mode?: DatasetMode;
    dataset_id?: string;
    execute?: boolean;
  }) =>
    requestJson<AssistantAskResponse>('/api/assistant/ask', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  getSemanticStatus: () =>
    requestJson<SemanticReadiness>('/api/semantic/status'),

  searchSemantic: (payload: {
    query: string;
    top_k?: number;
    category?: string | null;
    year?: number | null;
  }) =>
    requestJson<SemanticSearchResponse>('/api/semantic/search', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  getArxivFilters: () =>
    requestJson<ArxivFiltersResponse>('/api/arxiv/filters'),

  getArxivSummary: () =>
    requestJson<ArxivSummaryResponse>('/api/arxiv/summary'),
};
