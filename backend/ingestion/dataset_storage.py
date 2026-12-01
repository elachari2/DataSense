
"""PostgreSQL storage for user-uploaded datasets."""

from pathlib import Path
from uuid import uuid4

import pandas as pd
from sqlalchemy import inspect, text

from src.db import get_engine


SCHEMA_NAME = "user_datasets"
METADATA_TABLE = "dataset_metadata"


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


def store_dataset(data: pd.DataFrame, filename: str) -> dict:
    """
    Store an uploaded dataset in PostgreSQL.

    Each dataset receives a unique table name.
    The latest successfully imported dataset becomes active.
    """

    _validate_dataset(data, filename)

    dataset_id = uuid4().hex
    table_name = f"dataset_{dataset_id}"

    engine = get_engine()

    with engine.begin() as connection:
        _ensure_storage(connection)

        # Store the dataset in its own PostgreSQL table.
        data.to_sql(
            name=table_name,
            con=connection,
            schema=SCHEMA_NAME,
            if_exists="fail",
            index=False,
            chunksize=1000,
            method="multi",
        )

        # Deactivate the previously selected dataset.
        connection.execute(
            text(f"""
                UPDATE {SCHEMA_NAME}.{METADATA_TABLE}
                SET is_active = FALSE
                WHERE is_active = TRUE
            """)
        )

        # Register the newly imported dataset.
        connection.execute(
            text(f"""
                INSERT INTO {SCHEMA_NAME}.{METADATA_TABLE}
                (
                    dataset_id,
                    original_filename,
                    table_name,
                    row_count,
                    column_count,
                    is_active
                )
                VALUES (
                    :dataset_id,
                    :filename,
                    :table_name,
                    :row_count,
                    :column_count,
                    TRUE
                )
            """),
            {
                "dataset_id": dataset_id,
                "filename": Path(filename).name,
                "table_name": table_name,
                "row_count": len(data),
                "column_count": len(data.columns),
            },
        )

    return {
        "dataset_id": dataset_id,
        "original_filename": Path(filename).name,
        "table_name": table_name,
        "schema": SCHEMA_NAME,
        "row_count": len(data),
        "column_count": len(data.columns),
        "is_active": True,
    }


def get_active_dataset() -> dict | None:
    """Return metadata for the currently active dataset."""

    engine = get_engine()

    if not inspect(engine).has_table(METADATA_TABLE, schema=SCHEMA_NAME):
        return None

    with engine.connect() as connection:
        result = connection.execute(
            text(f"""
                SELECT *
                FROM {SCHEMA_NAME}.{METADATA_TABLE}
                WHERE is_active = TRUE
                LIMIT 1
            """)
        ).mappings().first()

    return dict(result) if result else None


def list_datasets() -> list[dict]:
    """Return all imported datasets, newest first."""

    engine = get_engine()

    if not inspect(engine).has_table(METADATA_TABLE, schema=SCHEMA_NAME):
        return []

    with engine.connect() as connection:
        results = connection.execute(
            text(f"""
                SELECT *
                FROM {SCHEMA_NAME}.{METADATA_TABLE}
                ORDER BY imported_at DESC
            """)
        ).mappings().all()

    return [dict(row) for row in results]
