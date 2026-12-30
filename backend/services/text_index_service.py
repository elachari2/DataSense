"""Semantic indexing and search for user-uploaded text columns and Olist reviews."""

from __future__ import annotations

import logging
import re
from typing import Any, Callable, Optional

import pandas as pd
from pgvector.sqlalchemy import Vector
from sqlalchemy import bindparam, text

from backend.services.semantic_search_service import EMBEDDING_DIMENSION, MODEL_NAME
from src.db import get_engine

logger = logging.getLogger(__name__)

TEXT_INDEX_SCHEMA = "user_datasets"
TEXT_INDEX_TABLE = "dataset_text_embeddings"
_DATASET_ID_RE = re.compile(r"^[0-9a-f]{32}$")
_SHARED_ENCODER_MODEL: Any = None


def _get_shared_model():
    global _SHARED_ENCODER_MODEL
    if _SHARED_ENCODER_MODEL is None:
        from sentence_transformers import SentenceTransformer

        _SHARED_ENCODER_MODEL = SentenceTransformer(MODEL_NAME)
    return _SHARED_ENCODER_MODEL


def _encode_texts(
    texts: list[str],
    encoder: Optional[Callable[[list[str]], list[list[float]]]] = None,
) -> list[list[float]]:
    if not texts:
        return []
    if encoder is not None:
        return encoder(texts)
    model = _get_shared_model()
    vectors = model.encode(texts, normalize_embeddings=True)
    return [vec.tolist() if hasattr(vec, "tolist") else list(vec) for vec in vectors]


def ensure_text_index_table(connection) -> None:
    """Create the user dataset semantic vector table if it does not exist."""
    connection.execute(text(f"CREATE SCHEMA IF NOT EXISTS {TEXT_INDEX_SCHEMA}"))
    connection.execute(
        text(
            f"""
            CREATE TABLE IF NOT EXISTS {TEXT_INDEX_SCHEMA}.{TEXT_INDEX_TABLE} (
                dataset_id VARCHAR(32) NOT NULL,
                column_name TEXT NOT NULL,
                row_index INTEGER NOT NULL,
                entity_key TEXT,
                entity_column TEXT,
                content TEXT NOT NULL,
                embedding vector({EMBEDDING_DIMENSION}) NOT NULL,
                created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (dataset_id, column_name, row_index)
            )
            """
        )
    )


def detect_text_columns(profile: dict[str, Any]) -> list[str]:
    """Return text-bearing columns eligible for semantic indexing."""
    return [
        str(col["name"])
        for col in profile.get("columns", [])
        if col.get("role") == "text"
        or col.get("meaning") in {"review_text", "document_text"}
    ]


def detect_entity_key_column(profile: dict[str, Any]) -> Optional[str]:
    """Select the best column to link semantic records back to structured metrics."""
    columns = profile.get("columns", [])
    preferred_meanings = ("product", "customer", "employee", "name", "category")
    for meaning in preferred_meanings:
        # Prefer human-readable non-ID names first, then identifiers.
        for col in columns:
            if col.get("meaning") == meaning and col.get("role") in {"categorical", "text", "identifier"}:
                return str(col["name"])
    for col in columns:
        if col.get("role") == "identifier":
            return str(col["name"])
    for col in columns:
        if col.get("role") == "categorical":
            return str(col["name"])
    return None


