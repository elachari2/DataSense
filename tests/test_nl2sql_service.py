"""Unit and integration tests for NL2SQL service."""

import json
from types import SimpleNamespace
from unittest.mock import MagicMock
import pytest
from backend.config.settings import DatabaseSettings, Settings
from backend.services.nl2sql_service import NL2SQLService, SYSTEM_PROMPT
from backend.services.llm_service import LLMResponse
from backend.services.dataset_context import DatasetContext
from backend.services.schema_linking import (
    ColumnMetadata,
    DatabaseSchema,
    ForeignKeyMetadata,
    SchemaLinker,
    TableMetadata,
)
from backend.security.sql_validator import SQLValidator


def _mock_schema_linker():
    linker = MagicMock()
    linker.link.return_value = SimpleNamespace(
        relevant_tables=["arxiv_papers"],
        relevant_relationships=[],
        detected_operations=["COUNT"],
        context_schema_ddl="TABLE arxiv_papers:\n  - id: text [PK]",
    )
    return linker


def _database_schema(tables, foreign_keys=()):
    schema = DatabaseSchema()
    for table_name, columns in tables.items():
        table = TableMetadata(name=table_name)
        for column_name, (type_name, is_primary_key) in columns.items():
            table.columns[column_name] = ColumnMetadata(
                name=column_name,
                type_name=type_name,
                nullable=not is_primary_key,
                is_primary_key=is_primary_key,
            )
            if is_primary_key:
                table.primary_keys.append(column_name)
        schema.tables[table_name] = table

    for constrained_table, constrained_column, referred_table, referred_column in foreign_keys:
        relationship = ForeignKeyMetadata(
            constrained_table=constrained_table,
            constrained_column=constrained_column,
            referred_table=referred_table,
            referred_column=referred_column,
        )
        schema.tables[constrained_table].foreign_keys.append(relationship)
        schema.foreign_keys.append(relationship)
    return schema


def _service_for_schema(schema, table_names, response, database_name="test_dataset"):
    settings = Settings(
        db=DatabaseSettings(
            name=database_name,
            allowed_query_tables=tuple(table_names),
        )
    )
    inspector = MagicMock()
    inspector.introspect.return_value = schema
    linker = SchemaLinker(inspector=inspector, settings=settings)

    llm = MagicMock()
    llm.generate.return_value = response
    executor = MagicMock()
    validator = SQLValidator()
    executor.validate_query.side_effect = (
        lambda sql, dataset_context=None: validator.validate(
            sql,
            allowed_tables=set(
                dataset_context.allowed_tables
                if dataset_context is not None
                else table_names
            ),
            allowed_schemas=(
                dataset_context.allowed_schemas
                if dataset_context is not None
                else ("public",)
            ),
        )
    )
    executor.execute.return_value = SimpleNamespace(
        success=True,
        error_message=None,
        error_code=None,
    )
    return (
        NL2SQLService(
            settings=settings,
            llm_service=llm,
            schema_linker=linker,
            query_executor=executor,
        ),
        llm,
        executor,
        inspector,
    )


def _model_response(payload):
    return LLMResponse(
        text=json.dumps(payload),
        model="gemini-mock",
        success=True,
        duration_seconds=0.1,
    )


def test_nl2sql_clean_json_response():
    svc = NL2SQLService(
        llm_service=MagicMock(),
        schema_linker=_mock_schema_linker(),
        query_executor=MagicMock(),
    )
    
    # Test markdown fence stripping
    raw_markdown = '```json\n{"status": "success", "sql": "SELECT 1"}\n```'
    cleaned = svc._clean_json_response(raw_markdown)
    assert cleaned == '{"status": "success", "sql": "SELECT 1"}'


def test_nl2sql_empty_question():
    svc = NL2SQLService(
        llm_service=MagicMock(),
        schema_linker=_mock_schema_linker(),
        query_executor=MagicMock(),
    )
    res = svc.process_question("   ")
    assert res.status == "unsupported"
    assert res.sql is None


def test_nl2sql_mock_pipeline():
    mock_llm = MagicMock()
    mock_llm.generate.return_value = LLMResponse(
        text='{"status": "success", "sql": "SELECT COUNT(*) FROM arxiv_papers", "explanation": "Counts arxiv_papers"}',
        model="gemini-mock",
        success=True,
        duration_seconds=0.1
    )
    
    mock_executor = MagicMock()
    mock_executor.validate_query.return_value = SQLValidator().validate(
        "SELECT COUNT(*) FROM arxiv_papers",
        allowed_tables={"arxiv_papers"},
    )
    mock_executor.execute.return_value = SimpleNamespace(
        success=True,
        error_message=None,
        error_code=None,
    )
    svc = NL2SQLService(
        llm_service=mock_llm,
        schema_linker=_mock_schema_linker(),
        query_executor=mock_executor,
    )
    res = svc.process_question("How many papers?", execute=True)
    
    assert res.status == "success"
    assert res.sql == "SELECT COUNT(*) FROM public.arxiv_papers LIMIT 100"
    assert res.is_valid_sql is True
    assert res.execution_result is not None
    assert res.execution_result.success is True


