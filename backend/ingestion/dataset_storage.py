
"""PostgreSQL storage, selection, and server-side exploration for user datasets."""

from __future__ import annotations

import json
import math
from pathlib import Path
import re
from typing import TYPE_CHECKING, Any
from uuid import uuid4

import pandas as pd
from sqlalchemy import inspect, text

from backend.services.dataset_understanding import (
    convert_temporal_columns,
    delete_profile,
    load_profile,
    sanitize_user_text,
    save_profile,
)
from src.db import get_engine

if TYPE_CHECKING:
    from backend.security.auth import AuthenticatedUser


SCHEMA_NAME = "user_datasets"
METADATA_TABLE = "dataset_metadata"
_DATASET_ID_RE = re.compile(r"^[0-9a-f]{32}$")
_SAFE_USER_TABLE_RE = re.compile(r"^dataset_[0-9a-f]{32}$")


def _serialize_nested_cell(value: Any) -> Any:
    """Convert nested dict/list/set values to JSON strings for PostgreSQL storage."""
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, set):
        return json.dumps(sorted(str(item) for item in value), ensure_ascii=False)
    return value


def _prepare_storage_dataframe(data: pd.DataFrame) -> pd.DataFrame:
    """Return a copy safe for SQL insertion without mutating the caller's DataFrame."""
    prepared, _ = convert_temporal_columns(data)
    for column in prepared.columns:
        series = prepared[column]
        if series.dtype == object and series.map(
            lambda value: isinstance(value, (dict, list, set))
        ).any():
            prepared[column] = series.map(_serialize_nested_cell)
    return prepared


def _quote_ident(identifier: str) -> str:
    return '"' + identifier.replace('"', '""') + '"'


def _validated_dataset_id(dataset_id: str) -> str:
    if not isinstance(dataset_id, str) or not _DATASET_ID_RE.fullmatch(dataset_id.strip()):
        raise ValueError("Identifiant de dataset invalide.")
    return dataset_id.strip()


def _validate_dataset(data: pd.DataFrame, filename: str) -> None:
    """Validate a dataset before storing it."""

    if not isinstance(data, pd.DataFrame):
        raise TypeError("Le dataset doit être un DataFrame pandas.")

    if data.empty:
        raise ValueError("Le dataset ne contient aucune ligne.")

    if len(data.columns) == 0:
        raise ValueError("Le dataset ne contient aucune colonne.")

    if not isinstance(filename, str) or not filename.strip():
        raise ValueError("Le nom du fichier est obligatoire.")

    if not data.columns.is_unique:
        raise ValueError("Le dataset contient des noms de colonnes dupliqués.")

    for column in data.columns:
        if not isinstance(column, str) or not column.strip():
            raise ValueError(
                "Tous les noms de colonnes doivent être des chaînes non vides."
            )

        if len(column.encode("utf-8")) > 63:
            raise ValueError(
                f"Le nom de colonne '{column}' dépasse la limite PostgreSQL."
            )


def _ensure_storage(connection) -> None:
    """Create the dedicated schema and metadata table if necessary."""

    connection.execute(
        text(f"CREATE SCHEMA IF NOT EXISTS {SCHEMA_NAME}")
    )

    connection.execute(
        text(f"""
            CREATE TABLE IF NOT EXISTS {SCHEMA_NAME}.{METADATA_TABLE} (
                dataset_id VARCHAR(32) PRIMARY KEY,
                original_filename TEXT NOT NULL,
                table_name VARCHAR(63) NOT NULL UNIQUE,
                row_count BIGINT NOT NULL,
                column_count INTEGER NOT NULL,
                imported_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
                is_active BOOLEAN NOT NULL DEFAULT FALSE
            )
        """)
    )

    connection.execute(
        text(
            f"ALTER TABLE {SCHEMA_NAME}.{METADATA_TABLE} "
            "ADD COLUMN IF NOT EXISTS owner_id VARCHAR(32)"
        )
    )
    connection.execute(
        text(
            f"ALTER TABLE {SCHEMA_NAME}.{METADATA_TABLE} "
            "ADD COLUMN IF NOT EXISTS display_name TEXT"
        )
    )


