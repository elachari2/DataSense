"""Pydantic schemas for the DataSense FastAPI backend."""

from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

DatasetMode = Literal["arxiv", "olist", "user"]


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    version: str
    database_connected: bool
    pgvector_enabled: bool


class SemanticReadinessSchema(BaseModel):
    ready: bool
    table_exists: bool
    has_embeddings: bool
    embedding_dimension: Optional[int] = None
    embedding_count: int = 0
    model_name: str


class DatasetMetadataSchema(BaseModel):
    dataset_id: str
    original_filename: str
    display_name: Optional[str] = None
    table_name: str
    schema_name: str = "user_datasets"
    row_count: int
    column_count: int
    imported_at: Optional[str] = None
    owner_id: Optional[str] = None
    is_active: bool


class SystemStatusResponse(BaseModel):
    app_name: str = "DataSense"
    version: str
    api_status: Literal["online"] = "online"
    database_connected: bool
    database_name: str
    postgres_version: Optional[str] = None
    pgvector_enabled: bool
    llm_provider: str
    llm_configured: bool
    llm_primary_model: str
    llm_fallback_models: list[str]
    llm_fallback_enabled: bool
    semantic_search: SemanticReadinessSchema
    arxiv_paper_count: int = 0
    olist_available: bool = False
    olist_order_count: int = 0
    user_dataset_count: int = 0
    active_user_dataset: Optional[DatasetMetadataSchema] = None


class ActivityItemSchema(BaseModel):
    kind: Literal["user_dataset", "arxiv_sample"]
    title: str
    detail: str
    timestamp: Optional[str] = None


class DashboardSummaryResponse(BaseModel):
    database_connected: bool
    pgvector_enabled: bool
    user_dataset_count: int
    active_user_dataset: Optional[DatasetMetadataSchema] = None
    arxiv_paper_count: int
    semantic_search: SemanticReadinessSchema
    olist_available: bool
    olist_order_count: int
    olist_customer_count: int
    available_modes: list[DatasetMode]
    recent_activity: list[ActivityItemSchema]


class ColumnProfileSchema(BaseModel):
    name: str
    index: int
    dtype: str
    missing_count: int
    missing_percentage: float
    unique_count: int
    is_empty: bool
    sample_values: list[Any] = Field(default_factory=list)


class DatasetProfileSchema(BaseModel):
    row_count: int
    column_count: int
    duplicate_rows: int
    columns: list[ColumnProfileSchema]
    preview: list[dict[str, Any]]
    recommendations: list[str]


class DatasetProfileResponse(BaseModel):
    filename: str
    profile: DatasetProfileSchema


class DatasetImportResponse(BaseModel):
    dataset: DatasetMetadataSchema
    profile: DatasetProfileSchema
    understanding_profile: Optional[dict[str, Any]] = None


class DatasetListResponse(BaseModel):
    datasets: list[DatasetMetadataSchema]
    active_dataset: Optional[DatasetMetadataSchema] = None


class TableColumnMetaSchema(BaseModel):
    name: str
    type: str
    nullable: bool
    numeric: bool = False


class DatasetDetailResponse(BaseModel):
    dataset: DatasetMetadataSchema
    columns: list[TableColumnMetaSchema]


class TableExplorationResponse(BaseModel):
    schema_name: str
    table_name: str
    total_rows: int
    filtered_rows: int
    page: int
    page_size: int
    total_pages: int
    columns: list[TableColumnMetaSchema]
    rows: list[dict[str, Any]]


class ColumnStatSchema(BaseModel):
    name: str
    type: str
    numeric: bool
    non_null_count: int
    missing_count: int
    distinct_count: int
    min: Any = None
    max: Any = None
    mean: Optional[float] = None


class CategoricalDistributionItemSchema(BaseModel):
    label: str
    count: int


class CategoricalChartSchema(BaseModel):
    column: str
    items: list[CategoricalDistributionItemSchema]


class TableStatsResponse(BaseModel):
    schema_name: str
    table_name: str
    total_rows: int
    column_count: int
    columns: list[ColumnStatSchema]
    categorical_charts: list[CategoricalChartSchema]


