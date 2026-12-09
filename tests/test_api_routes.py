"""FastAPI endpoint tests using mocked database/service dependencies."""

from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock

from fastapi.testclient import TestClient
import pandas as pd

from backend.api.main import create_app
from backend.api.mode_registry import ResolvedModeConfig
from backend.api.schemas import SemanticReadinessSchema
from backend.config.settings import DatabaseSettings, LLMSettings, Settings
from backend.database.query_executor import QueryResult
from backend.services.dataset_context import DatasetContext
from backend.services.nl2sql_service import NL2SQLResponse
from backend.services.schema_linking import SchemaLinkingResult
from backend.services.semantic_search_service import SemanticSearchReadiness


def _client():
    return TestClient(create_app())


def test_health_and_system_status_hide_secrets(monkeypatch):
    monkeypatch.setattr("backend.api.routers.health.test_connection", lambda: ("PostgreSQL 16", True))
    monkeypatch.setattr(
        "backend.api.routers.health._database_metrics",
        lambda: {
            "connected": True,
            "postgres_version": "PostgreSQL 16.16",
            "pgvector": True,
            "public_tables": {"arxiv_papers", "orders", "customers"},
            "arxiv_count": 682,
            "olist_order_count": 99441,
            "olist_customer_count": 99441,
        },
    )
    monkeypatch.setattr(
        "backend.api.routers.health._safe_user_datasets",
        lambda: ([], None),
    )
    monkeypatch.setattr(
        "backend.api.routers.health._semantic_snapshot",
        lambda: SemanticReadinessSchema(
            ready=True,
            table_exists=True,
            has_embeddings=True,
            embedding_dimension=384,
            embedding_count=682,
            model_name="paraphrase-multilingual-MiniLM-L12-v2",
        ),
    )
    monkeypatch.setattr(
        "backend.api.routers.health.get_settings",
        lambda: Settings(
            db=DatabaseSettings(password="super-secret-db-pass"),
            llm=LLMSettings(api_key="super-secret-api-key"),
        ),
    )

    client = _client()
    health_res = client.get("/api/health")
    assert health_res.status_code == 200
    assert health_res.json()["status"] == "ok"
    assert health_res.json()["pgvector_enabled"] is True

    status_res = client.get("/api/system/status")
    assert status_res.status_code == 200
    payload = status_res.json()
    assert payload["llm_configured"] is True
    assert payload["arxiv_paper_count"] == 682
    assert "super-secret-api-key" not in status_res.text
    assert "super-secret-db-pass" not in status_res.text

    dash_res = client.get("/api/dashboard")
    assert dash_res.status_code == 200
    dash = dash_res.json()
    assert dash["arxiv_paper_count"] == 682
    assert dash["olist_available"] is True
    assert "arxiv" in dash["available_modes"]
    assert "olist" in dash["available_modes"]


def test_profile_and_import_csv_and_json_endpoints(monkeypatch):
    client = _client()

    # Profile CSV
    csv_res = client.post(
        "/api/datasets/profile",
        files={"file": ("sample.csv", b"name,amount\nAlice,10\nBob,20\n", "text/csv")},
    )
    assert csv_res.status_code == 200
    assert csv_res.json()["profile"]["row_count"] == 2
    assert csv_res.json()["profile"]["column_count"] == 2

    # Reject unsupported format
    bad_res = client.post(
        "/api/datasets/profile",
        files={"file": ("sample.xlsx", b"binary", "application/octet-stream")},
    )
    assert bad_res.status_code == 400

    # Import JSON
    monkeypatch.setattr(
        "backend.api.routers.datasets.store_dataset",
        lambda df, filename: {
            "dataset_id": "a" * 32,
            "original_filename": filename,
            "table_name": "dataset_" + "a" * 32,
            "schema": "user_datasets",
            "row_count": len(df),
            "column_count": len(df.columns),
            "is_active": True,
        },
    )
    json_res = client.post(
        "/api/datasets/import",
        files={
            "file": (
                "products.json",
                b'[{"id":1,"name":"Laptop"},{"id":2,"name":"Mouse"}]',
                "application/json",
            )
        },
    )
    assert json_res.status_code == 200
    assert json_res.json()["dataset"]["original_filename"] == "products.json"
    assert json_res.json()["dataset"]["is_active"] is True


def test_select_explore_and_stats_dataset_endpoints(monkeypatch):
    ds_id = "b" * 32
    ds_meta = {
        "dataset_id": ds_id,
        "original_filename": "sales.csv",
        "table_name": f"dataset_{ds_id}",
        "row_count": 2,
        "column_count": 2,
        "imported_at": datetime(2026, 12, 8, tzinfo=timezone.utc),
        "is_active": True,
    }
    monkeypatch.setattr("backend.api.routers.datasets.select_active_dataset", lambda _id: ds_meta)
    monkeypatch.setattr("backend.api.routers.datasets.get_dataset", lambda _id: ds_meta)
    monkeypatch.setattr(
        "backend.api.routers.datasets.explore_table",
        lambda **kwargs: {
            "schema": "user_datasets",
            "table_name": f"dataset_{ds_id}",
            "total_rows": 2,
            "filtered_rows": 2,
            "page": kwargs["page"],
            "page_size": kwargs["page_size"],
            "total_pages": 1,
            "columns": [
                {"name": "item", "type": "TEXT", "nullable": True, "numeric": False},
                {"name": "price", "type": "BIGINT", "nullable": True, "numeric": True},
            ],
            "rows": [{"item": "A", "price": 10}, {"item": "B", "price": 20}],
        },
    )
    monkeypatch.setattr(
        "backend.api.routers.datasets.get_table_stats",
        lambda **kwargs: {
            "schema": "user_datasets",
            "table_name": f"dataset_{ds_id}",
            "total_rows": 2,
            "column_count": 2,
            "columns": [
                {
                    "name": "item",
                    "type": "TEXT",
                    "numeric": False,
                    "non_null_count": 2,
                    "missing_count": 0,
                    "distinct_count": 2,
                    "min": None,
                    "max": None,
                    "mean": None,
                },
                {
                    "name": "price",
                    "type": "BIGINT",
                    "numeric": True,
                    "non_null_count": 2,
                    "missing_count": 0,
                    "distinct_count": 2,
                    "min": 10,
                    "max": 20,
                    "mean": 15.0,
                },
            ],
            "categorical_charts": [
                {"column": "item", "items": [{"label": "A", "count": 1}, {"label": "B", "count": 1}]}
            ],
        },
    )

    client = _client()
    assert client.post(f"/api/datasets/{ds_id}/select").status_code == 200
    exp_res = client.get(f"/api/datasets/{ds_id}/explore?page=1&page_size=25")
    assert exp_res.status_code == 200
    assert exp_res.json()["rows"][0]["item"] == "A"

    stats_res = client.get(f"/api/datasets/{ds_id}/stats")
    assert stats_res.status_code == 200
    assert stats_res.json()["columns"][1]["mean"] == 15.0

    # Forbidden table in mode explorer
    forbidden = client.get("/api/explore/arxiv/pg_authid")
    assert forbidden.status_code == 403


