"""Unit tests for baseline evaluation metrics and result equivalence."""

import json
from pathlib import Path

import pandas as pd
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock
import scripts.evaluate_baseline_a as baseline_a
import scripts.evaluate_baseline_a_v2 as baseline_v2
import pytest
from backend.config.settings import DatabaseSettings, LLMSettings, Settings
from scripts.evaluate_baseline_a import (
    _validate_user_dataset_bank,
    are_results_equivalent,
    results_match_expected,
    run_user_dataset_evaluation,
)
from backend.security.sql_validator import SQLValidator
from backend.services.dataset_context import DatasetContext
from backend.services.schema_linking import (
    ColumnMetadata,
    DatabaseSchema,
    ForeignKeyMetadata,
    SchemaLinker,
    TableMetadata,
)


def test_equivalence_scalar_ints():
    df1 = pd.DataFrame([{"total": 100}])
    df2 = pd.DataFrame([{"count": 100}])
    assert are_results_equivalent(df1, df2) is True


def test_equivalence_scalar_floats_and_decimals():
    df1 = pd.DataFrame([{"avg_score": Decimal("4.11")}])
    df2 = pd.DataFrame([{"score": 4.11}])
    assert are_results_equivalent(df1, df2) is True


def test_equivalence_empty_dataframes():
    df1 = pd.DataFrame()
    df2 = pd.DataFrame()
    assert are_results_equivalent(df1, df2) is True


def test_equivalence_multi_row():
    df1 = pd.DataFrame([
        {"status": "delivered", "count": 85},
        {"status": "shipped", "count": 8}
    ])
    df2 = pd.DataFrame([
        {"order_status": "shipped", "n": 8},
        {"order_status": "delivered", "n": 85}
    ])
    assert are_results_equivalent(df1, df2) is True


def test_equivalence_mismatch():
    df1 = pd.DataFrame([{"val": 10}])
    df2 = pd.DataFrame([{"val": 20}])
    assert are_results_equivalent(df1, df2) is False


def test_arxiv_benchmark_uses_validated_arxiv_queries():
    questions_path = (
        Path(__file__).resolve().parents[1]
        / "data"
        / "evaluation"
        / "questions.json"
    )
    questions = json.loads(questions_path.read_text(encoding="utf-8"))
    validator = SQLValidator()

    assert questions
    for question in questions:
        result = validator.validate(
            question["reference_sql"],
            allowed_tables={"arxiv_papers"},
        )
        assert result.valid, question["id"]
        assert result.referenced_tables == ("arxiv_papers",)


def test_ds507_benchmark_has_fifteen_questions_and_valid_reference_sql():
    bank_path = (
        Path(__file__).resolve().parents[1]
        / "data"
        / "evaluation"
        / "ds507_ecommerce_questions.json"
    )
    bank = json.loads(bank_path.read_text(encoding="utf-8"))
    _validate_user_dataset_bank(bank)
    validator = SQLValidator()

    assert len(bank["questions"]) == 15
    sql_questions = [
        item for item in bank["questions"]
        if item["expected_behavior"] == "sql_success"
    ]
    assert len(sql_questions) == 12
    for question in sql_questions:
        result = validator.validate(
            question["reference_sql"],
            allowed_tables=bank["allowed_tables"],
            allowed_schemas={"public"},
        )
        assert result.valid, (question["id"], result.error_message)


