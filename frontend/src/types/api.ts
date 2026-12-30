export type DatasetMode = 'arxiv' | 'olist' | 'user';

export type PageId =
  | 'home'
  | 'overview'
  | 'assistant'
  | 'datasets'
  | 'demos'
  | 'admin';

export interface UserInfo {
  user_id: string;
  email: string;
  display_name: string;
  role: 'user' | 'admin' | string;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user: UserInfo;
}

export interface PrivacyStatus {
  local_only: boolean;
  active_provider_local: boolean;
  mode_label: string;
  mode_description: string;
}

export interface HealthResponse {
  status: 'ok' | 'degraded';
  version: string;
  database_connected: boolean;
  pgvector_enabled: boolean;
}

export interface SemanticReadiness {
  ready: boolean;
  table_exists: boolean;
  has_embeddings: boolean;
  embedding_dimension: number | null;
  embedding_count: number;
  model_name: string;
}

export interface DatasetMetadata {
  dataset_id: string;
  original_filename: string;
  display_name?: string | null;
  table_name: string;
  schema_name: string;
  row_count: number;
  column_count: number;
  imported_at: string | null;
  owner_id?: string | null;
  is_active: boolean;
}

export interface ColumnUnderstanding {
  name: string;
  label: string;
  role: 'numeric' | 'categorical' | 'text' | 'temporal' | 'identifier' | 'boolean' | 'empty' | string;
  dtype: string;
  meaning: string | null;
  meaning_label: string | null;
  confidence: number;
  generic_meaning: boolean;
  confirmed: boolean;
  user_description: string | null;
  sensitive: boolean;
  missing_count: number;
  missing_pct: number;
  unique_count: number;
  unique_ratio: number;
  stats: Record<string, unknown>;
  top_values: { value: string; count: number }[];
}

export interface AmbiguityOption {
  value: string;
  label: string;
}

export interface AmbiguityItem {
  id: string;
  kind: 'column_meaning' | 'primary_measure' | 'primary_date' | string;
  columns: string[];
  question: string;
  options: AmbiguityOption[];
  resolved: boolean;
}

export interface AnomalyItem {
  severity: 'info' | 'warning' | string;
  kind: string;
  column: string | null;
  message: string;
}

export interface UnderstandingProfile {
  version: number;
  dataset_name: string;
  description: string;
  domain: {
    key: string;
    label: string;
    confidence: number;
    alternatives: { key: string; label: string }[];
  };
  row_count: number;
  column_count: number;
  sampled: boolean;
  columns: ColumnUnderstanding[];
  relationships: { type: string; columns: string[]; description: string }[];
  metrics: { column: string; label: string; meaning: string | null }[];
  quality: {
    score: number;
    label: string;
    duplicate_rows: number;
    avg_missing_pct: number;
    empty_columns: number;
  };
  anomalies: AnomalyItem[];
  ambiguities: AmbiguityItem[];
  suggested_questions: string[];
  generated_at: string;
}

export interface DatasetUnderstandingResponse {
  dataset: DatasetMetadata;
  profile: UnderstandingProfile;
}

export interface SystemStatusResponse {
  app_name: string;
  version: string;
  api_status: 'online';
  database_connected: boolean;
  database_name: string;
  postgres_version: string | null;
  pgvector_enabled: boolean;
  llm_provider: string;
  llm_configured: boolean;
  llm_primary_model: string;
  llm_fallback_models: string[];
  llm_fallback_enabled: boolean;
  semantic_search: SemanticReadiness;
  arxiv_paper_count: number;
  olist_available: boolean;
  olist_order_count: number;
  user_dataset_count: number;
  active_user_dataset: DatasetMetadata | null;
}

export interface ActivityItem {
  kind: 'user_dataset' | 'arxiv_sample';
  title: string;
  detail: string;
  timestamp: string | null;
}

export interface DashboardSummaryResponse {
  database_connected: boolean;
  pgvector_enabled: boolean;
  user_dataset_count: number;
  active_user_dataset: DatasetMetadata | null;
  arxiv_paper_count: number;
  semantic_search: SemanticReadiness;
  olist_available: boolean;
  olist_order_count: number;
  olist_customer_count: number;
  available_modes: DatasetMode[];
  recent_activity: ActivityItem[];
}

