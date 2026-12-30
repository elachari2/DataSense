import type {
  AnalyzeResponse,
  ArxivFiltersResponse,
  ArxivSummaryResponse,
  AuthResponse,
  ConversationDetail,
  ConversationSummary,
  DashboardSummaryResponse,
  DatasetImportResponse,
  DatasetListResponse,
  DatasetMetadata,
  DatasetProfileResponse,
  DatasetUnderstandingResponse,
  HealthResponse,
  PrivacyStatus,
  SemanticReadiness,
  SemanticSearchResponse,
  SystemStatusResponse,
  TableExplorationResponse,
  UnderstandingProfile,
  UserInfo,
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
const TOKEN_STORAGE_KEY = 'datasense_token';

export function getStoredToken(): string | null {
  try {
    return window.localStorage.getItem(TOKEN_STORAGE_KEY);
  } catch {
    return null;
  }
}

export function setStoredToken(token: string | null): void {
  try {
    if (token) {
      window.localStorage.setItem(TOKEN_STORAGE_KEY, token);
    } else {
      window.localStorage.removeItem(TOKEN_STORAGE_KEY);
    }
  } catch {
    // Ignore storage unavailability in restricted contexts
  }
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const token = getStoredToken();
  const authHeader: Record<string, string> = token
    ? { Authorization: `Bearer ${token}` }
    : {};

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: {
      ...(init?.body instanceof FormData ? {} : { 'Content-Type': 'application/json' }),
      ...authHeader,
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

  getPrivacyStatus: () => requestJson<PrivacyStatus>('/api/system/privacy'),

  getAdminSystemStatus: () =>
    requestJson<SystemStatusResponse>('/api/admin/system/status'),

  getDashboard: () => requestJson<DashboardSummaryResponse>('/api/dashboard'),

  register: (payload: { email: string; password: string; display_name: string }) =>
    requestJson<AuthResponse>('/api/auth/register', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  login: (payload: { email: string; password: string }) =>
    requestJson<AuthResponse>('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  getMe: () => requestJson<UserInfo>('/api/auth/me'),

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
    requestJson<DatasetMetadata>(
      `/api/datasets/${encodeURIComponent(datasetId)}/select`,
      { method: 'POST' },
    ),

  renameDataset: (datasetId: string, displayName: string) =>
    requestJson<DatasetMetadata>(
      `/api/datasets/${encodeURIComponent(datasetId)}`,
      {
        method: 'PATCH',
        body: JSON.stringify({ display_name: displayName }),
      },
    ),

  deleteDataset: (datasetId: string) =>
    requestJson<{ deleted: boolean; dataset_id: string }>(
      `/api/datasets/${encodeURIComponent(datasetId)}`,
      { method: 'DELETE' },
    ),

  getDatasetProfile: (datasetId: string, rebuild = false) =>
    requestJson<DatasetUnderstandingResponse>(
      `/api/datasets/${encodeURIComponent(datasetId)}/profile${rebuild ? '?rebuild=true' : ''}`,
    ),

  confirmDatasetColumn: (
    datasetId: string,
    payload: {
      column: string;
      meaning?: string;
      description?: string;
      ambiguity_id?: string;
    },
  ) =>
    requestJson<{ profile: UnderstandingProfile }>(
      `/api/datasets/${encodeURIComponent(datasetId)}/confirm`,
      {
        method: 'POST',
        body: JSON.stringify(payload),
      },
    ),

  exploreUserDataset: (
    datasetId: string,
    params: {
      page?: number;
      pageSize?: number;
      search?: string;
    },
  ) => {
    const query = new URLSearchParams();
    if (params.page) query.set('page', String(params.page));
    if (params.pageSize) query.set('page_size', String(params.pageSize));
    if (params.search) query.set('search', params.search);
    return requestJson<TableExplorationResponse>(
      `/api/datasets/${encodeURIComponent(datasetId)}/explore?${query.toString()}`,
    );
  },

  analyze: (payload: {
    question: string;
    dataset_id?: string | null;
    demo_mode?: 'olist' | 'arxiv' | null;
    conversation_id?: string | null;
  }) =>
    requestJson<AnalyzeResponse>('/api/analyze', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  listConversations: (datasetScope?: string) => {
    const query = datasetScope ? `?dataset_scope=${encodeURIComponent(datasetScope)}` : '';
    return requestJson<ConversationSummary[]>(`/api/conversations${query}`);
  },

  getConversation: (conversationId: string) =>
    requestJson<ConversationDetail>(
      `/api/conversations/${encodeURIComponent(conversationId)}`,
    ),

  deleteConversation: (conversationId: string) =>
    requestJson<{ deleted: boolean }>(
      `/api/conversations/${encodeURIComponent(conversationId)}`,
      { method: 'DELETE' },
    ),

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
