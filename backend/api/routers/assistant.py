"""Assistant, NL2SQL orchestration, and SQL validation routes."""

from __future__ import annotations

import math
from typing import Any, Literal

from fastapi import APIRouter, HTTPException
import pandas as pd
from sqlalchemy.exc import SQLAlchemyError

from backend.api.mode_registry import (
    ARXIV_TABLES,
    OLIST_TABLES,
    build_orchestrator_for_mode,
    list_public_tables,
    resolve_mode_config,
)
from backend.api.schemas import (
    AssistantAskRequest,
    AssistantAskResponse,
    AssistantModeInfoSchema,
    AssistantModesResponse,
    ChartSuggestionSchema,
    SchemaLinkingSummarySchema,
    SemanticPaperSchema,
    SQLValidateRequest,
    SQLValidateResponse,
)
from backend.config.settings import get_settings
from backend.database.query_executor import QueryExecutor
from backend.ingestion.dataset_storage import get_active_dataset
from backend.services.dataset_context import DatasetContext
from backend.services.schema_linking import SchemaInspector

router = APIRouter(prefix="/api", tags=["AI Assistant & NL2SQL"])


def _json_safe_value(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if hasattr(value, "isoformat"):
        return value.isoformat()
    if isinstance(value, (dict, list, str, int, float, bool)):
        return value
    try:
        if pd.isna(value):
            return None
    except Exception:
        pass
    return str(value)


def _compute_chart_suggestion(data: pd.DataFrame | None) -> ChartSuggestionSchema | None:
    if data is None or len(data) < 2:
        return None

    numeric_columns = [
        str(col)
        for col in data.columns
        if pd.api.types.is_numeric_dtype(data[col])
        and not pd.api.types.is_bool_dtype(data[col])
    ]
    date_columns = [
        str(col)
        for col in data.columns
        if pd.api.types.is_datetime64_any_dtype(data[col])
    ]
    categorical_columns = [
        str(col)
        for col in data.columns
        if str(col) not in numeric_columns
        and str(col) not in date_columns
        and data[col].nunique(dropna=True) <= 30
    ]

    chart_types: list[Literal["bar", "line", "scatter"]] = []
    if categorical_columns and numeric_columns:
        chart_types.append("bar")
    if date_columns and numeric_columns:
        chart_types.append("line")
    if len(numeric_columns) >= 2:
        chart_types.append("scatter")

    if not chart_types:
        return ChartSuggestionSchema(
            supported=False,
            chart_types=[],
            numeric_columns=numeric_columns,
            categorical_columns=categorical_columns,
            date_columns=date_columns,
        )

    recommended = chart_types[0]
    if recommended == "bar":
        x_col, y_col = categorical_columns[0], numeric_columns[0]
    elif recommended == "line":
        x_col, y_col = date_columns[0], numeric_columns[0]
    else:
        x_col, y_col = numeric_columns[0], numeric_columns[1]

    return ChartSuggestionSchema(
        supported=True,
        chart_types=chart_types,
        recommended_type=recommended,
        x_column=x_col,
        y_column=y_col,
        numeric_columns=numeric_columns,
        categorical_columns=categorical_columns,
        date_columns=date_columns,
    )


@router.get("/assistant/modes", response_model=AssistantModesResponse)
def get_assistant_modes() -> AssistantModesResponse:
    settings = get_settings()
    default_mode = DatasetContext.from_settings(settings).mode
    try:
        public_tables = list_public_tables()
        active_user = get_active_dataset()
    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=503, detail="Impossible de vérifier les modes disponibles."
        ) from error

    arxiv_available = all(t in public_tables for t in ARXIV_TABLES)
    olist_tables_present = [t for t in OLIST_TABLES if t in public_tables]
    olist_available = len(olist_tables_present) > 0

    modes = [
        AssistantModeInfoSchema(
            mode="arxiv",
            label="Publications arXiv",
            description="Analyse SQL de public.arxiv_papers et recherche sémantique pgvector des résumés.",
            available=arxiv_available,
            tables=list(ARXIV_TABLES) if arxiv_available else [],
            supports_semantic_search=True,
            example_questions=[
                "Combien de publications ont été mises à jour en 2020 ?",
                "Quels articles traitent des réseaux neuronaux et des transformeurs ?",
                "Quelles sont les 5 catégories arXiv les plus fréquentes ?",
            ],
        ),
        AssistantModeInfoSchema(
            mode="olist",
            label="Olist E-commerce",
            description="Analyse relationnelle multi-tables des commandes, paiements, clients et avis Olist.",
            available=olist_available,
            tables=olist_tables_present,
            supports_semantic_search=False,
            example_questions=[
                "Combien de commandes ont été passées au total ?",
                "Quel est le montant total des paiements par type de paiement ?",
                "Quels sont les 5 états ayant le plus de clients ?",
            ],
        ),
        AssistantModeInfoSchema(
            mode="user",
            label="Dataset Utilisateur",
            description="Interrogation NL2SQL sécurisée du dataset CSV/JSON actif dans user_datasets.",
            available=active_user is not None,
            tables=[str(active_user["table_name"])] if active_user else [],
            supports_semantic_search=False,
            active_dataset_id=str(active_user["dataset_id"]) if active_user else None,
            active_dataset_name=str(active_user["original_filename"]) if active_user else None,
            example_questions=[
                "Combien de lignes contient ce dataset ?",
                "Affiche les 10 premières lignes du dataset.",
                "Donne le nombre de valeurs distinctes par colonne principale.",
            ],
        ),
    ]
    return AssistantModesResponse(default_mode=default_mode, modes=modes)