export interface ColumnProfile {
  name: string;
  index: number;
  dtype: string;
  missing_count: number;
  missing_percentage: number;
  unique_count: number;
  is_empty: boolean;
  sample_values: unknown[];
}

export interface DatasetProfile {
  row_count: number;
  column_count: number;
  duplicate_rows: number;
  columns: ColumnProfile[];
  preview: Record<string, unknown>[];
  recommendations: string[];
}

export interface DatasetProfileResponse {
  filename: string;
  profile: DatasetProfile;
}

export interface DatasetImportResponse {
  dataset: DatasetMetadata;
  profile: DatasetProfile;
  understanding_profile?: UnderstandingProfile | null;
}

export interface DatasetListResponse {
  datasets: DatasetMetadata[];
  active_dataset: DatasetMetadata | null;
}

export interface TableColumnMeta {
  name: string;
  type: string;
  nullable: boolean;
  numeric: boolean;
}

export interface TableExplorationResponse {
  schema_name: string;
  table_name: string;
  total_rows: number;
  filtered_rows: number;
  page: number;
  page_size: number;
  total_pages: number;
  columns: TableColumnMeta[];
  rows: Record<string, unknown>[];
}

export interface VisualizationKPI {
  column: string;
  label: string;
  value: unknown;
}

export interface VisualizationSpec {
  type: 'none' | 'kpi' | 'bar' | 'grouped_bar' | 'line' | 'donut' | 'scatter' | 'table';
  title: string | null;
  description: string | null;
  x_column: string | null;
  y_columns: string[];
  kpis: VisualizationKPI[];
  data: Record<string, unknown>[];
  data_columns: string[];
  column_labels: Record<string, string>;
}

export interface VerifiedNumbers {
  columns: string[];
  rows: Record<string, unknown>[];
  row_count: number;
}

export interface TextualEvidenceItem {
  entity: string | null;
  entity_label: string | null;
  excerpt: string;
  relevance: number | null;
  metadata: Record<string, unknown>;
}

export interface ClarificationOption {
  ambiguity_id: string;
  column: string;
  label: string;
  meaning: string;
}

export interface AnalyzeResponse {
  conversation_id: string | null;
  status: string;
  analysis_type: string;
  answer: string;
  verified_numbers: VerifiedNumbers | null;
  textual_evidence: TextualEvidenceItem[];
  interpretation: string | null;
  visualization: VisualizationSpec | null;
  clarification_options: ClarificationOption[];
  follow_up_questions: string[];
  dataset_name: string;
  notice: string | null;
  duration_seconds: number;
  sql?: string | null;
  error_code?: string | null;
}

export interface ConversationSummary {
  conversation_id: string;
  owner_id: string | null;
  dataset_scope: string;
  title: string;
  message_count: number;
  created_at: string | null;
  updated_at: string | null;
}

export interface ConversationMessage {
  message_id: number;
  conversation_id: string;
  role: 'user' | 'assistant';
  content: string;
  payload: Record<string, unknown>;
  created_at: string | null;
}

export interface ConversationDetail {
  conversation_id: string;
  owner_id: string | null;
  dataset_scope: string;
  title: string;
  created_at: string | null;
  updated_at: string | null;
  messages: ConversationMessage[];
}

export interface SemanticPaper {
  arxiv_id: string;
  title: string;
  abstract: string;
  similarity: number;
  authors?: string | null;
  categories?: string | null;
  update_date?: string | null;
  doi?: string | null;
  arxiv_url?: string | null;
  doi_url?: string | null;
}

export interface SemanticSearchResponse {
  query: string;
  total: number;
  category: string | null;
  year: number | null;
  results: SemanticPaper[];
}

export interface ArxivFiltersResponse {
  categories: string[];
  years: number[];
}

export interface ArxivSummaryResponse {
  total_papers: number;
  embedded_papers: number;
  doi_papers: number;
  earliest_update: string | null;
  latest_update: string | null;
  yearly_counts: { year: number; count: number }[];
  top_categories: { category: string; count: number }[];
  manifest: Record<string, unknown> | null;
}