def _friendly_default_name(filename: str) -> str:
    stem = Path(filename).stem.replace("_", " ").replace("-", " ").strip()
    if not stem:
        return Path(filename).name
    return stem[:120]


def assert_dataset_access_raw(
    dataset: dict[str, Any],
    *,
    owner_id: str | None = None,
    is_admin: bool = False,
) -> None:
    """Verify that the caller owns an owned dataset (or is an administrator)."""
    ds_owner = dataset.get("owner_id")
    if not ds_owner:
        return
    if is_admin:
        return
    if owner_id is None:
        raise PermissionError("Accès refusé à ce jeu de données.")
    if str(ds_owner) != str(owner_id):
        raise PermissionError(
            "Accès refusé : ce jeu de données appartient à un autre utilisateur."
        )


def assert_dataset_access(
    dataset: dict[str, Any],
    user: AuthenticatedUser | None,
) -> None:
    """Verify user ownership against a dataset record."""
    assert_dataset_access_raw(
        dataset,
        owner_id=user.user_id if user is not None else None,
        is_admin=(user is not None and user.role == "admin"),
    )


def store_dataset(
    data: pd.DataFrame,
    filename: str,
    *,
    owner_id: str | None = None,
    display_name: str | None = None,
) -> dict:
    """
    Store an uploaded dataset in PostgreSQL.

    Each dataset receives a unique table name.
    The latest successfully imported dataset becomes active within the user's scope.
    """

    _validate_dataset(data, filename)

    dataset_id = uuid4().hex
    table_name = f"dataset_{dataset_id}"
    prepared_data = _prepare_storage_dataframe(data)
    clean_filename = Path(filename).name
    clean_display_name = (
        sanitize_user_text(display_name)[:120]
        if display_name and display_name.strip()
        else _friendly_default_name(clean_filename)
    )

    engine = get_engine()

    with engine.begin() as connection:
        _ensure_storage(connection)

        # Store the dataset in its own PostgreSQL table.
        prepared_data.to_sql(
            name=table_name,
            con=connection,
            schema=SCHEMA_NAME,
            if_exists="fail",
            index=False,
            chunksize=1000,
            method="multi",
        )

        # Deactivate the previously selected dataset in the same ownership scope.
        if owner_id is not None:
            connection.execute(
                text(f"""
                    UPDATE {SCHEMA_NAME}.{METADATA_TABLE}
                    SET is_active = FALSE
                    WHERE is_active = TRUE AND owner_id = :owner_id
                """),
                {"owner_id": owner_id},
            )
        else:
            connection.execute(
                text(f"""
                    UPDATE {SCHEMA_NAME}.{METADATA_TABLE}
                    SET is_active = FALSE
                    WHERE is_active = TRUE AND owner_id IS NULL
                """)
            )

        # Register the newly imported dataset.
        connection.execute(
            text(f"""
                INSERT INTO {SCHEMA_NAME}.{METADATA_TABLE}
                (
                    dataset_id,
                    original_filename,
                    display_name,
                    table_name,
                    row_count,
                    column_count,
                    owner_id,
                    is_active
                )
                VALUES (
                    :dataset_id,
                    :filename,
                    :display_name,
                    :table_name,
                    :row_count,
                    :column_count,
                    :owner_id,
                    TRUE
                )
            """),
            {
                "dataset_id": dataset_id,
                "filename": clean_filename,
                "display_name": clean_display_name,
                "table_name": table_name,
                "row_count": len(data),
                "column_count": len(data.columns),
                "owner_id": owner_id,
            },
        )

    return {
        "dataset_id": dataset_id,
        "original_filename": clean_filename,
        "display_name": clean_display_name,
        "table_name": table_name,
        "schema": SCHEMA_NAME,
        "row_count": len(data),
        "column_count": len(data.columns),
        "owner_id": owner_id,
        "is_active": True,
    }