@router.post("/assistant/ask", response_model=AssistantAskResponse)
def ask_assistant(request: AssistantAskRequest) -> AssistantAskResponse:
    try:
        resolved = resolve_mode_config(
            request.mode,
            dataset_id=request.dataset_id,
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=503, detail="Base de données PostgreSQL indisponible."
        ) from error

    orchestrator = build_orchestrator_for_mode(resolved)
    response = orchestrator.process_question(request.question, execute=request.execute)

    exec_result = response.execution_result
    columns = list(exec_result.column_names) if exec_result else []
    rows = (
        [
            {str(k): _json_safe_value(v) for k, v in record.items()}
            for record in exec_result.data.to_dict(orient="records")
        ]
        if exec_result and exec_result.data is not None
        else []
    )
    chart_suggestion = (
        _compute_chart_suggestion(exec_result.data)
        if exec_result and exec_result.success
        else None
    )

    schema_linking = None
    if response.schema_linking is not None:
        schema_linking = SchemaLinkingSummarySchema(
            relevant_tables=list(response.schema_linking.relevant_tables),
            relevant_columns=dict(response.schema_linking.relevant_columns),
            relevant_relationships=list(response.schema_linking.relevant_relationships),
            detected_operations=list(response.schema_linking.detected_operations),
        )

    semantic_results = [
        SemanticPaperSchema(**paper) for paper in (response.semantic_results or [])
    ]

    return AssistantAskResponse(
        question=response.question,
        mode=resolved.mode,
        status=response.status,
        intent=response.intent,
        answer=response.answer,
        explanation=response.explanation,
        sql=response.sql,
        is_valid_sql=response.is_valid_sql,
        columns=columns,
        rows=rows,
        row_count=exec_result.row_count if exec_result else 0,
        execution_time_seconds=exec_result.execution_time_seconds if exec_result else 0.0,
        llm_duration_seconds=response.llm_duration_seconds,
        total_duration_seconds=response.total_duration_seconds,
        schema_linking=schema_linking,
        semantic_results=semantic_results,
        chart_suggestion=chart_suggestion,
        error_code=response.error_code,
        error_message=response.error_message,
        provider_status=response.provider_status,
    )


@router.post("/nl2sql/validate", response_model=SQLValidateResponse)
def validate_sql_endpoint(request: SQLValidateRequest) -> SQLValidateResponse:
    try:
        resolved = resolve_mode_config(request.mode, dataset_id=request.dataset_id)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=503, detail="Base de données PostgreSQL indisponible."
        ) from error

    executor = QueryExecutor(
        settings=resolved.settings,
        schema_inspector=SchemaInspector(),
    )
    validation = executor.validate_query(
        request.sql,
        dataset_context=resolved.dataset_context,
    )
    return SQLValidateResponse(
        valid=validation.valid,
        sql=validation.sql,
        statement_count=validation.statement_count,
        result_limit=validation.result_limit,
        limit_applied=validation.limit_applied,
        error_code=validation.error_code.value if validation.error_code else None,
        error_message=validation.error_message,
        referenced_tables=list(validation.referenced_tables),
    )
