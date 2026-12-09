"""Isolated mode resolution for arXiv, Olist, and user-uploaded datasets."""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Optional

from sqlalchemy import inspect

from backend.config.settings import DatabaseSettings, Settings, get_settings
from backend.database.query_executor import QueryExecutor
from backend.ingestion.dataset_storage import (
    SCHEMA_NAME as USER_DATASET_SCHEMA,
    get_active_dataset,
    get_dataset,
)
from backend.services.dataset_context import DatasetContext, DatasetMode
from backend.services.llm_service import GeminiLLMService, get_llm_service
from backend.services.nl2sql_service import NL2SQLService
from backend.services.question_orchestrator import QuestionOrchestrator
from backend.services.schema_linking import SchemaInspector, SchemaLinker
from backend.services.semantic_search_service import (
    SemanticSearchService,
    get_semantic_search_service,
)
from src.db import get_engine

OLIST_TABLES: tuple[str, ...] = (
    "customers",
    "orders",
    "order_items",
    "order_payments",
    "order_reviews",
)
ARXIV_TABLES: tuple[str, ...] = ("arxiv_papers",)


@dataclass(frozen=True)
class ResolvedModeConfig:
    mode: DatasetMode
    settings: Settings
    dataset_context: DatasetContext
    dataset_metadata: Optional[dict] = None


def list_public_tables(engine=None) -> set[str]:
    """Return all table names present in the public schema."""
    db_engine = engine or get_engine()
    return set(inspect(db_engine).get_table_names(schema="public"))


def resolve_mode_config(
    mode: Optional[DatasetMode] = None,
    *,
    dataset_id: Optional[str] = None,
    base_settings: Optional[Settings] = None,
    engine=None,
) -> ResolvedModeConfig:
    """Build an isolated Settings + DatasetContext pair for the requested mode."""
    settings = base_settings or get_settings()
    if mode is None:
        default_context = DatasetContext.from_settings(settings)
        mode = default_context.mode

    if mode == "arxiv":
        db_settings = replace(
            settings.db,
            allowed_query_tables=ARXIV_TABLES,
            allowed_query_schemas=("public",),
        )
        scoped_settings = replace(settings, db=db_settings)
        return ResolvedModeConfig(
            mode="arxiv",
            settings=scoped_settings,
            dataset_context=DatasetContext.from_settings(scoped_settings),
        )

    if mode == "olist":
        public_tables = list_public_tables(engine)
        available_olist = tuple(t for t in OLIST_TABLES if t in public_tables)
        if not available_olist:
            raise LookupError("Aucune table Olist disponible dans PostgreSQL.")
        db_settings = replace(
            settings.db,
            allowed_query_tables=available_olist,
            allowed_query_schemas=("public",),
        )
        scoped_settings = replace(settings, db=db_settings)
        # Keep mode explicitly "olist" without changing settings.db.name.
        context = DatasetContext(
            database_name=scoped_settings.db.name.strip(),
            mode="olist",
            allowed_tables=available_olist,
            allowed_schemas=("public",),
        )
        return ResolvedModeConfig(
            mode="olist",
            settings=scoped_settings,
            dataset_context=context,
        )

    if mode == "user":
        dataset = get_dataset(dataset_id) if dataset_id else get_active_dataset()
        if dataset is None:
            raise LookupError(
                "Aucun dataset utilisateur actif. Importez ou sélectionnez un dataset d'abord."
            )
        table_name = str(dataset["table_name"])
        db_settings = replace(
            settings.db,
            allowed_query_tables=(table_name,),
            allowed_query_schemas=(USER_DATASET_SCHEMA,),
        )
        scoped_settings = replace(settings, db=db_settings)
        return ResolvedModeConfig(
            mode="user",
            settings=scoped_settings,
            dataset_context=DatasetContext.from_settings(scoped_settings),
            dataset_metadata=dataset,
        )

    raise ValueError(f"Mode de données inconnu : {mode}")


def build_orchestrator_for_mode(
    resolved: ResolvedModeConfig,
    *,
    engine=None,
    llm_service: Optional[GeminiLLMService] = None,
    semantic_search_service: Optional[SemanticSearchService] = None,
) -> QuestionOrchestrator:
    """Instantiate a request-scoped QuestionOrchestrator reusing shared singletons."""
    db_engine = engine or get_engine()
    inspector = SchemaInspector(engine=db_engine)
    linker = SchemaLinker(inspector=inspector, settings=resolved.settings)
    executor = QueryExecutor(
        settings=resolved.settings,
        engine=db_engine,
        schema_inspector=inspector,
    )
    llm = llm_service or get_llm_service()
    nl2sql = NL2SQLService(
        settings=resolved.settings,
        llm_service=llm,
        schema_linker=linker,
        query_executor=executor,
    )
    semantic = semantic_search_service or get_semantic_search_service()
    return QuestionOrchestrator(
        llm_service=llm,
        nl2sql_service=nl2sql,
        semantic_search_service=semantic,
        settings=resolved.settings,
        dataset_context=resolved.dataset_context,
    )
