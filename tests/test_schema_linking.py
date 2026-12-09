"""Tests for database introspection and arXiv schema linking."""

from unittest.mock import MagicMock

import pytest

import backend.services.schema_linking as schema_linking
from backend.config.settings import DatabaseSettings, Settings
from backend.services.dataset_context import DatasetContext, DatasetContextMismatch
from backend.services.schema_linking import (
    ColumnMetadata,
    DatabaseSchema,
    ForeignKeyMetadata,
    SchemaInspector,
    SchemaLinker,
    TableMetadata,
)


def _synthetic_schema():
    schema = DatabaseSchema()
    table = TableMetadata(name="arxiv_papers")
    columns = {
        "id": ("text", True),
        "title": ("text", False),
        "authors": ("text", False),
        "abstract": ("text", False),
        "categories": ("text", False),
        "update_date": ("date", False),
        "doi": ("text", False),
    }

    for column_name, (type_name, is_primary_key) in columns.items():
        table.columns[column_name] = ColumnMetadata(
            name=column_name,
            type_name=type_name,
            nullable=not is_primary_key,
            is_primary_key=is_primary_key,
        )
        if is_primary_key:
            table.primary_keys.append(column_name)
    schema.tables[table.name] = table
    return schema


def _schema_with_tables(
    tables,
    relationships=(),
    table_descriptions=None,
    column_descriptions=None,
):
    schema = DatabaseSchema()
    table_descriptions = table_descriptions or {}
    column_descriptions = column_descriptions or {}
    for table_name, columns in tables.items():
        table = TableMetadata(
            name=table_name,
            description=table_descriptions.get(table_name),
        )
        for column_name, (type_name, is_primary_key) in columns.items():
            table.columns[column_name] = ColumnMetadata(
                name=column_name,
                type_name=type_name,
                nullable=not is_primary_key,
                is_primary_key=is_primary_key,
                description=column_descriptions.get(
                    (table_name, column_name)
                ),
            )
            if is_primary_key:
                table.primary_keys.append(column_name)
        schema.tables[table_name] = table

    for constrained_table, constrained_column, referred_table, referred_column in relationships:
        foreign_key = ForeignKeyMetadata(
            constrained_table=constrained_table,
            constrained_column=constrained_column,
            referred_table=referred_table,
            referred_column=referred_column,
        )
        schema.tables[constrained_table].foreign_keys.append(foreign_key)
        schema.foreign_keys.append(foreign_key)
    return schema


def _settings(database_name, table_names):
    return Settings(
        db=DatabaseSettings(
            name=database_name,
            allowed_query_tables=tuple(table_names),
        )
    )


def test_schema_introspection(monkeypatch):
    schema_data = _synthetic_schema()
    fake_inspector = MagicMock()
    fake_inspector.get_table_names.return_value = ["arxiv_papers"]
    fake_inspector.get_pk_constraint.return_value = {"constrained_columns": ["id"]}
    fake_inspector.get_columns.return_value = [
        {
            "name": column.name,
            "type": column.type_name,
            "nullable": column.nullable,
        }
        for column in schema_data.tables["arxiv_papers"].columns.values()
    ]
    fake_inspector.get_foreign_keys.return_value = []
    fake_inspector.get_table_comment.return_value = {"text": "ArXiv metadata"}
    fake_inspector.get_columns.return_value[0]["comment"] = "Persistent paper ID"
    monkeypatch.setattr(schema_linking, "inspect", lambda engine: fake_inspector)

    inspector = SchemaInspector(engine=object())
    schema = inspector.introspect()

    assert list(schema.tables) == ["arxiv_papers"]
    assert schema.tables["arxiv_papers"].columns["update_date"].type_name == "date"
    assert schema.tables["arxiv_papers"].primary_keys == ["id"]
    assert schema.tables["arxiv_papers"].description == "ArXiv metadata"
    assert schema.tables["arxiv_papers"].columns["id"].description == (
        "Persistent paper ID"
    )
    assert schema.foreign_keys == []