def test_assistant_ask_and_sql_validate_endpoints(monkeypatch):
    settings = Settings(db=DatabaseSettings(allowed_query_tables=("arxiv_papers",)))
    resolved = ResolvedModeConfig(
        mode="arxiv",
        settings=settings,
        dataset_context=DatasetContext.from_settings(settings),
    )
    monkeypatch.setattr("backend.api.routers.assistant.resolve_mode_config", lambda *a, **kw: resolved)

    df = pd.DataFrame({"category": ["cs.AI", "cs.LG"], "paper_count": [120, 95]})
    fake_orchestrator = MagicMock()
    fake_orchestrator.process_question.return_value = NL2SQLResponse(
        question="Top categories?",
        status="success",
        intent="sql",
        sql="SELECT category, COUNT(*) AS paper_count FROM public.arxiv_papers LIMIT 100",
        is_valid_sql=True,
        answer="cs.AI et cs.LG dominent.",
        execution_result=QueryResult(
            sql="SELECT category, COUNT(*) AS paper_count FROM public.arxiv_papers LIMIT 100",
            success=True,
            data=df,
            row_count=2,
            column_names=["category", "paper_count"],
            execution_time_seconds=0.015,
        ),
        schema_linking=SchemaLinkingResult(
            question="Top categories?",
            relevant_tables=["arxiv_papers"],
            relevant_columns={"arxiv_papers": ["categories"]},
            relevant_relationships=[],
            detected_operations=["COUNT", "TOP_N"],
            context_schema_ddl="TABLE arxiv_papers",
        ),
    )
    monkeypatch.setattr(
        "backend.api.routers.assistant.build_orchestrator_for_mode",
        lambda *a, **kw: fake_orchestrator,
    )

    client = _client()
    ask_res = client.post(
        "/api/assistant/ask",
        json={"question": "Top categories?", "mode": "arxiv", "execute": True},
    )
    assert ask_res.status_code == 200
    data = ask_res.json()
    assert data["status"] == "success"
    assert data["chart_suggestion"]["supported"] is True
    assert data["chart_suggestion"]["recommended_type"] == "bar"

    # SQL validation rejects destructive operations
    monkeypatch.setattr("backend.api.routers.assistant.SchemaInspector", lambda: MagicMock())
    monkeypatch.setattr(
        "backend.api.routers.assistant.QueryExecutor.validate_query",
        lambda self, sql, dataset_context=None: SimpleNamespace(
            valid=False,
            sql=None,
            statement_count=1,
            result_limit=None,
            limit_applied=False,
            error_code=SimpleNamespace(value="FORBIDDEN_OPERATION"),
            error_message="Forbidden",
            referenced_tables=(),
        ),
    )
    val_res = client.post(
        "/api/nl2sql/validate",
        json={"sql": "DELETE FROM arxiv_papers", "mode": "arxiv"},
    )
    assert val_res.status_code == 200
    assert val_res.json()["valid"] is False
    assert val_res.json()["error_code"] == "FORBIDDEN_OPERATION"


def test_semantic_search_endpoint_and_unavailable_state(monkeypatch):
    fake_service = MagicMock()
    fake_service.readiness.return_value = SemanticSearchReadiness(True, True, 384)
    fake_service.search.return_value = [
        {
            "arxiv_id": "2005.12345",
            "title": "Transformer Survey",
            "abstract": "Survey on transformers.",
            "authors": "Alice, Bob",
            "categories": "cs.CL cs.AI",
            "update_date": "2020-06-01",
            "doi": None,
            "arxiv_url": "https://arxiv.org/abs/2005.12345",
            "similarity": 0.88,
        }
    ]
    monkeypatch.setattr("backend.api.routers.semantic.get_semantic_search_service", lambda: fake_service)

    client = _client()
    res = client.post(
        "/api/semantic/search",
        json={"query": "attention mechanism", "top_k": 5, "category": "cs.CL", "year": 2020},
    )
    assert res.status_code == 200
    assert res.json()["total"] == 1
    assert res.json()["results"][0]["arxiv_url"] == "https://arxiv.org/abs/2005.12345"

    # Not ready returns 503 instead of fake results
    fake_service.readiness.return_value = SemanticSearchReadiness(False, False, None)
    not_ready = client.post("/api/semantic/search", json={"query": "attention"})
    assert not_ready.status_code == 503