def index_dataset_text(
    dataset_id: str,
    df: pd.DataFrame,
    profile: dict[str, Any],
    *,
    encoder: Optional[Callable[[list[str]], list[list[float]]]] = None,
    max_rows: int = 2000,
) -> dict[str, Any]:
    """Embed non-empty text cells of a user dataset and store them in pgvector."""
    if not _DATASET_ID_RE.fullmatch(dataset_id):
        raise ValueError("Identifiant de dataset invalide.")

    text_columns = detect_text_columns(profile)
    entity_column = detect_entity_key_column(profile)
    if not text_columns or df.empty:
        return {
            "indexed_count": 0,
            "text_columns": text_columns,
            "entity_column": entity_column,
        }

    records: list[dict[str, Any]] = []
    texts: list[str] = []
    limited_df = df.head(max_rows)

    for col_name in text_columns:
        if col_name not in limited_df.columns:
            continue
        for pos, (idx, row) in enumerate(limited_df.iterrows()):
            raw_val = row.get(col_name)
            if raw_val is None or pd.isna(raw_val):
                continue
            content = " ".join(str(raw_val).split())
            if len(content) < 8:
                continue
            entity_key = None
            if entity_column and entity_column in limited_df.columns:
                raw_entity = row.get(entity_column)
                if raw_entity is not None and not pd.isna(raw_entity):
                    entity_key = str(raw_entity).strip()
            records.append(
                {
                    "dataset_id": dataset_id,
                    "column_name": col_name,
                    "row_index": int(pos),
                    "entity_key": entity_key,
                    "entity_column": entity_column,
                    "content": content[:4000],
                }
            )
            texts.append(content[:2000])

    if not records:
        return {
            "indexed_count": 0,
            "text_columns": text_columns,
            "entity_column": entity_column,
        }

    vectors = _encode_texts(texts, encoder=encoder)
    engine = get_engine()
    stmt = text(
        f"""
        INSERT INTO {TEXT_INDEX_SCHEMA}.{TEXT_INDEX_TABLE}
            (dataset_id, column_name, row_index, entity_key, entity_column, content, embedding)
        VALUES
            (:dataset_id, :column_name, :row_index, :entity_key, :entity_column, :content, :embedding)
        ON CONFLICT (dataset_id, column_name, row_index) DO UPDATE
        SET entity_key = EXCLUDED.entity_key,
            entity_column = EXCLUDED.entity_column,
            content = EXCLUDED.content,
            embedding = EXCLUDED.embedding
        """
    ).bindparams(bindparam("embedding", type_=Vector(EMBEDDING_DIMENSION)))

    with engine.begin() as connection:
        ensure_text_index_table(connection)
        for rec, vec in zip(records, vectors):
            connection.execute(stmt, {**rec, "embedding": vec})

    return {
        "indexed_count": len(records),
        "text_columns": text_columns,
        "entity_column": entity_column,
    }


def has_dataset_text_index(dataset_id: str) -> bool:
    """Return True when semantic embeddings exist for the given user dataset."""
    if not _DATASET_ID_RE.fullmatch(dataset_id):
        return False
    engine = get_engine()
    with engine.connect() as connection:
        exists = connection.execute(
            text(f"SELECT to_regclass('{TEXT_INDEX_SCHEMA}.{TEXT_INDEX_TABLE}')")
        ).scalar()
        if not exists:
            return False
        found = connection.execute(
            text(
                f"SELECT EXISTS (SELECT 1 FROM {TEXT_INDEX_SCHEMA}.{TEXT_INDEX_TABLE} WHERE dataset_id = :d)"
            ),
            {"d": dataset_id},
        ).scalar()
        return bool(found)