def test_ds507_benchmark_schema_linking_selects_expected_tables():
    bank_path = (
        Path(__file__).resolve().parents[1]
        / "data"
        / "evaluation"
        / "ds507_ecommerce_questions.json"
    )
    bank = json.loads(bank_path.read_text(encoding="utf-8"))
    schema = DatabaseSchema()
    table_columns = {
        "ds507_customers": {
            "customer_id": ("integer", True),
            "customer_name": ("text", False),
            "city": ("text", False),
        },
        "ds507_orders": {
            "order_id": ("integer", True),
            "customer_id": ("integer", False),
            "order_date": ("date", False),
            "delivery_city": ("text", False),
        },
        "ds507_products": {
            "product_id": ("integer", True),
            "product_name": ("text", False),
        },
        "ds507_order_items": {
            "item_id": ("integer", True),
            "order_id": ("integer", False),
            "product_id": ("integer", False),
            "quantity": ("integer", False),
            "unit_price": ("numeric", False),
        },
    }
    for table_name, columns in table_columns.items():
        table = TableMetadata(name=table_name)
        for column_name, (type_name, primary_key) in columns.items():
            table.columns[column_name] = ColumnMetadata(
                name=column_name,
                type_name=type_name,
                nullable=not primary_key,
                is_primary_key=primary_key,
                description=(
                    "Number of units sold per order item"
                    if column_name == "quantity"
                    else "Revenue amount per item"
                    if column_name == "unit_price"
                    else None
                ),
            )
            if primary_key:
                table.primary_keys.append(column_name)
        schema.tables[table_name] = table

    relationships = [
        ("ds507_orders", "customer_id", "ds507_customers", "customer_id"),
        ("ds507_order_items", "order_id", "ds507_orders", "order_id"),
        ("ds507_order_items", "product_id", "ds507_products", "product_id"),
    ]
    for constrained_table, constrained_column, referred_table, referred_column in relationships:
        foreign_key = ForeignKeyMetadata(
            constrained_table=constrained_table,
            constrained_column=constrained_column,
            referred_table=referred_table,
            referred_column=referred_column,
        )
        schema.tables[constrained_table].foreign_keys.append(foreign_key)
        schema.foreign_keys.append(foreign_key)

    settings = Settings(
        db=DatabaseSettings(
            name="datasense_test",
            allowed_query_tables=tuple(bank["allowed_tables"]),
        )
    )
    mock_inspector = MagicMock()
    mock_inspector.introspect.return_value = schema
    linker = SchemaLinker(inspector=mock_inspector, settings=settings)
    context = DatasetContext.from_settings(settings)

    for item in bank["questions"]:
        result = linker.link(item["question"], dataset_context=context)
        if item["expected_behavior"] == "sql_success":
            assert set(item["expected_tables"]).issubset(result.relevant_tables), item["id"]
            assert not result.ambiguities, (item["id"], result.ambiguities)
        elif item["id"] == "E01":
            assert result.ambiguities, result
            assert set(item["expected_tables"]).issubset(result.relevant_tables)
        elif item["id"] == "E03":
            assert not result.relevant_tables
            assert not result.ambiguities


def test_expected_result_comparison_respects_required_row_order():
    expected = [
        {"customer_name": "Alice", "order_count": 2},
        {"customer_name": "Cara", "order_count": 1},
    ]
    reordered = pd.DataFrame(
        [
            {"count": 1, "name": "Cara", "extra": "ignored"},
            {"count": 2, "name": "Alice", "extra": "ignored"},
        ]
    )

    assert results_match_expected(expected, reordered, order_sensitive=False)
    assert not results_match_expected(expected, reordered, order_sensitive=True)


def test_expected_result_comparison_matches_ordered_aliases():
    expected = [
        {"customer_name": "Alice", "order_count": 2},
        {"customer_name": "Cara", "order_count": 1},
    ]
    actual = pd.DataFrame(
        [
            {"count": 2, "name": "Alice"},
            {"count": 1, "name": "Cara"},
        ]
    )

    assert results_match_expected(expected, actual, order_sensitive=True)


def test_v2_counts_failed_generated_execution(monkeypatch, tmp_path):
    source_report = tmp_path / "source.json"
    output_report = tmp_path / "result.json"
    source_report.write_text(
        json.dumps(
            {
                "questions": [
                    {
                        "id": 1,
                        "question": "first",
                        "reference_sql": "reference-1",
                        "generated_sql": "generated-1",
                    },
                    {
                        "id": 2,
                        "question": "second",
                        "reference_sql": "reference-2",
                        "generated_sql": "generated-2",
                    },
                ]
            }
        ),
        encoding="utf-8",
    )
    successful = SimpleNamespace(
        success=True,
        data=pd.DataFrame([{"value": 1}]),
        error_message=None,
    )
    failed = SimpleNamespace(
        success=False,
        data=None,
        error_message="query failed",
    )

    class FakeExecutor:
        def execute(self, sql):
            return failed if sql == "generated-2" else successful

    monkeypatch.setattr(baseline_v2, "REPORT_PATH", source_report)
    monkeypatch.setattr(baseline_v2, "OUTPUT_PATH", output_report)
    monkeypatch.setattr(baseline_v2, "get_query_executor", FakeExecutor)
    monkeypatch.setattr(baseline_v2, "BASE_DIR", tmp_path)

    baseline_v2.main()
    report = json.loads(output_report.read_text(encoding="utf-8"))

    assert report["successful_executions"] == 1
    assert report["failed_executions"] == 1
    assert report["generated_execution_attempts"] == 2
    assert report["reference_execution_failures"] == 0


