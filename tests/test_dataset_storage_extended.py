"""Tests for extended dataset storage, exploration, stats, and semantic filters."""

from __future__ import annotations

import json
from unittest.mock import MagicMock

import pandas as pd
import pytest

from backend.config.settings import DatabaseSettings, Settings
from backend.ingestion.dataset_storage import (
    _prepare_storage_dataframe,
    explore_table,
    select_active_dataset,
)
from backend.services.dataset_context import DatasetContext
from backend.services.schema_linking import (
    ColumnMetadata,
    DatabaseSchema,
    SchemaLinker,
    TableMetadata,
)
from backend.services.semantic_search_service import SemanticSearchService


def test_prepare_storage_dataframe_serializes_nested_json_without_mutating_input():
    original = pd.DataFrame(
        {
            "id": [1, 2],
            "meta": [{"city": "Rabat"}, {"city": "Casablanca"}],
            "tags": [["ai", "ml"], ["sql"]],
        }
    )
    snapshot = original.copy(deep=True)

    prepared = _prepare_storage_dataframe(original)

    assert original["meta"].iloc[0] == {"city": "Rabat"}
    assert json.loads(prepared["meta"].iloc[0]) == {"city": "Rabat"}
    assert json.loads(prepared["tags"].iloc[1]) == ["sql"]
    pd.testing.assert_frame_equal(original, snapshot)


def test_select_active_dataset_rejects_invalid_id():
    with pytest.raises(ValueError, match="Identifiant"):
        select_active_dataset("not-a-valid-hex-id")


def test_explore_table_rejects_invalid_pagination_and_sort():
    with pytest.raises(ValueError, match="page"):
        explore_table(schema="public", table_name="arxiv_papers", page=0)
    with pytest.raises(ValueError, match="page_size"):
        explore_table(schema="public", table_name="arxiv_papers", page_size=200)
    with pytest.raises(ValueError, match="sort_dir"):
        explore_table(schema="public", table_name="arxiv_papers", sort_dir="sideways")


def test_semantic_search_supports_category_and_year_filters():
    class FakeRow:
        arxiv_id = "2020.00001"
        title = "Filtered Transformer"
        abstract = "Transformer study"
        authors = "A. Author"
        categories = "cs.AI cs.CL"
        update_date = "2020-06-01"
        doi = "10.1000/abc"
        similarity = 0.91

    captured = {}

    class FakeConn:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def execute(self, sql, params):
            captured["sql"] = str(sql)
            captured["params"] = params
            result = MagicMock()
            result.fetchall.return_value = [FakeRow()]
            return result

    engine = MagicMock()
    engine.connect.return_value = FakeConn()
    model = MagicMock()
    model.encode.return_value = [0.1] * 384

    service = SemanticSearchService(engine=engine, model=model)
    results = service.search("transformer", top_k=4, category="cs.AI", year=2020)

    assert captured["params"]["category"] == "cs.AI"
    assert captured["params"]["year"] == 2020
    assert "EXTRACT(YEAR FROM paper.update_date)" in captured["sql"]
    assert results[0]["arxiv_url"] == "https://arxiv.org/abs/2020.00001"
    assert results[0]["doi_url"] == "https://doi.org/10.1000/abc"
    assert results[0]["categories"] == "cs.AI cs.CL"


def test_schema_linker_handles_user_datasets_schema_qualification():
    table = TableMetadata(
        name="dataset_abc123",
        columns={
            "product_id": ColumnMetadata("product_id", "bigint", False, False),
            "price": ColumnMetadata("price", "double precision", True, False),
        },
    )
    schema = DatabaseSchema(tables={"dataset_abc123": table})
    inspector = MagicMock()
    inspector.introspect.return_value = schema

    settings = Settings(
        db=DatabaseSettings(
            name="datasense",
            allowed_query_tables=("dataset_abc123",),
            allowed_query_schemas=("user_datasets",),
        )
    )
    context = DatasetContext.from_settings(settings)
    linker = SchemaLinker(inspector=inspector, settings=settings)

    result = linker.link("Combien de lignes contient ce dataset ?", dataset_context=context)

    inspector.introspect.assert_called_once_with(force_refresh=True, schema="user_datasets")
    assert result.relevant_tables == ["dataset_abc123"]
    assert "TABLE user_datasets.dataset_abc123:" in result.context_schema_ddl