def search_dataset_text(
    dataset_id: str,
    query: str,
    *,
    top_k: int = 8,
    encoder: Optional[Callable[[list[str]], list[list[float]]]] = None,
) -> list[dict[str, Any]]:
    """Retrieve the most semantically relevant text entries for a user dataset."""
    if not _DATASET_ID_RE.fullmatch(dataset_id):
        raise ValueError("Identifiant de dataset invalide.")
    if not isinstance(query, str) or not query.strip():
        raise ValueError("La question ne peut pas être vide.")

    query_vec = _encode_texts([query.strip()], encoder=encoder)[0]
    engine = get_engine()

    with engine.connect() as connection:
        connection.begin()
        try:
            connection.execute(text("SET TRANSACTION READ ONLY"))
            exists = connection.execute(
                text(f"SELECT to_regclass('{TEXT_INDEX_SCHEMA}.{TEXT_INDEX_TABLE}')")
            ).scalar()
            if not exists:
                return []

            stmt = text(
                f"""
                SELECT
                    row_index,
                    column_name,
                    entity_column,
                    entity_key,
                    content,
                    1 - (embedding <=> :embedding) AS similarity
                FROM {TEXT_INDEX_SCHEMA}.{TEXT_INDEX_TABLE}
                WHERE dataset_id = :dataset_id
                ORDER BY embedding <=> :embedding
                LIMIT :top_k
                """
            ).bindparams(bindparam("embedding", type_=Vector(EMBEDDING_DIMENSION)))

            rows = connection.execute(
                stmt,
                {
                    "dataset_id": dataset_id,
                    "embedding": query_vec,
                    "top_k": max(1, min(top_k, 50)),
                },
            ).mappings().all()
        finally:
            connection.rollback()

    return [
        {
            "row_index": int(row["row_index"]),
            "column_name": str(row["column_name"]),
            "entity_column": row["entity_column"],
            "entity_key": row["entity_key"],
            "content": str(row["content"]),
            "similarity": round(float(row["similarity"]), 4),
        }
        for row in rows
    ]


def search_olist_reviews(
    query: str,
    *,
    top_k: int = 10,
    encoder: Optional[Callable[[list[str]], list[list[float]]]] = None,
    max_score: Optional[int] = None,
) -> list[dict[str, Any]]:
    """Semantic search over indexed Olist customer reviews linked to orders & products."""
    if not isinstance(query, str) or not query.strip():
        raise ValueError("La question ne peut pas être vide.")

    query_vec = _encode_texts([query.strip()], encoder=encoder)[0]
    engine = get_engine()

    score_filter = "AND r.review_score <= :max_score" if max_score is not None else ""
    params: dict[str, Any] = {
        "embedding": query_vec,
        "top_k": max(1, min(top_k, 50)),
    }
    if max_score is not None:
        params["max_score"] = int(max_score)

    stmt = text(
        f"""
        SELECT
            rs.review_id,
            rs.order_id,
            rs.review_text,
            r.review_score,
            oi.product_id,
            oi.price,
            1 - (rs.embedding <=> :embedding) AS similarity
        FROM public.reviews_semantic AS rs
        JOIN public.order_reviews AS r
            ON r.review_id = rs.review_id AND r.order_id = rs.order_id
        LEFT JOIN public.order_items AS oi
            ON oi.order_id = rs.order_id
        WHERE rs.embedding IS NOT NULL
          AND rs.review_text IS NOT NULL
          {score_filter}
        ORDER BY rs.embedding <=> :embedding
        LIMIT :top_k
        """
    ).bindparams(bindparam("embedding", type_=Vector(EMBEDDING_DIMENSION)))

    with engine.connect() as connection:
        connection.begin()
        try:
            connection.execute(text("SET TRANSACTION READ ONLY"))
            exists = connection.execute(
                text("SELECT to_regclass('public.reviews_semantic')")
            ).scalar()
            if not exists:
                return []
            rows = connection.execute(stmt, params).mappings().all()
        finally:
            connection.rollback()

    return [
        {
            "review_id": str(row["review_id"]),
            "order_id": str(row["order_id"]),
            "product_id": str(row["product_id"]) if row["product_id"] is not None else None,
            "review_score": int(row["review_score"]) if row["review_score"] is not None else None,
            "price": float(row["price"]) if row["price"] is not None else None,
            "review_text": str(row["review_text"]),
            "similarity": round(float(row["similarity"]), 4),
        }
        for row in rows
    ]


def delete_dataset_embeddings(connection, dataset_id: str) -> None:
    """Remove vector embeddings belonging to a dataset being deleted."""
    if connection.execute(text(f"SELECT to_regclass('{TEXT_INDEX_SCHEMA}.{TEXT_INDEX_TABLE}')")).scalar():
        connection.execute(
            text(f"DELETE FROM {TEXT_INDEX_SCHEMA}.{TEXT_INDEX_TABLE} WHERE dataset_id = :d"),
            {"d": dataset_id},
        )
