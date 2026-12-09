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
    table_name: str
    schema_name: str = "user_datasets"
    row_count: int
    column_count: int
    imported_at: Optional[str] = None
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