class ExplorableTableInfoSchema(BaseModel):
    mode: DatasetMode
    schema_name: str
    table_name: str
    label: str
    dataset_id: Optional[str] = None
    row_count: Optional[int] = None


class ExplorableTablesResponse(BaseModel):
    tables: list[ExplorableTableInfoSchema]


class AssistantAskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)
    mode: Optional[DatasetMode] = None
    dataset_id: Optional[str] = None
    execute: bool = True


class SchemaLinkingSummarySchema(BaseModel):
    relevant_tables: list[str]
    relevant_columns: dict[str, list[str]]
    relevant_relationships: list[str]
    detected_operations: list[str]


class SemanticPaperSchema(BaseModel):
    arxiv_id: str
    title: str
    abstract: str
    similarity: float
    authors: Optional[str] = None
    categories: Optional[str] = None
    update_date: Optional[str] = None
    doi: Optional[str] = None
    arxiv_url: Optional[str] = None
    doi_url: Optional[str] = None


class ChartSuggestionSchema(BaseModel):
    supported: bool
    chart_types: list[Literal["bar", "line", "scatter"]]
    recommended_type: Optional[Literal["bar", "line", "scatter"]] = None
    x_column: Optional[str] = None
    y_column: Optional[str] = None
    numeric_columns: list[str] = Field(default_factory=list)
    categorical_columns: list[str] = Field(default_factory=list)
    date_columns: list[str] = Field(default_factory=list)


class AssistantAskResponse(BaseModel):
    question: str
    mode: DatasetMode
    status: str
    intent: str
    answer: Optional[str] = None
    explanation: str = ""
    sql: Optional[str] = None
    is_valid_sql: bool = False
    columns: list[str] = Field(default_factory=list)
    rows: list[dict[str, Any]] = Field(default_factory=list)
    row_count: int = 0
    execution_time_seconds: float = 0.0
    llm_duration_seconds: float = 0.0
    total_duration_seconds: float = 0.0
    schema_linking: Optional[SchemaLinkingSummarySchema] = None
    semantic_results: list[SemanticPaperSchema] = Field(default_factory=list)
    chart_suggestion: Optional[ChartSuggestionSchema] = None
    error_code: Optional[str] = None
    error_message: Optional[str] = None
    provider_status: Optional[int] = None


class AssistantModeInfoSchema(BaseModel):
    mode: DatasetMode
    label: str
    description: str
    available: bool
    tables: list[str]
    supports_semantic_search: bool
    active_dataset_id: Optional[str] = None
    active_dataset_name: Optional[str] = None
    example_questions: list[str]


class AssistantModesResponse(BaseModel):
    default_mode: DatasetMode
    modes: list[AssistantModeInfoSchema]


class SQLValidateRequest(BaseModel):
    sql: str = Field(..., min_length=1, max_length=10000)
    mode: DatasetMode = "arxiv"
    dataset_id: Optional[str] = None


class SQLValidateResponse(BaseModel):
    valid: bool
    sql: Optional[str] = None
    statement_count: int
    result_limit: Optional[int] = None
    limit_applied: bool = False
    error_code: Optional[str] = None
    error_message: Optional[str] = None
    referenced_tables: list[str] = Field(default_factory=list)


class SemanticSearchRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=1000)
    top_k: int = Field(default=6, ge=1, le=25)
    category: Optional[str] = None
    year: Optional[int] = Field(default=None, ge=1991, le=2100)


class SemanticSearchResponse(BaseModel):
    query: str
    total: int
    category: Optional[str] = None
    year: Optional[int] = None
    results: list[SemanticPaperSchema]


class ArxivYearCountSchema(BaseModel):
    year: int
    count: int


class ArxivCategoryCountSchema(BaseModel):
    category: str
    count: int


class ArxivFiltersResponse(BaseModel):
    categories: list[str]
    years: list[int]


class ArxivSummaryResponse(BaseModel):
    total_papers: int
    embedded_papers: int
    doi_papers: int
    earliest_update: Optional[str] = None
    latest_update: Optional[str] = None
    yearly_counts: list[ArxivYearCountSchema]
    top_categories: list[ArxivCategoryCountSchema]
    manifest: Optional[dict[str, Any]] = None