def test_schema_linking_identifies_publications_and_aggregations():
    mock_inspector = MagicMock()
    mock_inspector.introspect.return_value = _synthetic_schema()
    linker = SchemaLinker(inspector=mock_inspector)

    result = linker.link("How many arXiv papers per update_date?")

    assert result.relevant_tables == ["arxiv_papers"]
    assert "COUNT" in result.detected_operations
    assert "GROUP_BY" in result.detected_operations
    assert "update_date" in result.relevant_columns["arxiv_papers"]


def test_schema_linking_identifies_category_questions():
    mock_inspector = MagicMock()
    mock_inspector.introspect.return_value = _synthetic_schema()
    linker = SchemaLinker(inspector=mock_inspector)

    result = linker.link("Top 5 des catégories les plus fréquentes ?")

    assert result.relevant_tables == ["arxiv_papers"]
    assert "categories" in result.relevant_columns["arxiv_papers"]
    assert "TOP_N" in result.detected_operations


def test_schema_linking_does_not_select_every_table_when_no_match_exists():
    mock_inspector = MagicMock()
    mock_inspector.introspect.return_value = _synthetic_schema()
    linker = SchemaLinker(inspector=mock_inspector)

    result = linker.link("Show me a summary.")

    assert result.relevant_tables == []
    assert result.context_schema_ddl == ""


def test_schema_linking_selects_ecommerce_tables_and_intermediate_join_path():
    schema = _schema_with_tables(
        {
            "sales": {
                "sale_id": ("integer", True),
                "product_id": ("integer", False),
                "amount": ("numeric", False),
            },
            "products": {
                "product_id": ("integer", True),
                "category_id": ("integer", False),
            },
            "categories": {
                "category_id": ("integer", True),
                "name": ("text", False),
            },
            "shipping_zones": {
                "zone_id": ("integer", True),
                "zone_name": ("text", False),
            },
        },
        [
            ("sales", "product_id", "products", "product_id"),
            ("products", "category_id", "categories", "category_id"),
        ],
    )
    settings = _settings(
        "shop_analytics",
        ("sales", "products", "categories", "shipping_zones"),
    )
    mock_inspector = MagicMock()
    mock_inspector.introspect.return_value = schema
    linker = SchemaLinker(inspector=mock_inspector, settings=settings)

    result = linker.link("What is the total sales amount by category name?")

    assert result.relevant_tables == ["sales", "products", "categories"]
    assert result.relevant_columns["sales"] == [
        "sale_id",
        "product_id",
        "amount",
    ]
    assert result.relevant_columns["products"] == [
        "product_id",
        "category_id",
    ]
    assert result.relevant_columns["categories"] == ["category_id", "name"]
    assert result.relevant_relationships == [
        "sales.product_id = products.product_id",
        "products.category_id = categories.category_id",
    ]
    assert "TABLE shipping_zones:" not in result.context_schema_ddl


def test_schema_linking_uses_generic_non_ecommerce_schema_names():
    schema = _schema_with_tables(
        {
            "weather_readings": {
                "reading_id": ("integer", True),
                "station_id": ("integer", False),
                "temperature_c": ("numeric", False),
                "observed_at": ("timestamp", False),
            },
            "stations": {
                "station_id": ("integer", True),
                "city": ("text", False),
            },
        },
        [("weather_readings", "station_id", "stations", "station_id")],
    )
    settings = _settings("climate", tuple(schema.tables))
    mock_inspector = MagicMock()
    mock_inspector.introspect.return_value = schema
    linker = SchemaLinker(inspector=mock_inspector, settings=settings)

    result = linker.link("Average temperature by station city")

    assert result.relevant_tables == ["weather_readings", "stations"]
    assert result.relevant_columns["weather_readings"] == [
        "reading_id",
        "station_id",
        "temperature_c",
    ]
    assert result.relevant_columns["stations"] == ["station_id", "city"]
    assert result.relevant_relationships == [
        "weather_readings.station_id = stations.station_id"
    ]


