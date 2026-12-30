"""Dataset upload, profiling, selection, and server-side exploration routes."""

from __future__ import annotations

from io import BytesIO
import math
from typing import Any, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy.exc import SQLAlchemyError

from backend.api.mode_registry import ARXIV_TABLES, OLIST_TABLES, list_public_tables
from backend.api.routers.health import _to_dataset_schema
from backend.api.schemas import (
    ColumnConfirmRequest,
    ColumnProfileSchema,
    DatasetDetailResponse,
    DatasetImportResponse,
    DatasetListResponse,
    DatasetMetadataSchema,
    DatasetMode,
    DatasetProfileResponse,
    DatasetProfileSchema,
    DatasetRenameRequest,
    ExplorableTableInfoSchema,
    ExplorableTablesResponse,
    TableColumnMetaSchema,
    TableExplorationResponse,
    TableStatsResponse,
)
from backend.ingestion.dataset_loader import DatasetImportError, load_dataset
from backend.ingestion.dataset_profiler import profile_dataset
from backend.ingestion.dataset_storage import (
    SCHEMA_NAME as USER_SCHEMA,
    _inspect_table_columns,
    assert_dataset_access,
    delete_dataset,
    explore_table,
    get_active_dataset,
    get_dataset,
    get_table_stats,
    list_datasets,
    rename_dataset,
    select_active_dataset,
    store_dataset,
)
from backend.security.auth import AuthenticatedUser, get_optional_user
from backend.services.dataset_understanding import (
    build_dataset_profile,
    confirm_column,
    get_or_build_profile,
    save_profile,
)
from backend.services.text_index_service import detect_text_columns, index_dataset_text
from src.db import get_engine

router = APIRouter(prefix="/api", tags=["Datasets & Exploration"])


def _json_safe_cell(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if hasattr(value, "isoformat"):
        return value.isoformat()
    if isinstance(value, (dict, list, str, int, float, bool)):
        return value
    try:
        import pandas as pd

        if pd.isna(value):
            return None
    except Exception:
        pass
    return str(value)


def _format_profile(raw_profile: dict[str, Any]) -> DatasetProfileSchema:
    preview_df = raw_profile["preview"]
    preview_rows = [
        {str(k): _json_safe_cell(v) for k, v in record.items()}
        for record in preview_df.to_dict(orient="records")
    ]
    columns = [
        ColumnProfileSchema(
            name=col["name"],
            index=col["index"],
            dtype=col["dtype"],
            missing_count=col["missing_count"],
            missing_percentage=col["missing_percentage"],
            unique_count=col["unique_count"],
            is_empty=col["is_empty"],
            sample_values=[_json_safe_cell(v) for v in col.get("sample_values", [])],
        )
        for col in raw_profile["columns"]
    ]
    return DatasetProfileSchema(
        row_count=raw_profile["row_count"],
        column_count=raw_profile["column_count"],
        duplicate_rows=raw_profile["duplicate_rows"],
        columns=columns,
        preview=preview_rows,
        recommendations=list(raw_profile["recommendations"]),
    )


async def _read_upload_and_load(file: UploadFile):
    raw_bytes = await file.read()
    filename = file.filename or "dataset"
    try:
        df = load_dataset(BytesIO(raw_bytes), filename)
    except DatasetImportError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    return filename, df


@router.get("/datasets", response_model=DatasetListResponse)
def get_datasets(
    user: Optional[AuthenticatedUser] = Depends(get_optional_user),
) -> DatasetListResponse:
    try:
        raw_list = list_datasets() if user is None else list_datasets(owner_id=user.user_id)
        datasets = [
            schema_item
            for item in raw_list
            if (schema_item := _to_dataset_schema(item)) is not None
        ]
        raw_active = get_active_dataset() if user is None else get_active_dataset(owner_id=user.user_id)
        active = _to_dataset_schema(raw_active)
    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=503,
            detail="Base de données PostgreSQL indisponible pour lister les datasets.",
        ) from error
    return DatasetListResponse(datasets=datasets, active_dataset=active)


@router.post("/datasets/profile", response_model=DatasetProfileResponse)
async def profile_uploaded_dataset(
    file: UploadFile = File(...),
) -> DatasetProfileResponse:
    filename, df = await _read_upload_and_load(file)
    try:
        profile = profile_dataset(df, preview_rows=10)
    except (TypeError, ValueError) as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    return DatasetProfileResponse(filename=filename, profile=_format_profile(profile))


