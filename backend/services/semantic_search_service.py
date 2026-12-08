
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

    def search(self, question: str, top_k: int = 5) -> list[dict[str, Any]]:
        """
        Search for the most relevant paper abstracts.

        Args:
            question: User question, preferably in French.
            top_k: Maximum number of papers to return.

        Returns:
            A list of dictionaries containing arxiv_id, title, abstract,
            and similarity.
        """
        if not isinstance(question, str) or not question.strip():
            raise ValueError("La question ne peut pas être vide.")

        if isinstance(top_k, bool) or not isinstance(top_k, int) or top_k < 1:
            raise ValueError("top_k doit être un entier supérieur ou égal à 1.")

        model = self._get_model()

        encoded = model.encode(
            question.strip(),
            normalize_embeddings=True
        )

        embedding = encoded.tolist() if hasattr(encoded, "tolist") else list(encoded)

        sql = text("""
            SELECT
                paper.id AS arxiv_id,
                paper.title,
                paper.abstract,
                1 - (semantic.embedding <=> :embedding) AS similarity
            FROM public.papers_semantic AS semantic
            JOIN public.arxiv_papers AS paper
                ON paper.id = semantic.arxiv_id
            WHERE semantic.embedding IS NOT NULL
            ORDER BY semantic.embedding <=> :embedding
            LIMIT :top_k
        """).bindparams(
            bindparam("embedding", type_=Vector(EMBEDDING_DIMENSION)),
            bindparam("top_k")
        )

        engine = self._get_engine()

        with engine.connect() as conn:
            rows = conn.execute(
                sql,
                {
                    "embedding": embedding,
                    "top_k": top_k
                }
            ).fetchall()

        return [
            {
                "arxiv_id": row.arxiv_id,
                "title": row.title,
                "abstract": row.abstract,
                "similarity": float(row.similarity)
            }
            for row in rows
        ]


_semantic_search_instance: Optional[SemanticSearchService] = None


def get_semantic_search_service() -> SemanticSearchService:
    """Return the shared semantic search service instance."""
    global _semantic_search_instance

    if _semantic_search_instance is None:
        _semantic_search_instance = SemanticSearchService()

    return _semantic_search_instance