def test_schema_linking_uses_table_and_column_descriptions():
    schema = _schema_with_tables(
        {
            "measurements": {
                "measurement_id": ("integer", True),
                "value": ("numeric", False),
            }
        },
        table_descriptions={"measurements": "Environmental observations"},
        column_descriptions={
            ("measurements", "value"): "Air temperature in Celsius"
        },
    )
    settings = _settings("climate", ("measurements",))
    mock_inspector = MagicMock()
    mock_inspector.introspect.return_value = schema
    linker = SchemaLinker(inspector=mock_inspector, settings=settings)

    result = linker.link("Average air temperature")

    assert result.relevant_tables == ["measurements"]
    assert result.relevant_columns["measurements"] == [
        "measurement_id",
        "value",
    ]
    assert "DESCRIPTION: Environmental observations" in result.context_schema_ddl
    assert "DESCRIPTION: Air temperature in Celsius" in result.context_schema_ddl


def test_schema_linking_uses_numeric_types_for_aggregate_candidates():
    schema = _schema_with_tables(
        {
            "sales": {
                "sale_id": ("integer", True),
                "customer_id": ("integer", False),
                "amount": ("numeric(12, 2)", False),
                "item_count": ("text", False),
                "description": ("text", False),
            }
        }
    )
    settings = _settings("analytics", ("sales",))
    mock_inspector = MagicMock()
    mock_inspector.introspect.return_value = schema
    linker = SchemaLinker(inspector=mock_inspector, settings=settings)

    result = linker.link("Total sales")

    assert result.detected_operations == ["SUM"]
    assert result.relevant_columns["sales"] == [
        "sale_id",
        "amount",
    ]


def test_schema_linking_marks_unqualified_aggregate_measure_as_ambiguous():
    schema = _schema_with_tables(
        {
            "sales": {
                "sale_id": ("integer", True),
                "amount": ("numeric", False),
                "tax": ("numeric", False),
            }
        }
    )
    settings = _settings("analytics", ("sales",))
    mock_inspector = MagicMock()
    mock_inspector.introspect.return_value = schema
    linker = SchemaLinker(inspector=mock_inspector, settings=settings)

    result = linker.link("Total sales")

    assert result.ambiguities == [
        "Plusieurs mesures numériques peuvent répondre à cette agrégation "
        "(sales.amount, sales.tax); précisez la mesure souhaitée."
    ]


def test_schema_linking_keeps_selection_small_for_large_schema():
    tables = {
        f"archive_{index}": {
            f"archive_{index}_id": ("integer", True),
            "record_payload": ("text", False),
        }
        for index in range(40)
    }
    tables["sales"] = {
        "sale_id": ("integer", True),
        "revenue": ("numeric", False),
    }
    schema = _schema_with_tables(tables)
    settings = _settings("analytics", tuple(schema.tables))
    mock_inspector = MagicMock()
    mock_inspector.introspect.return_value = schema
    linker = SchemaLinker(inspector=mock_inspector, settings=settings)

    result = linker.link("Total revenue")

    assert result.relevant_tables == ["sales"]
    assert "TABLE sales:" in result.context_schema_ddl
    assert "TABLE archive_0:" not in result.context_schema_ddl


def test_schema_linking_marks_duplicate_column_matches_as_ambiguous():
    schema = _schema_with_tables(
        {
            "orders": {"order_id": ("integer", True), "status": ("text", False)},
            "payments": {
                "payment_id": ("integer", True),
                "status": ("text", False),
            },
        }
    )
    settings = _settings("commerce", tuple(schema.tables))
    mock_inspector = MagicMock()
    mock_inspector.introspect.return_value = schema
    linker = SchemaLinker(inspector=mock_inspector, settings=settings)

    result = linker.link("What is the status?")

    assert result.relevant_tables == ["orders", "payments"]
    assert result.ambiguities == [
        "La colonne « status » correspond à plusieurs tables "
        "(orders, payments); précisez la table souhaitée."
    ]
    assert result.relevant_relationships == []