def _metadata_has_owner_column(engine) -> bool:
    cols = {col["name"] for col in inspect(engine).get_columns(METADATA_TABLE, schema=SCHEMA_NAME)}
    return "owner_id" in cols


def get_active_dataset(owner_id: str | None = None) -> dict | None:
    """Return metadata for the currently active dataset in the given scope."""

    engine = get_engine()

    if not inspect(engine).has_table(METADATA_TABLE, schema=SCHEMA_NAME):
        return None

    has_owner = _metadata_has_owner_column(engine)
    with engine.connect() as connection:
        if not has_owner:
            result = connection.execute(
                text(f"""
                    SELECT *
                    FROM {SCHEMA_NAME}.{METADATA_TABLE}
                    WHERE is_active = TRUE
                    LIMIT 1
                """)
            ).mappings().first()
        elif owner_id is not None:
            result = connection.execute(
                text(f"""
                    SELECT *
                    FROM {SCHEMA_NAME}.{METADATA_TABLE}
                    WHERE is_active = TRUE AND owner_id = :owner_id
                    LIMIT 1
                """),
                {"owner_id": owner_id},
            ).mappings().first()
        else:
            result = connection.execute(
                text(f"""
                    SELECT *
                    FROM {SCHEMA_NAME}.{METADATA_TABLE}
                    WHERE is_active = TRUE AND owner_id IS NULL
                    LIMIT 1
                """)
            ).mappings().first()

    return dict(result) if result else None


def list_datasets(
    owner_id: str | None = None,
    *,
    include_all: bool = False,
) -> list[dict]:
    """Return imported datasets in the requested ownership scope, newest first."""

    engine = get_engine()

    if not inspect(engine).has_table(METADATA_TABLE, schema=SCHEMA_NAME):
        return []

    has_owner = _metadata_has_owner_column(engine)
    with engine.connect() as connection:
        if include_all or not has_owner:
            results = connection.execute(
                text(f"""
                    SELECT *
                    FROM {SCHEMA_NAME}.{METADATA_TABLE}
                    ORDER BY imported_at DESC
                """)
            ).mappings().all()
        elif owner_id is not None:
            results = connection.execute(
                text(f"""
                    SELECT *
                    FROM {SCHEMA_NAME}.{METADATA_TABLE}
                    WHERE owner_id = :owner_id
                    ORDER BY imported_at DESC
                """),
                {"owner_id": owner_id},
            ).mappings().all()
        else:
            results = connection.execute(
                text(f"""
                    SELECT *
                    FROM {SCHEMA_NAME}.{METADATA_TABLE}
                    WHERE owner_id IS NULL
                    ORDER BY imported_at DESC
                """)
            ).mappings().all()

    return [dict(row) for row in results]


def get_dataset(dataset_id: str) -> dict | None:
    """Return metadata for a single imported dataset by ID."""
    clean_id = _validated_dataset_id(dataset_id)
    engine = get_engine()

    if not inspect(engine).has_table(METADATA_TABLE, schema=SCHEMA_NAME):
        return None

    with engine.connect() as connection:
        result = connection.execute(
            text(f"""
                SELECT *
                FROM {SCHEMA_NAME}.{METADATA_TABLE}
                WHERE dataset_id = :dataset_id
                LIMIT 1
            """),
            {"dataset_id": clean_id},
        ).mappings().first()

    return dict(result) if result else None


