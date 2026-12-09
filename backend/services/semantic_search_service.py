
"""DataSense - Semantic search service using Sentence Transformers and pgvector."""

import re
from dataclasses import dataclass
from typing import Any, Optional

from pgvector.sqlalchemy import Vector
from sqlalchemy import bindparam, text

from src.db import get_engine


MODEL_NAME = "paraphrase-multilingual-MiniLM-L12-v2"
EMBEDDING_DIMENSION = 384


@dataclass(frozen=True)
class SemanticSearchReadiness:
    table_exists: bool
    has_embeddings: bool
    embedding_dimension: Optional[int]

    @property
    def ready(self) -> bool:
        return (
            self.table_exists
            and self.has_embeddings
            and self.embedding_dimension == EMBEDDING_DIMENSION
        )


class SemanticSearchService:
    """Generates question embeddings and retrieves similar arXiv abstracts."""

    def __init__(self, engine=None, model=None):
        # Dependencies can be injected to make automated tests independent
        # from the real database and embedding model.
        self.engine = engine
        self.model = model

    def _get_engine(self):
        """Create the database engine only when it is needed."""
        if self.engine is None:
            self.engine = get_engine()
        return self.engine

    def _get_model(self):
        """Load the multilingual model only once."""
        if self.model is None:
            from sentence_transformers import SentenceTransformer

            self.model = SentenceTransformer(MODEL_NAME)
        return self.model

    def readiness(self) -> SemanticSearchReadiness:
        """Check the semantic table, vector column dimension, and stored vectors."""
        with self._get_engine().connect() as conn:
            relation = conn.execute(
                text("SELECT to_regclass('public.papers_semantic')")
            ).scalar()
            if relation is None:
                return SemanticSearchReadiness(False, False, None)

            embedding_type = conn.execute(
                text(
                    """
                    SELECT format_type(att.atttypid, att.atttypmod)
                    FROM pg_attribute AS att
                    WHERE att.attrelid = to_regclass('public.papers_semantic')
                      AND att.attname = 'embedding'
                      AND att.attnum > 0
                      AND NOT att.attisdropped
                    """
                )
            ).scalar()
            dimension_match = re.fullmatch(
                r"vector\((\d+)\)",
                embedding_type or "",
            )
            dimension = int(dimension_match.group(1)) if dimension_match else None
            has_embeddings = bool(
                conn.execute(
                    text(
                        """
                        SELECT EXISTS (
                            SELECT 1
                            FROM public.papers_semantic
                            WHERE embedding IS NOT NULL
                        )
                        """
                    )
                ).scalar()
            ) if embedding_type else False

        return SemanticSearchReadiness(True, has_embeddings, dimension)

    def embedding_count(self) -> int:
        """Return the number of non-null vectors stored in public.papers_semantic."""
        with self._get_engine().connect() as conn:
            relation = conn.execute(
                text("SELECT to_regclass('public.papers_semantic')")
            ).scalar()
            if relation is None:
                return 0
            count = conn.execute(
                text(
                    "SELECT COUNT(*) FROM public.papers_semantic "
                    "WHERE embedding IS NOT NULL"
                )
            ).scalar()
        return int(count or 0)

    def search(
        self,
        question: str,
        top_k: int = 5,
        category: Optional[str] = None,
        year: Optional[int] = None,
    ) -> list[dict[str, Any]]:
        """
        Search for the most relevant paper abstracts.

        Args:
            question: User question in French or English.
            top_k: Maximum number of papers to return.
            category: Optional arXiv category filter (e.g. 'cs.AI').
            year: Optional update_date year filter.

        Returns:
            A list of dictionaries containing arxiv_id, title, abstract,
            similarity, and available bibliographic metadata.
        """
        if not isinstance(question, str) or not question.strip():
            raise ValueError("La question ne peut pas être vide.")

        if isinstance(top_k, bool) or not isinstance(top_k, int) or top_k < 1:
            raise ValueError("top_k doit être un entier supérieur ou égal à 1.")

        if year is not None and (isinstance(year, bool) or not isinstance(year, int) or year < 1991):
            raise ValueError("year doit être une année valide (>= 1991).")

        normalized_category = category.strip() if isinstance(category, str) and category.strip() else None

        model = self._get_model()

        encoded = model.encode(
            question.strip(),
            normalize_embeddings=True
        )

        embedding = encoded.tolist() if hasattr(encoded, "tolist") else list(encoded)

        filters = ["semantic.embedding IS NOT NULL"]
        params: dict[str, Any] = {
            "embedding": embedding,
            "top_k": top_k,
        }
        bind_params = [
            bindparam("embedding", type_=Vector(EMBEDDING_DIMENSION)),
            bindparam("top_k"),
        ]

        if normalized_category is not None:
            filters.append(":category = ANY(string_to_array(paper.categories, ' '))")
            params["category"] = normalized_category
            bind_params.append(bindparam("category"))

        if year is not None:
            filters.append("EXTRACT(YEAR FROM paper.update_date) = :year")
            params["year"] = year
            bind_params.append(bindparam("year"))

        where_sql = " AND ".join(filters)
        sql = text(f"""
            SELECT
                paper.id AS arxiv_id,
                paper.title,
                paper.abstract,
                paper.authors,
                paper.categories,
                paper.update_date,
                paper.doi,
                1 - (semantic.embedding <=> :embedding) AS similarity
            FROM public.papers_semantic AS semantic
            JOIN public.arxiv_papers AS paper
                ON paper.id = semantic.arxiv_id
            WHERE {where_sql}
            ORDER BY semantic.embedding <=> :embedding
            LIMIT :top_k
        """).bindparams(*bind_params)

        engine = self._get_engine()

        with engine.connect() as conn:
            rows = conn.execute(sql, params).fetchall()

        results: list[dict[str, Any]] = []
        for row in rows:
            item: dict[str, Any] = {
                "arxiv_id": row.arxiv_id,
                "title": row.title,
                "abstract": row.abstract,
                "similarity": float(row.similarity),
                "arxiv_url": f"https://arxiv.org/abs/{row.arxiv_id}",
            }
            authors = getattr(row, "authors", None)
            if authors is not None:
                item["authors"] = authors
            categories = getattr(row, "categories", None)
            if categories is not None:
                item["categories"] = categories
            update_date = getattr(row, "update_date", None)
            if update_date is not None:
                item["update_date"] = (
                    update_date.isoformat()
                    if hasattr(update_date, "isoformat")
                    else str(update_date)
                )
            doi = getattr(row, "doi", None)
            if doi:
                item["doi"] = doi
                item["doi_url"] = f"https://doi.org/{doi}"
            results.append(item)

        return results


_semantic_search_instance: Optional[SemanticSearchService] = None


def get_semantic_search_service() -> SemanticSearchService:
    """Return the shared semantic search service instance."""
    global _semantic_search_instance

    if _semantic_search_instance is None:
        _semantic_search_instance = SemanticSearchService()

    return _semantic_search_instance