def test_schema_linking_resolves_duplicate_column_with_table_qualifier():
    schema = _schema_with_tables(
        {
            "orders": {"order_id": ("integer", True), "status": ("text", False)},
            "payments": {
                "payment_id": ("integer", True),
                "status": ("text", False),
            },
        }
    )
    settings = _settings("commerce", tuple(schema.tables))
    mock_inspector = MagicMock()
    mock_inspector.introspect.return_value = schema
    linker = SchemaLinker(inspector=mock_inspector, settings=settings)

    result = linker.link("What is the status for orders?")

    assert result.relevant_tables == ["orders"]
    assert result.ambiguities == []


def test_schema_linking_does_not_claim_unknown_relationships():
    schema = _schema_with_tables(
        {
            "sales": {"sale_id": ("integer", True), "region_name": ("text", False)},
            "regions": {"region_id": ("integer", True), "region_name": ("text", False)},
        }
    )
    settings = _settings("analytics", tuple(schema.tables))
    mock_inspector = MagicMock()
    mock_inspector.introspect.return_value = schema
    linker = SchemaLinker(inspector=mock_inspector, settings=settings)

    result = linker.link("Sales by region name")

    assert result.relevant_tables == ["sales", "regions"]
    assert result.relevant_relationships == []
    assert len(result.ambiguities) == 1
    assert "Aucune relation connue" in result.ambiguities[0]
    assert result.context_schema_ddl == ""


def test_arxiv_keywords_do_not_expand_user_dataset_selection():
    schema = _schema_with_tables(
        {
            "documents": {"document_id": ("integer", True), "body": ("text", False)},
            "arxiv_papers": {"id": ("text", True), "abstract": ("text", False)},
        }
    )
    settings = _settings("customer_documents", ("documents",))
    mock_inspector = MagicMock()
    mock_inspector.introspect.return_value = schema
    linker = SchemaLinker(inspector=mock_inspector, settings=settings)

    result = linker.link("How many arXiv papers?")

    assert result.relevant_tables == []
    assert result.context_schema_ddl == ""


def test_schema_linking_handles_an_empty_schema_without_fallback():
    mock_inspector = MagicMock()
    mock_inspector.introspect.return_value = DatabaseSchema()
    settings = _settings("empty_dataset", ("missing_table",))
    linker = SchemaLinker(inspector=mock_inspector, settings=settings)

    result = linker.link("How many customers?")

    assert result.relevant_tables == []
    assert result.relevant_columns == {}
    assert result.relevant_relationships == []
    assert result.context_schema_ddl == ""