def test_nl2sql_rejected_sql_is_not_executed():
    mock_llm = MagicMock()
    mock_llm.generate.return_value = LLMResponse(
        text='{"status": "success", "sql": "SELECT 1; DELETE FROM arxiv_papers"}',
        model="gemini-mock",
        success=True,
        duration_seconds=0.1
    )
    mock_executor = MagicMock()
    mock_executor.validate_query.return_value = SQLValidator().validate(
        "SELECT 1; DELETE FROM arxiv_papers"
    )

    svc = NL2SQLService(
        llm_service=mock_llm,
        schema_linker=_mock_schema_linker(),
        query_executor=mock_executor,
    )
    res = svc.process_question("How many papers?", execute=True)

    assert res.status == "security_rejected"
    assert res.error_code == "MULTIPLE_STATEMENTS"
    mock_executor.execute.assert_not_called()


def test_nl2sql_generates_sql_for_an_olist_schema():
    schema = _database_schema(
        {
            "orders": {
                "order_id": ("integer", True),
                "customer_id": ("integer", False),
                "order_status": ("text", False),
            },
            "customers": {
                "customer_id": ("integer", True),
                "customer_city": ("text", False),
            },
        },
        [("orders", "customer_id", "customers", "customer_id")],
    )
    service, llm, _, inspector = _service_for_schema(
        schema,
        ["orders", "customers"],
        _model_response(
            {
                "status": "success",
                "sql": "SELECT COUNT(*) FROM orders",
                "explanation": "Counts orders.",
            }
        ),
        database_name="olist",
    )

    response = service.process_question("How many orders?", execute=False)

    assert response.status == "success"
    assert response.sql == "SELECT COUNT(*) FROM public.orders LIMIT 100"
    prompt = llm.generate.call_args.kwargs["prompt"]
    assert "Database: olist" in prompt
    assert "TABLE orders:" in prompt
    assert "order_status: text" in prompt
    assert "TABLE customers:" not in prompt
    inspector.introspect.assert_called_once_with(force_refresh=True)


def test_nl2sql_generates_sql_for_a_different_ecommerce_schema():
    schema = _database_schema(
        {
            "sales": {
                "sale_id": ("integer", True),
                "product_id": ("integer", False),
                "amount": ("numeric", False),
            },
            "products": {
                "product_id": ("integer", True),
                "name": ("text", False),
            },
        },
        [("sales", "product_id", "products", "product_id")],
    )
    service, llm, _, _ = _service_for_schema(
        schema,
        ["sales", "products"],
        _model_response(
            {
                "status": "success",
                "sql": (
                    "SELECT products.name, SUM(sales.amount) "
                    "FROM sales JOIN products ON sales.product_id = products.product_id "
                    "GROUP BY products.name"
                ),
                "explanation": "Sums sales by product.",
            }
        ),
        database_name="shop_analytics",
    )
    link = MagicMock(wraps=service.schema_linker.link)
    service.schema_linker.link = link

    response = service.process_question("What is the total amount by products?")

    assert response.status == "success"
    assert response.is_valid_sql
    prompt = llm.generate.call_args.kwargs["prompt"]
    assert "Database: shop_analytics" in prompt
    assert "TABLE sales:" in prompt
    assert "TABLE products:" in prompt
    assert "sales.product_id = products.product_id" in prompt
    assert "arxiv_papers" not in prompt
    expected_context = DatasetContext.from_settings(service.settings)
    executor = service.executor
    assert executor.validate_query.call_count == 1
    assert executor.validate_query.call_args.kwargs["dataset_context"] == expected_context
    executor.execute.assert_called_once_with(
        response.sql,
        dataset_context=expected_context,
    )
    link.assert_called_once_with(
        "What is the total amount by products?",
        dataset_context=DatasetContext.from_settings(service.settings),
    )