def select_active_dataset(
    dataset_id: str,
    *,
    owner_id: str | None = None,
    is_admin: bool = False,
) -> dict:
    """Mark the specified imported dataset as active inside a transaction."""
    clean_id = _validated_dataset_id(dataset_id)
    engine = get_engine()

    if not inspect(engine).has_table(METADATA_TABLE, schema=SCHEMA_NAME):
        raise LookupError("Aucun dataset utilisateur importé.")

    has_owner = _metadata_has_owner_column(engine)
    with engine.begin() as connection:
        existing = connection.execute(
            text(f"""
                SELECT *
                FROM {SCHEMA_NAME}.{METADATA_TABLE}
                WHERE dataset_id = :dataset_id
                LIMIT 1
            """),
            {"dataset_id": clean_id},
        ).mappings().first()
        if existing is None:
            raise LookupError(f"Dataset introuvable : {clean_id}")

        existing_dict = dict(existing)
        assert_dataset_access_raw(
            existing_dict, owner_id=owner_id, is_admin=is_admin
        )
        scope_owner = existing_dict.get("owner_id")

        if not has_owner:
            connection.execute(
                text(f"""
                    UPDATE {SCHEMA_NAME}.{METADATA_TABLE}
                    SET is_active = FALSE
                    WHERE is_active = TRUE AND dataset_id <> :dataset_id
                """),
                {"dataset_id": clean_id},
            )
        elif scope_owner is not None:
            connection.execute(
                text(f"""
                    UPDATE {SCHEMA_NAME}.{METADATA_TABLE}
                    SET is_active = FALSE
                    WHERE is_active = TRUE AND owner_id = :owner_id AND dataset_id <> :dataset_id
                """),
                {"owner_id": scope_owner, "dataset_id": clean_id},
            )
        else:
            connection.execute(
                text(f"""
                    UPDATE {SCHEMA_NAME}.{METADATA_TABLE}
                    SET is_active = FALSE
                    WHERE is_active = TRUE AND owner_id IS NULL AND dataset_id <> :dataset_id
                """),
                {"dataset_id": clean_id},
            )

        updated = connection.execute(
            text(f"""
                UPDATE {SCHEMA_NAME}.{METADATA_TABLE}
                SET is_active = TRUE
                WHERE dataset_id = :dataset_id
                RETURNING *
            """),
            {"dataset_id": clean_id},
        ).mappings().first()

    return dict(updated)


def rename_dataset(
    dataset_id: str,
    new_name: str,
    *,
    owner_id: str | None = None,
    is_admin: bool = False,
) -> dict:
    """Rename a user dataset's friendly display name and sync its persisted profile."""
    clean_id = _validated_dataset_id(dataset_id)
    clean_name = sanitize_user_text(new_name)[:120]
    if not clean_name:
        raise ValueError("Le nouveau nom ne peut pas être vide.")

    engine = get_engine()
    if not inspect(engine).has_table(METADATA_TABLE, schema=SCHEMA_NAME):
        raise LookupError("Aucun dataset utilisateur importé.")

    with engine.begin() as connection:
        _ensure_storage(connection)
        existing = connection.execute(
            text(
                f"SELECT * FROM {SCHEMA_NAME}.{METADATA_TABLE} WHERE dataset_id = :dataset_id LIMIT 1"
            ),
            {"dataset_id": clean_id},
        ).mappings().first()
        if existing is None:
            raise LookupError(f"Dataset introuvable : {clean_id}")
        assert_dataset_access_raw(dict(existing), owner_id=owner_id, is_admin=is_admin)

        updated = connection.execute(
            text(
                f"""
                UPDATE {SCHEMA_NAME}.{METADATA_TABLE}
                SET display_name = :display_name
                WHERE dataset_id = :dataset_id
                RETURNING *
                """
            ),
            {"dataset_id": clean_id, "display_name": clean_name},
        ).mappings().first()

    try:
        stored_profile = load_profile(clean_id)
        if stored_profile is not None:
            profile_data, confirmations = stored_profile
            profile_data["dataset_name"] = clean_name
            save_profile(clean_id, profile_data, confirmations)
    except Exception:
        pass

    return dict(updated)