def test_schema_linking_discovers_tables_and_relationships_from_an_olist_schema():
    schema = DatabaseSchema()
    orders = TableMetadata(name="orders")
    orders.columns["order_id"] = ColumnMetadata(
        name="order_id",
        type_name="INTEGER",
        nullable=False,
        is_primary_key=True,
    )
    orders.columns["customer_id"] = ColumnMetadata(
        name="customer_id",
        type_name="INTEGER",
        nullable=False,
        is_primary_key=False,
    )
    customers = TableMetadata(name="customers")
    customers.columns["customer_id"] = ColumnMetadata(
        name="customer_id",
        type_name="INTEGER",
        nullable=False,
        is_primary_key=True,
    )
    relationship = schema_linking.ForeignKeyMetadata(
        constrained_table="orders",
        constrained_column="customer_id",
        referred_table="customers",
        referred_column="customer_id",
    )
    orders.foreign_keys.append(relationship)
    schema.tables = {"orders": orders, "customers": customers}
    schema.foreign_keys = [relationship]

    mock_inspector = MagicMock()
    mock_inspector.introspect.return_value = schema
    settings = schema_linking.get_settings()
    settings = settings.__class__(
        db=settings.db.__class__(
            name="olist",
            allowed_query_tables=("orders", "customers"),
        ),
        llm=settings.llm,
    )
    linker = SchemaLinker(inspector=mock_inspector, settings=settings)

    result = linker.link("How many orders per customer?")

    assert result.relevant_tables == ["orders", "customers"]
    assert result.relevant_relationships == [
        "orders.customer_id = customers.customer_id"
    ]
    assert "TABLE orders:" in result.context_schema_ddl
    assert "TABLE customers:" in result.context_schema_ddl
    assert "[PK, NOT NULL]" in result.context_schema_ddl
    french_orders_result = linker.link(
        "Combien de commandes ont été passées au total ?"
    )
    assert french_orders_result.relevant_tables == ["orders"]

    french_customers_result = linker.link("Combien de clients ?")
    assert french_customers_result.relevant_tables == ["customers"]

    assert mock_inspector.introspect.call_count == 3


def test_schema_linking_does_not_fall_back_to_disallowed_physical_tables():
    mock_inspector = MagicMock()
    mock_inspector.introspect.return_value = _synthetic_schema()
    settings = schema_linking.get_settings()
    settings = settings.__class__(
        db=settings.db.__class__(
            name="empty_selection",
            allowed_query_tables=("not_in_schema",),
        ),
        llm=settings.llm,
    )
    linker = SchemaLinker(inspector=mock_inspector, settings=settings)

    result = linker.link("Show me a summary")

    assert result.relevant_tables == []
    assert result.context_schema_ddl == ""


def test_schema_linking_rejects_context_from_another_dataset():
    settings = Settings(
        db=DatabaseSettings(name="olist", allowed_query_tables=("orders",))
    )
    other_settings = Settings(
        db=DatabaseSettings(name="retail", allowed_query_tables=("sales",))
    )
    mock_inspector = MagicMock()
    linker = SchemaLinker(inspector=mock_inspector, settings=settings)

    with pytest.raises(DatasetContextMismatch):
        linker.link(
            "How many sales?",
            dataset_context=DatasetContext.from_settings(other_settings),
        )

    mock_inspector.introspect.assert_not_called()


def test_olist_payment_amount_resolves_to_payment_value():
    schema = _schema_with_tables(
        {
            "order_payments": {
                "order_id": ("integer", False),
                "payment_sequential": ("integer", False),
                "payment_type": ("text", False),
                "payment_installments": ("integer", False),
                "payment_value": ("numeric(12, 2)", False),
            }
        }
    )
    settings = _settings("olist", ("order_payments",))
    mock_inspector = MagicMock()
    mock_inspector.introspect.return_value = schema
    linker = SchemaLinker(inspector=mock_inspector, settings=settings)

    result = linker.link("Quel est le montant total des paiements ?")

    assert result.relevant_tables == ["order_payments"]
    assert "payment_value" in result.relevant_columns["order_payments"]
    assert result.ambiguities == []


def test_olist_vague_payment_aggregate_remains_ambiguous():
    schema = _schema_with_tables(
        {
            "order_payments": {
                "order_id": ("integer", False),
                "payment_sequential": ("integer", False),
                "payment_type": ("text", False),
                "payment_installments": ("integer", False),
                "payment_value": ("numeric(12, 2)", False),
            }
        }
    )
    settings = _settings("olist", ("order_payments",))
    mock_inspector = MagicMock()
    mock_inspector.introspect.return_value = schema
    linker = SchemaLinker(inspector=mock_inspector, settings=settings)

    result = linker.link("Quelle est la somme des paiements ?")

    assert any(
        "Plusieurs mesures numériques" in ambiguity
        for ambiguity in result.ambiguities
    )