def test_live_user_dataset_evaluation_refuses_non_test_database(monkeypatch):
    monkeypatch.setenv(
        "DATASENSE_TEST_DATABASE_URL",
        "postgresql+psycopg2://user:password@localhost:5544/datasense",
    )

    with pytest.raises(ValueError, match="dedicated PostgreSQL database"):
        run_user_dataset_evaluation()


def test_user_dataset_runner_writes_pipeline_metrics_with_mocked_services(
    monkeypatch,
    tmp_path,
):
    bank_path = (
        Path(__file__).resolve().parents[1]
        / "data"
        / "evaluation"
        / "ds507_ecommerce_questions.json"
    )
    bank = json.loads(bank_path.read_text(encoding="utf-8"))
    item = bank["questions"][0]
    data = pd.DataFrame(item["expected_result"])
    expected_tables = item["expected_tables"]
    expected_columns = item["expected_columns"]
    schema_tables = {
        table: SimpleNamespace(
            columns={
                column: object()
                for question in bank["questions"]
                for column in question.get("expected_columns", {}).get(table, [])
            }
        )
        for table in bank["allowed_tables"]
    }

    class FakeEngine:
        def dispose(self):
            pass

    class FakeExecutor:
        def execute(self, sql, dataset_context):
            return SimpleNamespace(
                success=True,
                data=data,
                execution_time_seconds=0.01,
                error_code=None,
            )

    class FakeInspector:
        def __init__(self, engine):
            pass

        def introspect(self, force_refresh=False):
            return SimpleNamespace(tables=schema_tables)

    class FakeOrchestrator:
        def __init__(self, **kwargs):
            pass

        def process_question(self, question):
            execution = SimpleNamespace(
                success=True,
                data=data,
                execution_time_seconds=0.02,
            )
            linking = SimpleNamespace(
                relevant_tables=expected_tables,
                relevant_columns=expected_columns,
            )
            return SimpleNamespace(
                status="success",
                sql="SELECT customer_name FROM public.ds507_customers",
                is_valid_sql=True,
                execution_result=execution,
                schema_linking=linking,
                answer="Alice and Cara.",
                total_duration_seconds=0.2,
                llm_duration_seconds=0.15,
                error_code=None,
                error_message=None,
            )

    monkeypatch.setenv(
        "DATASENSE_TEST_DATABASE_URL",
        "postgresql+psycopg2://user:password@localhost:5544/datasense_test",
    )
    monkeypatch.setattr(
        baseline_a,
        "get_settings",
        lambda: Settings(
            db=DatabaseSettings(name="datasense"),
            llm=LLMSettings(api_key="not-a-real-key"),
        ),
    )
    monkeypatch.setattr(baseline_a, "create_engine", lambda *args, **kwargs: FakeEngine())
    monkeypatch.setattr("backend.database.query_executor.QueryExecutor", lambda **kwargs: FakeExecutor())
    monkeypatch.setattr("backend.services.schema_linking.SchemaInspector", FakeInspector)
    monkeypatch.setattr("backend.services.schema_linking.SchemaLinker", lambda **kwargs: object())
    monkeypatch.setattr("backend.services.llm_service.GeminiLLMService", lambda **kwargs: object())
    monkeypatch.setattr("backend.services.nl2sql_service.NL2SQLService", lambda **kwargs: object())
    monkeypatch.setattr(
        "backend.services.question_orchestrator.QuestionOrchestrator",
        FakeOrchestrator,
    )
    monkeypatch.setattr(
        "backend.services.semantic_search_service.SemanticSearchService",
        lambda **kwargs: object(),
    )

    report_path = tmp_path / "report.json"
    report = baseline_a.run_user_dataset_evaluation(
        limit=1,
        delay_between_requests=0,
        report_path=report_path,
    )

    assert report["metrics"]["exact_result_rate_supported"] == {
        "numerator": 1,
        "denominator": 1,
        "percent": 100.0,
    }
    assert report["questions"][0]["qualitative_scores"]["total_0_25"] is None
    assert json.loads(report_path.read_text(encoding="utf-8")) == report