# --------------------------------------------------------------------------- #
# Auth, Understanding, Conversations & Unified Non-Technical Analysis
# --------------------------------------------------------------------------- #


class AuthRegisterRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=200)
    password: str = Field(..., min_length=1, max_length=200)
    display_name: str = Field(..., min_length=1, max_length=120)


class AuthLoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=200)
    password: str = Field(..., min_length=1, max_length=200)


class UserInfoSchema(BaseModel):
    user_id: str
    email: str
    display_name: str
    role: str = "user"


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserInfoSchema


class DatasetRenameRequest(BaseModel):
    display_name: str = Field(..., min_length=1, max_length=120)


class ColumnConfirmRequest(BaseModel):
    column: str = Field(..., min_length=1, max_length=100)
    meaning: Optional[str] = None
    description: Optional[str] = Field(default=None, max_length=300)
    ambiguity_id: Optional[str] = None


class ConversationCreateRequest(BaseModel):
    dataset_scope: str = Field(..., min_length=1, max_length=100)
    title: str = Field(default="Nouvelle analyse", min_length=1, max_length=120)


class ConversationMessageSchema(BaseModel):
    message_id: int
    conversation_id: str
    role: str
    content: str
    payload: dict[str, Any] = Field(default_factory=dict)
    created_at: Optional[str] = None


class ConversationSummarySchema(BaseModel):
    conversation_id: str
    owner_id: Optional[str] = None
    dataset_scope: str
    title: str
    message_count: int = 0
    created_at: Optional[str] = None
    updated_at: Optional[str] = None


class ConversationDetailSchema(BaseModel):
    conversation_id: str
    owner_id: Optional[str] = None
    dataset_scope: str
    title: str
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    messages: list[ConversationMessageSchema] = Field(default_factory=list)


class VerifiedNumbersSchema(BaseModel):
    columns: list[str] = Field(default_factory=list)
    rows: list[dict[str, Any]] = Field(default_factory=list)
    row_count: int = 0


class TextualEvidenceSchema(BaseModel):
    entity: Optional[str] = None
    entity_label: Optional[str] = None
    excerpt: str
    relevance: Optional[float] = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class ClarificationOptionSchema(BaseModel):
    ambiguity_id: str
    column: str
    label: str
    meaning: str


class VisualizationKPISchema(BaseModel):
    column: str
    label: str
    value: Any


class VisualizationSpecSchema(BaseModel):
    type: Literal["none", "kpi", "bar", "grouped_bar", "line", "donut", "scatter", "table"] = "none"
    title: Optional[str] = None
    description: Optional[str] = None
    x_column: Optional[str] = None
    y_columns: list[str] = Field(default_factory=list)
    kpis: list[VisualizationKPISchema] = Field(default_factory=list)
    data: list[dict[str, Any]] = Field(default_factory=list)
    data_columns: list[str] = Field(default_factory=list)
    column_labels: dict[str, str] = Field(default_factory=dict)


class AnalyzeRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)
    dataset_id: Optional[str] = None
    demo_mode: Optional[Literal["olist", "arxiv"]] = None
    conversation_id: Optional[str] = None


class AnalyzeResponse(BaseModel):
    conversation_id: Optional[str] = None
    status: str
    analysis_type: str
    answer: str
    verified_numbers: Optional[VerifiedNumbersSchema] = None
    textual_evidence: list[TextualEvidenceSchema] = Field(default_factory=list)
    interpretation: Optional[str] = None
    visualization: Optional[VisualizationSpecSchema] = None
    clarification_options: list[ClarificationOptionSchema] = Field(default_factory=list)
    follow_up_questions: list[str] = Field(default_factory=list)
    dataset_name: str = ""
    notice: Optional[str] = None
    duration_seconds: float = 0.0
    sql: Optional[str] = None
    error_code: Optional[str] = None


class PrivacyStatusResponse(BaseModel):
    local_only: bool
    active_provider_local: bool
    mode_label: str
    mode_description: str