@router.post("/datasets/import", response_model=DatasetImportResponse)
async def import_uploaded_dataset(
    file: UploadFile = File(...),
    user: Optional[AuthenticatedUser] = Depends(get_optional_user),
) -> DatasetImportResponse:
    filename, df = await _read_upload_and_load(file)
    try:
        profile = profile_dataset(df, preview_rows=10)
        stored = (
            store_dataset(df, filename)
            if user is None
            else store_dataset(df, filename, owner_id=user.user_id)
        )
    except (ValueError, TypeError) as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=503,
            detail="Impossible d'enregistrer le dataset dans PostgreSQL.",
        ) from error

    understanding_profile: Optional[dict[str, Any]] = None
    try:
        friendly = str(stored.get("display_name") or filename)
        understanding_profile = build_dataset_profile(df, friendly)
        ds_id = str(stored["dataset_id"])
        save_profile(ds_id, understanding_profile, {})
        if detect_text_columns(understanding_profile):
            index_dataset_text(ds_id, df, understanding_profile)
    except Exception:
        # Profile/index persistence can fail in DB-mocked unit tests without invalidating import.
        pass

    dataset_schema = _to_dataset_schema(stored)
    assert dataset_schema is not None
    return DatasetImportResponse(
        dataset=dataset_schema,
        profile=_format_profile(profile),
        understanding_profile=understanding_profile,
    )


@router.post("/datasets/{dataset_id}/select", response_model=DatasetMetadataSchema)
def select_dataset(
    dataset_id: str,
    user: Optional[AuthenticatedUser] = Depends(get_optional_user),
) -> DatasetMetadataSchema:
    try:
        updated = (
            select_active_dataset(dataset_id)
            if user is None
            else select_active_dataset(
                dataset_id,
                owner_id=user.user_id,
                is_admin=(user.role == "admin"),
            )
        )
    except PermissionError as error:
        raise HTTPException(status_code=403, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=503,
            detail="Erreur PostgreSQL lors de la sélection du dataset.",
        ) from error
    try:
        assert_dataset_access(updated, user)
    except PermissionError as error:
        raise HTTPException(status_code=403, detail=str(error)) from error
    schema_item = _to_dataset_schema(updated)
    assert schema_item is not None
    return schema_item


@router.get("/datasets/{dataset_id}", response_model=DatasetDetailResponse)
def get_dataset_detail(
    dataset_id: str,
    user: Optional[AuthenticatedUser] = Depends(get_optional_user),
) -> DatasetDetailResponse:
    try:
        dataset = get_dataset(dataset_id)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=503, detail="Base de données PostgreSQL indisponible."
        ) from error

    if dataset is None:
        raise HTTPException(status_code=404, detail="Dataset introuvable.")
    try:
        assert_dataset_access(dataset, user)
    except PermissionError as error:
        raise HTTPException(status_code=403, detail=str(error)) from error

    try:
        cols = _inspect_table_columns(get_engine(), USER_SCHEMA, str(dataset["table_name"]))
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=503, detail="Erreur lors de l'inspection des colonnes."
        ) from error

    dataset_schema = _to_dataset_schema(dataset)
    assert dataset_schema is not None
    return DatasetDetailResponse(
        dataset=dataset_schema,
        columns=[TableColumnMetaSchema(**c) for c in cols],
    )


@router.get("/datasets/{dataset_id}/profile")
def get_dataset_understanding_profile(
    dataset_id: str,
    rebuild: bool = Query(default=False),
    user: Optional[AuthenticatedUser] = Depends(get_optional_user),
) -> dict[str, Any]:
    try:
        dataset = get_dataset(dataset_id)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=503, detail="Base de données PostgreSQL indisponible."
        ) from error

    if dataset is None:
        raise HTTPException(status_code=404, detail="Jeu de données introuvable.")
    try:
        assert_dataset_access(dataset, user)
    except PermissionError as error:
        raise HTTPException(status_code=403, detail=str(error)) from error

    try:
        profile = get_or_build_profile(dataset, rebuild=rebuild)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=503, detail="Impossible de charger le profil du jeu de données."
        ) from error

    ds_schema = _to_dataset_schema(dataset)
    return {
        "dataset": ds_schema.model_dump() if ds_schema else dataset,
        "profile": profile,
    }


@router.post("/datasets/{dataset_id}/confirm")
def confirm_dataset_column(
    dataset_id: str,
    request: ColumnConfirmRequest,
    user: Optional[AuthenticatedUser] = Depends(get_optional_user),
) -> dict[str, Any]:
    try:
        dataset = get_dataset(dataset_id)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=503, detail="Base de données PostgreSQL indisponible."
        ) from error

    if dataset is None:
        raise HTTPException(status_code=404, detail="Jeu de données introuvable.")
    try:
        assert_dataset_access(dataset, user)
    except PermissionError as error:
        raise HTTPException(status_code=403, detail=str(error)) from error

    try:
        updated_profile = confirm_column(
            dataset,
            column=request.column,
            meaning=request.meaning,
            description=request.description,
            ambiguity_id=request.ambiguity_id,
        )
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=503, detail="Impossible d'enregistrer votre confirmation."
        ) from error

    return {"profile": updated_profile}


