"""Health, system status, and dashboard summary routes."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Optional

from fastapi import APIRouter, Depends
from sqlalchemy import inspect, text
from sqlalchemy.exc import SQLAlchemyError

from backend.api.mode_registry import ARXIV_TABLES, OLIST_TABLES
from backend.api.schemas import (
    ActivityItemSchema,
    DashboardSummaryResponse,
    DatasetMetadataSchema,
    DatasetMode,
    HealthResponse,
    PrivacyStatusResponse,
    SemanticReadinessSchema,
    SystemStatusResponse,
)
from backend.config.settings import BASE_DIR, get_settings
from backend.ingestion.dataset_storage import (
    SCHEMA_NAME as USER_SCHEMA,
    get_active_dataset,
    list_datasets,
)
from backend.security.auth import AuthenticatedUser, get_optional_user, require_admin
from backend.services.llm_provider import provider_summary
from backend.services.semantic_search_service import (
    MODEL_NAME as SEMANTIC_MODEL_NAME,
    get_semantic_search_service,
)
from src.db import get_engine, test_connection

logger = logging.getLogger(__name__)

APP_VERSION = "2.0.0"
MANIFEST_PATH = BASE_DIR / "data" / "raw" / "arxiv_sample_manifest.json"

router = APIRouter(prefix="/api", tags=["Health & System"])


def _to_dataset_schema(item: dict[str, Any] | None) -> DatasetMetadataSchema | None:
    if item is None:
        return None
    imported_at = item.get("imported_at")
    return DatasetMetadataSchema(
        dataset_id=str(item["dataset_id"]),
        original_filename=str(item["original_filename"]),
        display_name=str(item["display_name"]) if item.get("display_name") else None,
        table_name=str(item["table_name"]),
        schema_name=str(item.get("schema") or item.get("schema_name") or USER_SCHEMA),
        row_count=int(item["row_count"]),
        column_count=int(item["column_count"]),
        imported_at=imported_at.isoformat()
        if hasattr(imported_at, "isoformat")
        else (str(imported_at) if imported_at is not None else None),
        owner_id=str(item["owner_id"]) if item.get("owner_id") else None,
        is_active=bool(item.get("is_active", False)),
    )


def _semantic_snapshot() -> SemanticReadinessSchema:
    service = get_semantic_search_service()
    try:
        readiness = service.readiness()
        embedding_count = service.embedding_count() if readiness.table_exists else 0
        return SemanticReadinessSchema(
            ready=readiness.ready,
            table_exists=readiness.table_exists,
            has_embeddings=readiness.has_embeddings,
            embedding_dimension=readiness.embedding_dimension,
            embedding_count=embedding_count,
            model_name=SEMANTIC_MODEL_NAME,
        )
    except Exception as error:
        logger.warning("Semantic snapshot check failed: %s", type(error).__name__)
        return SemanticReadinessSchema(
            ready=False,
            table_exists=False,
            has_embeddings=False,
            embedding_dimension=None,
            embedding_count=0,
            model_name=SEMANTIC_MODEL_NAME,
        )


def _database_metrics() -> dict[str, Any]:
    try:
        pg_version, has_vector = test_connection()
    except Exception as error:
        logger.warning("Database connection check failed: %s", type(error).__name__)
        return {
            "connected": False,
            "postgres_version": None,
            "pgvector": False,
            "public_tables": set(),
            "arxiv_count": 0,
            "olist_order_count": 0,
            "olist_customer_count": 0,
        }

    engine = get_engine()
    public_tables: set[str] = set()
    arxiv_count = 0
    olist_order_count = 0
    olist_customer_count = 0

    try:
        public_tables = set(inspect(engine).get_table_names(schema="public"))
        with engine.connect() as conn:
            if "arxiv_papers" in public_tables:
                arxiv_count = int(
                    conn.execute(text("SELECT COUNT(*) FROM public.arxiv_papers")).scalar()
                    or 0
                )
            if "orders" in public_tables:
                olist_order_count = int(
                    conn.execute(text("SELECT COUNT(*) FROM public.orders")).scalar() or 0
                )
            if "customers" in public_tables:
                olist_customer_count = int(
                    conn.execute(text("SELECT COUNT(*) FROM public.customers")).scalar()
                    or 0
                )
    except SQLAlchemyError as error:
        logger.warning("Database metric query failed: %s", type(error).__name__)

    return {
        "connected": True,
        "postgres_version": str(pg_version),
        "pgvector": bool(has_vector),
        "public_tables": public_tables,
        "arxiv_count": arxiv_count,
        "olist_order_count": olist_order_count,
        "olist_customer_count": olist_customer_count,
    }


def _safe_user_datasets(
    owner_id: Optional[str] = None,
) -> tuple[list[DatasetMetadataSchema], DatasetMetadataSchema | None]:
    try:
        raw_list = list_datasets() if owner_id is None else list_datasets(owner_id=owner_id)
        items = [_to_dataset_schema(item) for item in raw_list]
        datasets = [item for item in items if item is not None]
        raw_active = (
            get_active_dataset() if owner_id is None else get_active_dataset(owner_id=owner_id)
        )
        active = _to_dataset_schema(raw_active)
        return datasets, active
    except SQLAlchemyError as error:
        logger.warning("User dataset lookup failed: %s", type(error).__name__)
        return [], None


@router.get("/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    try:
        _, has_vector = test_connection()
        connected = True
    except Exception:
        connected = False
        has_vector = False
    return HealthResponse(
        status="ok" if connected else "degraded",
        version=APP_VERSION,
        database_connected=connected,
        pgvector_enabled=bool(has_vector),
    )


@router.get("/system/status", response_model=SystemStatusResponse)
def system_status() -> SystemStatusResponse:
    settings = get_settings()
    metrics = _database_metrics()
    datasets, active_dataset = _safe_user_datasets()
    semantic = _semantic_snapshot() if metrics["connected"] else SemanticReadinessSchema(
        ready=False,
        table_exists=False,
        has_embeddings=False,
        embedding_dimension=None,
        embedding_count=0,
        model_name=SEMANTIC_MODEL_NAME,
    )
    olist_available = any(t in metrics["public_tables"] for t in OLIST_TABLES)

    summary = provider_summary(settings)

    return SystemStatusResponse(
        version=APP_VERSION,
        database_connected=metrics["connected"],
        database_name=settings.db.name,
        postgres_version=metrics["postgres_version"],
        pgvector_enabled=metrics["pgvector"],
        llm_provider=summary["provider"],
        llm_configured=bool(summary["configured"]),
        llm_primary_model=summary["model"],
        llm_fallback_models=list(settings.llm.fallback_models) if summary["provider"] == "gemini" else [],
        llm_fallback_enabled=settings.llm.fallback_enabled if summary["provider"] == "gemini" else False,
        semantic_search=semantic,
        arxiv_paper_count=metrics["arxiv_count"],
        olist_available=olist_available,
        olist_order_count=metrics["olist_order_count"],
        user_dataset_count=len(datasets),
        active_user_dataset=active_dataset,
    )


@router.get("/system/privacy", response_model=PrivacyStatusResponse)
def privacy_status() -> PrivacyStatusResponse:
    """Non-technical privacy summary shown to end users (zero model names or secrets)."""
    settings = get_settings()
    summary = provider_summary(settings)
    is_local = bool(summary["local"])
    if summary["local_only"]:
        return PrivacyStatusResponse(
            local_only=True,
            active_provider_local=True,
            mode_label="Mode local privé activé",
            mode_description="Toutes vos analyses restent exclusivement sur votre serveur : aucune donnée n'est envoyée vers l'extérieur.",
        )
    if is_local:
        return PrivacyStatusResponse(
            local_only=False,
            active_provider_local=True,
            mode_label="Traitement local actif",
            mode_description="Votre assistant fonctionne localement sur votre infrastructure.",
        )
    return PrivacyStatusResponse(
        local_only=False,
        active_provider_local=False,
        mode_label="Assistant cloud sécurisé",
        mode_description="Seules la structure de vos colonnes et vos questions sont utilisées pour préparer l'analyse.",
    )


@router.get("/admin/system/status", response_model=SystemStatusResponse)
def admin_system_status(_admin: AuthenticatedUser = Depends(require_admin)) -> SystemStatusResponse:
    """Administrator-only technical diagnostics endpoint."""
    return system_status()


@router.get("/dashboard", response_model=DashboardSummaryResponse)
def dashboard_summary(
    user: Optional[AuthenticatedUser] = Depends(get_optional_user),
) -> DashboardSummaryResponse:
    metrics = _database_metrics()
    datasets, active_dataset = (
        _safe_user_datasets()
        if user is None
        else _safe_user_datasets(owner_id=user.user_id)
    )
    semantic = _semantic_snapshot() if metrics["connected"] else SemanticReadinessSchema(
        ready=False,
        table_exists=False,
        has_embeddings=False,
        embedding_dimension=None,
        embedding_count=0,
        model_name=SEMANTIC_MODEL_NAME,
    )
    olist_available = any(t in metrics["public_tables"] for t in OLIST_TABLES)
    arxiv_available = all(t in metrics["public_tables"] for t in ARXIV_TABLES)

    available_modes: list[DatasetMode] = []
    if arxiv_available:
        available_modes.append("arxiv")
    if olist_available:
        available_modes.append("olist")
    if active_dataset is not None:
        available_modes.append("user")

    recent_activity: list[ActivityItemSchema] = []
    for ds in datasets[:5]:
        recent_activity.append(
            ActivityItemSchema(
                kind="user_dataset",
                title=ds.original_filename,
                detail=(
                    f"{ds.row_count} lignes · {ds.column_count} colonnes"
                    + (" · Actif" if ds.is_active else "")
                ),
                timestamp=ds.imported_at,
            )
        )

    if MANIFEST_PATH.is_file():
        try:
            manifest = json.loads(Path(MANIFEST_PATH).read_text(encoding="utf-8"))
            recent_activity.append(
                ActivityItemSchema(
                    kind="arxiv_sample",
                    title="Échantillon arXiv (API officielle)",
                    detail=(
                        f"{manifest.get('total_records', metrics['arxiv_count'])} publications · "
                        + ", ".join(manifest.get("selection_criteria", {}).get("target_categories", []))
                    ),
                    timestamp=manifest.get("fetched_at_utc"),
                )
            )
        except Exception:
            pass

    return DashboardSummaryResponse(
        database_connected=metrics["connected"],
        pgvector_enabled=metrics["pgvector"],
        user_dataset_count=len(datasets),
        active_user_dataset=active_dataset,
        arxiv_paper_count=metrics["arxiv_count"],
        semantic_search=semantic,
        olist_available=olist_available,
        olist_order_count=metrics["olist_order_count"],
        olist_customer_count=metrics["olist_customer_count"],
        available_modes=available_modes,
        recent_activity=recent_activity,
    )