def test_nl2sql_generates_sql_with_a_single_table_schema():
    schema = _database_schema(
        {
            "inventory": {
                "sku": ("text", True),
                "quantity": ("integer", False),
            }
        }
    )
    service, llm, _, _ = _service_for_schema(
        schema,
        ["inventory"],
        _model_response(
            {
                "status": "success",
                "sql": "SELECT SUM(quantity) FROM inventory",
                "explanation": "Sums inventory quantities.",
            }
        ),
    )

    response = service.process_question("How many units are in inventory?")

    assert response.status == "success"
    assert response.sql == "SELECT SUM(quantity) FROM public.inventory LIMIT 100"
    prompt = llm.generate.call_args.kwargs["prompt"]
    assert "TABLE inventory:" in prompt
    assert "quantity: integer" in prompt


def test_nl2sql_includes_relationships_for_related_tables():
    schema = _database_schema(
        {
            "orders": {
                "order_id": ("integer", True),
                "customer_id": ("integer", False),
            },
            "customers": {
                "customer_id": ("integer", True),
                "city": ("text", False),
            },
        },
        [("orders", "customer_id", "customers", "customer_id")],
    )
    service, llm, _, _ = _service_for_schema(
        schema,
        ["orders", "customers"],
        _model_response(
            {
                "status": "success",
                "sql": (
                    "SELECT customers.city, COUNT(orders.order_id) "
                    "FROM orders JOIN customers ON orders.customer_id = customers.customer_id "
                    "GROUP BY customers.city"
                ),
                "explanation": "Counts orders by customer city.",
            }
        ),
    )

    response = service.process_question("How many orders are there by customer city?")

    assert response.status == "success"
    assert "orders.customer_id = customers.customer_id" in llm.generate.call_args.kwargs["prompt"]


def test_nl2sql_uses_only_the_selected_dataset_tables():
    schema = _database_schema(
        {
            "sales": {"sale_id": ("integer", True), "amount": ("numeric", False)},
            "arxiv_papers": {"id": ("text", True), "title": ("text", False)},
        }
    )
    service, llm, _, _ = _service_for_schema(
        schema,
        ["sales"],
        _model_response(
            {
                "status": "success",
                "sql": "SELECT SUM(amount) FROM sales",
                "explanation": "Sums sales amounts.",
            }
        ),
        database_name="customer_sales",
    )

    response = service.process_question("What is the total sales amount?")

    assert response.status == "success"
    prompt = llm.generate.call_args.kwargs["prompt"]
    assert "TABLE sales:" in prompt
    assert "arxiv_papers" not in prompt
    assert "customer_sales" in prompt


def test_nl2sql_declines_a_question_about_a_missing_column():
    schema = _database_schema(
        {"orders": {"order_id": ("integer", True), "amount": ("numeric", False)}}
    )
    service, llm, executor, _ = _service_for_schema(
        schema,
        ["orders"],
        _model_response(
            {
                "status": "clarification_required",
                "sql": None,
                "explanation": "The requested refund_date column is not in the schema.",
            }
        ),
    )

    response = service.process_question("What is the refund_date for each order?")

    assert response.status == "clarification_required"
    assert response.error_code == "CLARIFICATION_REQUIRED"
    assert response.sql is None
    assert "refund_date" not in response.schema_linking.context_schema_ddl
    executor.validate_query.assert_not_called()
    executor.execute.assert_not_called()
    assert "never invent" in llm.generate.call_args.kwargs["system_instruction"].lower()


def test_nl2sql_requests_clarification_when_tables_have_no_known_relation():
    schema = _database_schema(
        {
            "sales": {"sale_id": ("integer", True), "region_name": ("text", False)},
            "regions": {"region_id": ("integer", True), "region_name": ("text", False)},
        }
    )
    service, llm, executor, _ = _service_for_schema(
        schema,
        ["sales", "regions"],
        _model_response(
            {"status": "success", "sql": "SELECT 1", "explanation": ""}
        ),
    )

    response = service.process_question("Sales by region name")

    assert response.status == "clarification_required"
    assert response.error_code == "AMBIGUOUS_SCHEMA_REFERENCE"
    assert "Aucune relation connue" in response.explanation
    assert response.sql is None
    llm.generate.assert_not_called()
    executor.validate_query.assert_not_called()
    executor.execute.assert_not_called()


def test_nl2sql_returns_a_structured_code_for_model_unsupported_status():
    schema = _database_schema({"inventory": {"sku": ("text", True)}})
    service, _, executor, _ = _service_for_schema(
        schema,
        ["inventory"],
        _model_response(
            {
                "status": "unsupported",
                "sql": None,
                "explanation": "",
            }
        ),
    )

    response = service.process_question("List inventory")

    assert response.status == "unsupported"
    assert response.error_code == "QUESTION_UNSUPPORTED"
    assert response.error_message == response.explanation
    assert response.explanation
    assert response.sql is None
    executor.validate_query.assert_not_called()
    executor.execute.assert_not_called()