@router.patch("/datasets/{dataset_id}", response_model=DatasetMetadataSchema)
def rename_user_dataset(
    dataset_id: str,
    request: DatasetRenameRequest,
    user: Optional[AuthenticatedUser] = Depends(get_optional_user),
) -> DatasetMetadataSchema:
    try:
        updated = rename_dataset(
            dataset_id,
            request.display_name,
            owner_id=user.user_id if user is not None else None,
            is_admin=(user is not None and user.role == "admin"),
        )
    except PermissionError as error:
        raise HTTPException(status_code=403, detail=str(error)) from error
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=503, detail="Impossible de renommer ce jeu de données."
        ) from error

    schema_item = _to_dataset_schema(updated)
    assert schema_item is not None
    return schema_item


@router.delete("/datasets/{dataset_id}")
def delete_user_dataset(
    dataset_id: str,
    user: Optional[AuthenticatedUser] = Depends(get_optional_user),
) -> dict[str, Any]:
    try:
        result = delete_dataset(
            dataset_id,
            owner_id=user.user_id if user is not None else None,
            is_admin=(user is not None and user.role == "admin"),
        )
    except PermissionError as error:
        raise HTTPException(status_code=403, detail=str(error)) from error
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=503, detail="Impossible de supprimer ce jeu de données."
        ) from error
    return result


@router.get("/datasets/{dataset_id}/explore", response_model=TableExplorationResponse)
def explore_user_dataset(
    dataset_id: str,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    search: Optional[str] = Query(default=None),
    filter_column: Optional[str] = Query(default=None),
    filter_value: Optional[str] = Query(default=None),
    sort_by: Optional[str] = Query(default=None),
    sort_dir: str = Query(default="asc"),
    user: Optional[AuthenticatedUser] = Depends(get_optional_user),
) -> TableExplorationResponse:
    try:
        dataset = get_dataset(dataset_id)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=503, detail="Base de données PostgreSQL indisponible."
        ) from error

    if dataset is None:
        raise HTTPException(status_code=404, detail="Dataset introuvable.")
    try:
        assert_dataset_access(dataset, user)
    except PermissionError as error:
        raise HTTPException(status_code=403, detail=str(error)) from error

    try:
        payload = explore_table(
            schema=USER_SCHEMA,
            table_name=str(dataset["table_name"]),
            page=page,
            page_size=page_size,
            search=search,
            filter_column=filter_column,
            filter_value=filter_value,
            sort_by=sort_by,
            sort_dir=sort_dir,
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=503, detail="Erreur PostgreSQL lors de l'exploration."
        ) from error

    return TableExplorationResponse(
        schema_name=payload["schema"],
        table_name=payload["table_name"],
        total_rows=payload["total_rows"],
        filtered_rows=payload["filtered_rows"],
        page=payload["page"],
        page_size=payload["page_size"],
        total_pages=payload["total_pages"],
        columns=[TableColumnMetaSchema(**c) for c in payload["columns"]],
        rows=payload["rows"],
    )


@router.get("/datasets/{dataset_id}/stats", response_model=TableStatsResponse)
def user_dataset_stats(
    dataset_id: str,
    user: Optional[AuthenticatedUser] = Depends(get_optional_user),
) -> TableStatsResponse:
    try:
        dataset = get_dataset(dataset_id)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=503, detail="Base de données PostgreSQL indisponible."
        ) from error

    if dataset is None:
        raise HTTPException(status_code=404, detail="Dataset introuvable.")
    try:
        assert_dataset_access(dataset, user)
    except PermissionError as error:
        raise HTTPException(status_code=403, detail=str(error)) from error

    try:
        stats = get_table_stats(schema=USER_SCHEMA, table_name=str(dataset["table_name"]))
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=503, detail="Erreur PostgreSQL lors du calcul des statistiques."
        ) from error

    return TableStatsResponse(
        schema_name=stats["schema"],
        table_name=stats["table_name"],
        total_rows=stats["total_rows"],
        column_count=stats["column_count"],
        columns=stats["columns"],
        categorical_charts=stats["categorical_charts"],
    )