def delete_dataset(
    dataset_id: str,
    *,
    owner_id: str | None = None,
    is_admin: bool = False,
) -> dict[str, Any]:
    """Safely delete a user-uploaded dataset table and its associated metadata/embeddings."""
    clean_id = _validated_dataset_id(dataset_id)
    engine = get_engine()

    if not inspect(engine).has_table(METADATA_TABLE, schema=SCHEMA_NAME):
        raise LookupError("Aucun dataset utilisateur importé.")

    with engine.begin() as connection:
        _ensure_storage(connection)
        existing = connection.execute(
            text(
                f"SELECT * FROM {SCHEMA_NAME}.{METADATA_TABLE} WHERE dataset_id = :dataset_id LIMIT 1"
            ),
            {"dataset_id": clean_id},
        ).mappings().first()
        if existing is None:
            raise LookupError(f"Dataset introuvable : {clean_id}")

        row = dict(existing)
        assert_dataset_access_raw(row, owner_id=owner_id, is_admin=is_admin)

        table_name = str(row["table_name"])
        if not _SAFE_USER_TABLE_RE.fullmatch(table_name):
            raise ValueError("Nom de table utilisateur invalide pour la suppression.")

        # Drop only the user-scoped table inside user_datasets schema.
        connection.execute(
            text(f"DROP TABLE IF EXISTS {_quote_ident(SCHEMA_NAME)}.{_quote_ident(table_name)}")
        )

        # Clean up optional dependent tables if initialized.
        if connection.execute(text(f"SELECT to_regclass('{SCHEMA_NAME}.dataset_profiles')")).scalar():
            delete_profile(connection, clean_id)
        if connection.execute(text(f"SELECT to_regclass('{SCHEMA_NAME}.dataset_text_embeddings')")).scalar():
            connection.execute(
                text(f"DELETE FROM {SCHEMA_NAME}.dataset_text_embeddings WHERE dataset_id = :d"),
                {"d": clean_id},
            )
        if connection.execute(text(f"SELECT to_regclass('{SCHEMA_NAME}.conversations')")).scalar():
            connection.execute(
                text(f"DELETE FROM {SCHEMA_NAME}.conversations WHERE dataset_scope = :scope"),
                {"scope": f"user:{clean_id}"},
            )

        connection.execute(
            text(f"DELETE FROM {SCHEMA_NAME}.{METADATA_TABLE} WHERE dataset_id = :dataset_id"),
            {"dataset_id": clean_id},
        )

        # If the deleted dataset was active, promote the newest remaining one in same scope.
        if row.get("is_active"):
            scope_owner = row.get("owner_id")
            if scope_owner is not None:
                next_row = connection.execute(
                    text(
                        f"""
                        SELECT dataset_id FROM {SCHEMA_NAME}.{METADATA_TABLE}
                        WHERE owner_id = :owner_id
                        ORDER BY imported_at DESC
                        LIMIT 1
                        """
                    ),
                    {"owner_id": scope_owner},
                ).first()
            else:
                next_row = connection.execute(
                    text(
                        f"""
                        SELECT dataset_id FROM {SCHEMA_NAME}.{METADATA_TABLE}
                        WHERE owner_id IS NULL
                        ORDER BY imported_at DESC
                        LIMIT 1
                        """
                    )
                ).first()
            if next_row is not None:
                connection.execute(
                    text(
                        f"UPDATE {SCHEMA_NAME}.{METADATA_TABLE} SET is_active = TRUE WHERE dataset_id = :d"
                    ),
                    {"d": next_row[0]},
                )

    return {"deleted": True, "dataset_id": clean_id, "table_name": table_name}