def test_nl2sql_handles_an_empty_queryable_schema_without_calling_gemini():
    service, llm, executor, _ = _service_for_schema(
        DatabaseSchema(),
        ["orders"],
        _model_response({"status": "success", "sql": "SELECT 1", "explanation": ""}),
    )

    response = service.process_question("How many orders?")

    assert response.status == "unsupported"
    assert response.error_code == "EMPTY_SCHEMA"
    llm.generate.assert_not_called()
    executor.validate_query.assert_not_called()
    executor.execute.assert_not_called()


def test_nl2sql_returns_no_schema_match_for_unrelated_question():
    schema = _database_schema(
        {"sales": {"sale_id": ("integer", True), "amount": ("numeric", False)}}
    )
    service, llm, executor, _ = _service_for_schema(
        schema,
        ["sales"],
        _model_response(
            {"status": "success", "sql": "SELECT 1", "explanation": ""}
        ),
    )

    response = service.process_question("How many unicorns are there?")

    assert response.status == "unsupported"
    assert response.error_code == "NO_SCHEMA_MATCH"
    assert "unicorn" not in response.schema_linking.context_schema_ddl
    llm.generate.assert_not_called()
    executor.validate_query.assert_not_called()
    executor.execute.assert_not_called()


def test_nl2sql_requests_clarification_for_ambiguous_schema_columns():
    schema = _database_schema(
        {
            "orders": {
                "order_id": ("integer", True),
                "status": ("text", False),
            },
            "payments": {
                "payment_id": ("integer", True),
                "status": ("text", False),
            },
        }
    )
    service, llm, executor, _ = _service_for_schema(
        schema,
        ["orders", "payments"],
        _model_response(
            {"status": "success", "sql": "SELECT 1", "explanation": ""}
        ),
    )

    response = service.process_question("What is the status?")

    assert response.status == "clarification_required"
    assert response.error_code == "AMBIGUOUS_SCHEMA_REFERENCE"
    assert response.schema_linking.ambiguities
    assert "orders, payments" in response.explanation
    llm.generate.assert_not_called()
    executor.validate_query.assert_not_called()
    executor.execute.assert_not_called()


def test_nl2sql_rejects_an_oversized_schema_before_calling_gemini(monkeypatch):
    import backend.services.schema_linking as schema_linking

    monkeypatch.setattr(schema_linking, "MAX_SCHEMA_CONTEXT_CHARS", 20)
    schema = _database_schema(
        {"inventory": {"sku": ("text", True), "quantity": ("integer", False)}}
    )
    service, llm, executor, _ = _service_for_schema(
        schema,
        ["inventory"],
        _model_response({"status": "success", "sql": "SELECT 1", "explanation": ""}),
    )

    response = service.process_question("How much inventory is available?")

    assert response.status == "unsupported"
    assert response.error_code == "SCHEMA_CONTEXT_TOO_LARGE"
    llm.generate.assert_not_called()
    executor.validate_query.assert_not_called()


@pytest.mark.parametrize(
    "response_text",
    [
        "",
        "[]",
        '{"status":"success","sql":[],"explanation":"invalid SQL type"}',
    ],
)
def test_nl2sql_rejects_invalid_gemini_responses(response_text):
    schema = _database_schema({"inventory": {"sku": ("text", True)}})
    response = LLMResponse(
        text=response_text,
        model="gemini-mock",
        success=True,
        duration_seconds=0.1,
    )
    service, _, executor, _ = _service_for_schema(schema, ["inventory"], response)

    result = service.process_question("List inventory")

    assert result.status == "error"
    assert result.error_code == "GEMINI_INVALID_RESPONSE"
    executor.validate_query.assert_not_called()
    executor.execute.assert_not_called()


def test_nl2sql_returns_controlled_gemini_api_errors():
    schema = _database_schema({"inventory": {"sku": ("text", True)}})
    response = LLMResponse(
        text="",
        model=None,
        success=False,
        error="private provider details",
        error_code="GEMINI_API_ERROR",
        provider_status=503,
    )
    service, _, executor, _ = _service_for_schema(schema, ["inventory"], response)

    result = service.process_question("List inventory")

    assert result.status == "error"
    assert result.error_code == "GEMINI_API_ERROR"
    assert result.provider_status == 503
    assert "private provider details" not in result.error_message
    executor.validate_query.assert_not_called()
    executor.execute.assert_not_called()


def test_nl2sql_system_prompt_is_not_tied_to_olist_or_arxiv():
    assert "arxiv_papers" not in SYSTEM_PROMPT
    assert "order_items" not in SYSTEM_PROMPT
    assert "customers" not in SYSTEM_PROMPT
    assert "never invent" in SYSTEM_PROMPT.lower()