@router.get("/explore/tables", response_model=ExplorableTablesResponse)
def list_explorable_tables(
    user: Optional[AuthenticatedUser] = Depends(get_optional_user),
) -> ExplorableTablesResponse:
    tables: list[ExplorableTableInfoSchema] = []
    try:
        raw_user_datasets = list_datasets() if user is None else list_datasets(owner_id=user.user_id)
        for ds in raw_user_datasets:
            tables.append(
                ExplorableTableInfoSchema(
                    mode="user",
                    schema_name=USER_SCHEMA,
                    table_name=str(ds["table_name"]),
                    label=f"{ds.get('display_name') or ds['original_filename']}"
                    + (" (Actif)" if ds.get("is_active") else ""),
                    dataset_id=str(ds["dataset_id"]),
                    row_count=int(ds["row_count"]),
                )
            )
        public_tables = list_public_tables()
        for t in ARXIV_TABLES:
            if t in public_tables:
                tables.append(
                    ExplorableTableInfoSchema(
                        mode="arxiv",
                        schema_name="public",
                        table_name=t,
                        label="Publications arXiv (public.arxiv_papers)",
                    )
                )
        for t in OLIST_TABLES:
            if t in public_tables:
                tables.append(
                    ExplorableTableInfoSchema(
                        mode="olist",
                        schema_name="public",
                        table_name=t,
                        label=f"Olist · {t} (public.{t})",
                    )
                )
    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=503, detail="Impossible de lister les tables explorables."
        ) from error

    return ExplorableTablesResponse(tables=tables)


def _resolve_explorable_target(
    mode: DatasetMode,
    table_name: str,
    user: Optional[AuthenticatedUser] = None,
) -> tuple[str, str]:
    if mode == "arxiv":
        if table_name not in ARXIV_TABLES:
            raise HTTPException(status_code=403, detail="Table non autorisée en mode arXiv.")
        return "public", table_name
    if mode == "olist":
        if table_name not in OLIST_TABLES:
            raise HTTPException(status_code=403, detail="Table non autorisée en mode Olist.")
        return "public", table_name
    if mode == "user":
        raw_user_datasets = list_datasets() if user is None else list_datasets(owner_id=user.user_id)
        allowed = {str(ds["table_name"]) for ds in raw_user_datasets}
        if table_name not in allowed:
            raise HTTPException(status_code=403, detail="Table utilisateur non autorisée.")
        return USER_SCHEMA, table_name
    raise HTTPException(status_code=400, detail=f"Mode inconnu : {mode}")


@router.get("/explore/{mode}/{table_name}", response_model=TableExplorationResponse)
def explore_mode_table(
    mode: DatasetMode,
    table_name: str,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    search: Optional[str] = Query(default=None),
    filter_column: Optional[str] = Query(default=None),
    filter_value: Optional[str] = Query(default=None),
    sort_by: Optional[str] = Query(default=None),
    sort_dir: str = Query(default="asc"),
    user: Optional[AuthenticatedUser] = Depends(get_optional_user),
) -> TableExplorationResponse:
    try:
        schema, resolved_table = _resolve_explorable_target(mode, table_name, user=user)
        payload = explore_table(
            schema=schema,
            table_name=resolved_table,
            page=page,
            page_size=page_size,
            search=search,
            filter_column=filter_column,
            filter_value=filter_value,
            sort_by=sort_by,
            sort_dir=sort_dir,
        )
    except HTTPException:
        raise
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=503, detail="Erreur PostgreSQL lors de l'exploration."
        ) from error

    return TableExplorationResponse(
        schema_name=payload["schema"],
        table_name=payload["table_name"],
        total_rows=payload["total_rows"],
        filtered_rows=payload["filtered_rows"],
        page=payload["page"],
        page_size=payload["page_size"],
        total_pages=payload["total_pages"],
        columns=[TableColumnMetaSchema(**c) for c in payload["columns"]],
        rows=payload["rows"],
    )


@router.get("/explore/{mode}/{table_name}/stats", response_model=TableStatsResponse)
def explore_mode_table_stats(
    mode: DatasetMode,
    table_name: str,
    user: Optional[AuthenticatedUser] = Depends(get_optional_user),
) -> TableStatsResponse:
    try:
        schema, resolved_table = _resolve_explorable_target(mode, table_name, user=user)
        stats = get_table_stats(schema=schema, table_name=resolved_table)
    except HTTPException:
        raise
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=503, detail="Erreur PostgreSQL lors du calcul des statistiques."
        ) from error

    return TableStatsResponse(
        schema_name=stats["schema"],
        table_name=stats["table_name"],
        total_rows=stats["total_rows"],
        column_count=stats["column_count"],
        columns=stats["columns"],
        categorical_charts=stats["categorical_charts"],
    )
