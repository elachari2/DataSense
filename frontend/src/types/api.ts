export type DatasetMode = 'arxiv' | 'olist' | 'user';

export type PageId =
  | 'dashboard'
  | 'datasets'
  | 'assistant'
  | 'semantic'
  | 'explorer'
  | 'status';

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
  table_name: string;
  schema_name: string;
  row_count: number;
  column_count: number;
  imported_at: string | null;
  is_active: boolean;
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

export interface ColumnStat {
  name: string;
  type: string;
  numeric: boolean;
  non_null_count: number;
  missing_count: number;
  distinct_count: number;
  min: unknown;
  max: unknown;
  mean: number | null;
}

export interface CategoricalChart {
  column: string;
  items: { label: string; count: number }[];
}

export interface TableStatsResponse {
  schema_name: string;
  table_name: string;
  total_rows: number;
  column_count: number;
  columns: ColumnStat[];
  categorical_charts: CategoricalChart[];
}

export interface ExplorableTableInfo {
  mode: DatasetMode;
  schema_name: string;
  table_name: string;
  label: string;
  dataset_id: string | null;
  row_count: number | null;
}

export interface ExplorableTablesResponse {
  tables: ExplorableTableInfo[];
}

export interface SchemaLinkingSummary {
  relevant_tables: string[];
  relevant_columns: Record<string, string[]>;
  relevant_relationships: string[];
  detected_operations: string[];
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

export interface ChartSuggestion {
  supported: boolean;
  chart_types: ('bar' | 'line' | 'scatter')[];
  recommended_type: 'bar' | 'line' | 'scatter' | null;
  x_column: string | null;
  y_column: string | null;
  numeric_columns: string[];
  categorical_columns: string[];
  date_columns: string[];
}

export interface AssistantAskResponse {
  question: string;
  mode: DatasetMode;
  status: string;
  intent: string;
  answer: string | null;
  explanation: string;
  sql: string | null;
  is_valid_sql: boolean;
  columns: string[];
  rows: Record<string, unknown>[];
  row_count: number;
  execution_time_seconds: number;
  llm_duration_seconds: number;
  total_duration_seconds: number;
  schema_linking: SchemaLinkingSummary | null;
  semantic_results: SemanticPaper[];
  chart_suggestion: ChartSuggestion | null;
  error_code: string | null;
  error_message: string | null;
  provider_status: number | null;
}

export interface AssistantModeInfo {
  mode: DatasetMode;
  label: string;
  description: string;
  available: boolean;
  tables: string[];
  supports_semantic_search: boolean;
  active_dataset_id: string | null;
  active_dataset_name: string | null;
  example_questions: string[];
}

export interface AssistantModesResponse {
  default_mode: DatasetMode;
  modes: AssistantModeInfo[];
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
