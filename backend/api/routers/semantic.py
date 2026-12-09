"""Semantic search and arXiv analytics routes."""

from __future__ import annotations

import json
import logging
from pathlib import Path

from fastapi import APIRouter, HTTPException
from sqlalchemy import inspect, text
from sqlalchemy.exc import DBAPIError, OperationalError, SQLAlchemyError

from backend.api.routers.health import _semantic_snapshot
from backend.api.schemas import (
    ArxivCategoryCountSchema,
    ArxivFiltersResponse,
    ArxivSummaryResponse,
    ArxivYearCountSchema,
    SemanticPaperSchema,
    SemanticReadinessSchema,
    SemanticSearchRequest,
    SemanticSearchResponse,
)
from backend.config.settings import BASE_DIR
from backend.services.semantic_search_service import get_semantic_search_service
from src.db import get_engine

logger = logging.getLogger(__name__)
MANIFEST_PATH = BASE_DIR / "data" / "raw" / "arxiv_sample_manifest.json"

router = APIRouter(prefix="/api", tags=["Semantic Search & arXiv"])


@router.get("/semantic/status", response_model=SemanticReadinessSchema)
def semantic_status() -> SemanticReadinessSchema:
    return _semantic_snapshot()


@router.post("/semantic/search", response_model=SemanticSearchResponse)
def semantic_search(request: SemanticSearchRequest) -> SemanticSearchResponse:
    service = get_semantic_search_service()
    try:
        readiness = service.readiness()
    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=503,
            detail="Base de données PostgreSQL indisponible pour la recherche sémantique.",
        ) from error

    if not readiness.ready:
        raise HTTPException(
            status_code=503,
            detail="Le moteur sémantique n'est pas prêt (table papers_semantic ou embeddings absents).",
        )

    try:
        results = service.search(
            request.query,
            top_k=request.top_k,
            category=request.category,
            year=request.year,
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except (DBAPIError, OperationalError, SQLAlchemyError) as error:
        logger.warning("Semantic search SQL failure: %s", type(error).__name__)
        raise HTTPException(
            status_code=503,
            detail="Erreur PostgreSQL/pgvector pendant la recherche sémantique.",
        ) from error
    except Exception as error:
        logger.warning("Semantic search unexpected failure: %s", type(error).__name__)
        raise HTTPException(
            status_code=500,
            detail="Le modèle d'embeddings n'a pas pu exécuter la recherche.",
        ) from error

    return SemanticSearchResponse(
        query=request.query.strip(),
        total=len(results),
        category=request.category.strip() if request.category else None,
        year=request.year,
        results=[SemanticPaperSchema(**item) for item in results],
    )


@router.get("/arxiv/filters", response_model=ArxivFiltersResponse)
def arxiv_filters() -> ArxivFiltersResponse:
    engine = get_engine()
    try:
        if not inspect(engine).has_table("arxiv_papers", schema="public"):
            return ArxivFiltersResponse(categories=[], years=[])
        with engine.connect() as conn:
            categories_rows = conn.execute(
                text(
                    """
                    SELECT category, COUNT(*) AS cnt
                    FROM public.arxiv_papers
                    CROSS JOIN LATERAL unnest(string_to_array(categories, ' ')) AS category
                    GROUP BY category
                    ORDER BY cnt DESC, category ASC
                    LIMIT 40
                    """
                )
            ).fetchall()
            years_rows = conn.execute(
                text(
                    """
                    SELECT DISTINCT EXTRACT(YEAR FROM update_date)::INTEGER AS yr
                    FROM public.arxiv_papers
                    ORDER BY yr DESC
                    """
                )
            ).fetchall()
    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=503,
            detail="Impossible de charger les filtres arXiv depuis PostgreSQL.",
        ) from error

    return ArxivFiltersResponse(
        categories=[str(row[0]) for row in categories_rows if row[0]],
        years=[int(row[0]) for row in years_rows if row[0] is not None],
    )


@router.get("/arxiv/summary", response_model=ArxivSummaryResponse)
def arxiv_summary() -> ArxivSummaryResponse:
    engine = get_engine()
    try:
        if not inspect(engine).has_table("arxiv_papers", schema="public"):
            raise HTTPException(
                status_code=404, detail="La table public.arxiv_papers n'existe pas."
            )
        with engine.connect() as conn:
            stats_row = conn.execute(
                text(
                    """
                    SELECT
                        COUNT(*) AS total_papers,
                        COUNT(*) FILTER (WHERE doi IS NOT NULL AND BTRIM(doi) <> '') AS doi_papers,
                        MIN(update_date) AS earliest_update,
                        MAX(update_date) AS latest_update
                    FROM public.arxiv_papers
                    """
                )
            ).mappings().one()
            yearly_rows = conn.execute(
                text(
                    """
                    SELECT EXTRACT(YEAR FROM update_date)::INTEGER AS yr, COUNT(*) AS cnt
                    FROM public.arxiv_papers
                    GROUP BY yr
                    ORDER BY yr ASC
                    """
                )
            ).fetchall()
            category_rows = conn.execute(
                text(
                    """
                    SELECT category, COUNT(*) AS cnt
                    FROM public.arxiv_papers
                    CROSS JOIN LATERAL unnest(string_to_array(categories, ' ')) AS category
                    GROUP BY category
                    ORDER BY cnt DESC, category ASC
                    LIMIT 12
                    """
                )
            ).fetchall()
    except HTTPException:
        raise
    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=503,
            detail="Impossible de calculer les statistiques arXiv.",
        ) from error

    embedded_papers = 0
    try:
        embedded_papers = get_semantic_search_service().embedding_count()
    except Exception:
        embedded_papers = 0

    manifest = None
    if MANIFEST_PATH.is_file():
        try:
            manifest = json.loads(Path(MANIFEST_PATH).read_text(encoding="utf-8"))
        except Exception:
            manifest = None

    earliest = stats_row["earliest_update"]
    latest = stats_row["latest_update"]
    return ArxivSummaryResponse(
        total_papers=int(stats_row["total_papers"] or 0),
        embedded_papers=embedded_papers,
        doi_papers=int(stats_row["doi_papers"] or 0),
        earliest_update=earliest.isoformat() if earliest else None,
        latest_update=latest.isoformat() if latest else None,
        yearly_counts=[
            ArxivYearCountSchema(year=int(row[0]), count=int(row[1]))
            for row in yearly_rows
        ],
        top_categories=[
            ArxivCategoryCountSchema(category=str(row[0]), count=int(row[1]))
            for row in category_rows
        ],
        manifest=manifest,
    )