def _json_safe_value(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if hasattr(value, "isoformat"):
        return value.isoformat()
    if isinstance(value, (dict, list)):
        return value
    if isinstance(value, (str, int, float, bool)):
        return value
    return str(value)


def _is_numeric_pg_type(type_name: str) -> bool:
    lowered = type_name.lower()
    return any(
        token in lowered
        for token in (
            "int",
            "numeric",
            "decimal",
            "real",
            "double",
            "float",
            "smallint",
            "bigint",
        )
    )


def _inspect_table_columns(engine, schema: str, table_name: str) -> list[dict[str, Any]]:
    inspector = inspect(engine)
    if not inspector.has_table(table_name, schema=schema):
        raise LookupError(f"Table introuvable : {schema}.{table_name}")
    return [
        {
            "name": col["name"],
            "type": str(col["type"]),
            "nullable": bool(col.get("nullable", True)),
            "numeric": _is_numeric_pg_type(str(col["type"])),
        }
        for col in inspector.get_columns(table_name, schema=schema)
    ]


def explore_table(
    *,
    schema: str,
    table_name: str,
    page: int = 1,
    page_size: int = 25,
    search: str | None = None,
    filter_column: str | None = None,
    filter_value: str | None = None,
    sort_by: str | None = None,
    sort_dir: str = "asc",
) -> dict[str, Any]:
    """Return a server-side paginated slice of a validated PostgreSQL table."""
    if page < 1:
        raise ValueError("page doit être supérieur ou égal à 1.")
    if page_size < 1 or page_size > 100:
        raise ValueError("page_size doit être compris entre 1 et 100.")
    normalized_sort_dir = sort_dir.lower().strip()
    if normalized_sort_dir not in {"asc", "desc"}:
        raise ValueError("sort_dir doit être 'asc' ou 'desc'.")

    engine = get_engine()
    columns_meta = _inspect_table_columns(engine, schema, table_name)
    valid_columns = {col["name"] for col in columns_meta}

    where_clauses: list[str] = []
    params: dict[str, Any] = {
        "limit": page_size,
        "offset": (page - 1) * page_size,
    }

    if search and search.strip():
        params["search"] = f"%{search.strip()}%"
        search_parts = [
            f"CAST({_quote_ident(col['name'])} AS TEXT) ILIKE :search"
            for col in columns_meta
        ]
        if search_parts:
            where_clauses.append("(" + " OR ".join(search_parts) + ")")

    if filter_column and filter_column.strip():
        col_name = filter_column.strip()
        if col_name not in valid_columns:
            raise ValueError(f"Colonne de filtre inconnue : {col_name}")
        if filter_value is not None and filter_value.strip():
            params["filter_value"] = f"%{filter_value.strip()}%"
            where_clauses.append(
                f"CAST({_quote_ident(col_name)} AS TEXT) ILIKE :filter_value"
            )

    where_sql = (" WHERE " + " AND ".join(where_clauses)) if where_clauses else ""

    order_sql = ""
    if sort_by and sort_by.strip():
        sort_col = sort_by.strip()
        if sort_col not in valid_columns:
            raise ValueError(f"Colonne de tri inconnue : {sort_col}")
        direction_sql = "DESC" if normalized_sort_dir == "desc" else "ASC"
        order_sql = f" ORDER BY {_quote_ident(sort_col)} {direction_sql} NULLS LAST"

    qualified_table = f"{_quote_ident(schema)}.{_quote_ident(table_name)}"

    with engine.connect() as connection:
        connection.begin()
        try:
            connection.execute(text("SET TRANSACTION READ ONLY"))
            total_rows = int(
                connection.execute(text(f"SELECT COUNT(*) FROM {qualified_table}")).scalar() or 0
            )
            filtered_rows = (
                int(
                    connection.execute(
                        text(f"SELECT COUNT(*) FROM {qualified_table}{where_sql}"),
                        params,
                    ).scalar()
                    or 0
                )
                if where_sql
                else total_rows
            )
            raw_rows = connection.execute(
                text(
                    f"SELECT * FROM {qualified_table}{where_sql}{order_sql} "
                    "LIMIT :limit OFFSET :offset"
                ),
                params,
            ).mappings().all()
        finally:
            connection.rollback()

    rows = [
        {key: _json_safe_value(value) for key, value in dict(row).items()}
        for row in raw_rows
    ]
    total_pages = max(1, math.ceil(filtered_rows / page_size))

    return {
        "schema": schema,
        "table_name": table_name,
        "total_rows": total_rows,
        "filtered_rows": filtered_rows,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
        "columns": columns_meta,
        "rows": rows,
    }


def get_table_stats(
    *,
    schema: str,
    table_name: str,
    top_values_limit: int = 8,
) -> dict[str, Any]:
    """Compute column-level descriptive statistics directly in PostgreSQL."""
    engine = get_engine()
    columns_meta = _inspect_table_columns(engine, schema, table_name)
    qualified_table = f"{_quote_ident(schema)}.{_quote_ident(table_name)}"

    column_stats: list[dict[str, Any]] = []
    categorical_charts: list[dict[str, Any]] = []

    with engine.connect() as connection:
        connection.begin()
        try:
            connection.execute(text("SET TRANSACTION READ ONLY"))
            total_rows = int(
                connection.execute(text(f"SELECT COUNT(*) FROM {qualified_table}")).scalar() or 0
            )

            for col in columns_meta:
                ident = _quote_ident(col["name"])
                if col["numeric"]:
                    agg = connection.execute(
                        text(
                            f"SELECT COUNT({ident}) AS non_null_count, "
                            f"COUNT(DISTINCT {ident}) AS distinct_count, "
                            f"MIN({ident}) AS min_val, "
                            f"MAX({ident}) AS max_val, "
                            f"AVG({ident}::DOUBLE PRECISION) AS avg_val "
                            f"FROM {qualified_table}"
                        )
                    ).mappings().one()
                    non_null = int(agg["non_null_count"] or 0)
                    stat_entry = {
                        "name": col["name"],
                        "type": col["type"],
                        "numeric": True,
                        "non_null_count": non_null,
                        "missing_count": max(0, total_rows - non_null),
                        "distinct_count": int(agg["distinct_count"] or 0),
                        "min": _json_safe_value(agg["min_val"]),
                        "max": _json_safe_value(agg["max_val"]),
                        "mean": round(float(agg["avg_val"]), 4)
                        if agg["avg_val"] is not None
                        else None,
                    }
                else:
                    agg = connection.execute(
                        text(
                            f"SELECT COUNT({ident}) AS non_null_count, "
                            f"COUNT(DISTINCT {ident}) AS distinct_count "
                            f"FROM {qualified_table}"
                        )
                    ).mappings().one()
                    non_null = int(agg["non_null_count"] or 0)
                    distinct_count = int(agg["distinct_count"] or 0)
                    stat_entry = {
                        "name": col["name"],
                        "type": col["type"],
                        "numeric": False,
                        "non_null_count": non_null,
                        "missing_count": max(0, total_rows - non_null),
                        "distinct_count": distinct_count,
                        "min": None,
                        "max": None,
                        "mean": None,
                    }

                    if 1 <= distinct_count <= 25 and len(categorical_charts) < 3:
                        top_rows = connection.execute(
                            text(
                                f"SELECT CAST({ident} AS TEXT) AS label, COUNT(*) AS count "
                                f"FROM {qualified_table} "
                                f"WHERE {ident} IS NOT NULL "
                                f"GROUP BY {ident} "
                                f"ORDER BY count DESC, label ASC "
                                f"LIMIT :limit"
                            ),
                            {"limit": top_values_limit},
                        ).mappings().all()
                        if top_rows:
                            categorical_charts.append(
                                {
                                    "column": col["name"],
                                    "items": [
                                        {"label": row["label"], "count": int(row["count"])}
                                        for row in top_rows
                                    ],
                                }
                            )

                column_stats.append(stat_entry)
        finally:
            connection.rollback()

    return {
        "schema": schema,
        "table_name": table_name,
        "total_rows": total_rows,
        "column_count": len(columns_meta),
        "columns": column_stats,
        "categorical_charts": categorical_charts,
    }
