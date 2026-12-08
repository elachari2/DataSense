
"""Tests for dataset storage validation and behavior."""

import re

import pandas as pd
import pytest

from backend.ingestion.dataset_storage import _validate_dataset, store_dataset


# -------------------------
# Validation tests
# -------------------------

def test_valid_dataset():
    data = pd.DataFrame({
        "id": [1, 2],
        "name": ["Salma", "Sara"],
    })
    _validate_dataset(data, "customers.csv")


def test_reject_non_dataframe():
    with pytest.raises(TypeError):
        _validate_dataset([1, 2, 3], "data.csv")


def test_reject_empty_dataset():
    data = pd.DataFrame()
    with pytest.raises(ValueError, match="aucune ligne"):
        _validate_dataset(data, "empty.csv")


def test_reject_duplicate_columns():
    data = pd.DataFrame([[1, 2]], columns=["name", "name"])
    with pytest.raises(ValueError, match="dupliqués"):
        _validate_dataset(data, "customers.csv")


def test_reject_empty_filename():
    data = pd.DataFrame({"id": [1]})
    with pytest.raises(ValueError, match="obligatoire"):
        _validate_dataset(data, "")


def test_reject_non_string_column_name():
    data = pd.DataFrame([[1]], columns=[123])
    with pytest.raises(ValueError, match="chaînes"):
        _validate_dataset(data, "data.csv")


def test_reject_column_name_too_long():
    data = pd.DataFrame([[1]], columns=["a" * 64])
    with pytest.raises(ValueError, match="limite PostgreSQL"):
        _validate_dataset(data, "data.csv")


# -------------------------
# Fake PostgreSQL connection
# -------------------------

class FakeConnection:
    def __init__(self):
        self.executed_queries = []

    def execute(self, statement, parameters=None):
        self.executed_queries.append({
            "sql": str(statement),
            "parameters": parameters,
        })


class FakeTransaction:
    def __init__(self, connection):
        self.connection = connection
        self.rolled_back = False
        self.committed = False

    def __enter__(self):
        return self.connection

    def __exit__(self, exc_type, exc_value, traceback):
        if exc_type:
            self.rolled_back = True
        else:
            self.committed = True
        return False


class FakeEngine:
    def __init__(self):
        self.connection = FakeConnection()
        self.transaction = FakeTransaction(self.connection)

    def begin(self):
        return self.transaction


# -------------------------
# Storage tests
# -------------------------

def test_store_dataset_creates_unique_table_and_metadata(monkeypatch):
    fake_engine = FakeEngine()
    monkeypatch.setattr(
        "backend.ingestion.dataset_storage.get_engine",
        lambda: fake_engine,
    )

    to_sql_calls = []

    def fake_to_sql(self, **kwargs):
        to_sql_calls.append(kwargs)

    monkeypatch.setattr(pd.DataFrame, "to_sql", fake_to_sql)

    data = pd.DataFrame({
        "id": [1, 2],
        "name": ["Laptop", "Phone"],
    })

    result = store_dataset(data, "products.csv")

    assert result["original_filename"] == "products.csv"
    assert result["schema"] == "user_datasets"
    assert result["row_count"] == 2
    assert result["column_count"] == 2
    assert result["is_active"] is True

    assert re.fullmatch(r"dataset_[0-9a-f]{32}", result["table_name"])
    assert len(result["dataset_id"]) == 32

    assert len(to_sql_calls) == 1
    assert to_sql_calls[0]["name"] == result["table_name"]
    assert to_sql_calls[0]["schema"] == "user_datasets"
    assert to_sql_calls[0]["if_exists"] == "fail"
    assert to_sql_calls[0]["index"] is False

    insert_query = fake_engine.connection.executed_queries[-1]
    assert "INSERT INTO user_datasets.dataset_metadata" in insert_query["sql"]
    assert insert_query["parameters"]["row_count"] == 2
    assert insert_query["parameters"]["column_count"] == 2

    assert fake_engine.transaction.committed is True
    assert fake_engine.transaction.rolled_back is False


def test_store_dataset_deactivates_previous_dataset(monkeypatch):
    fake_engine = FakeEngine()
    monkeypatch.setattr(
        "backend.ingestion.dataset_storage.get_engine",
        lambda: fake_engine,
    )
    monkeypatch.setattr(
        pd.DataFrame,
        "to_sql",
        lambda self, **kwargs: None,
    )

    store_dataset(pd.DataFrame({"id": [1]}), "first.csv")

    update_queries = [
        query["sql"]
        for query in fake_engine.connection.executed_queries
        if "UPDATE user_datasets.dataset_metadata" in query["sql"]
    ]

    assert len(update_queries) == 1
    assert "SET is_active = FALSE" in update_queries[0]


def test_store_dataset_uses_safe_filename_parameter(monkeypatch):
    fake_engine = FakeEngine()
    monkeypatch.setattr(
        "backend.ingestion.dataset_storage.get_engine",
        lambda: fake_engine,
    )
    monkeypatch.setattr(
        pd.DataFrame,
        "to_sql",
        lambda self, **kwargs: None,
    )

    result = store_dataset(
        pd.DataFrame({"id": [1]}),
        "customers.csv",
    )

    insert_query = fake_engine.connection.executed_queries[-1]

    assert ":filename" in insert_query["sql"]
    assert insert_query["parameters"]["filename"] == "customers.csv"
    assert result["original_filename"] == "customers.csv"


def test_store_dataset_rolls_back_on_storage_error(monkeypatch):
    fake_engine = FakeEngine()
    monkeypatch.setattr(
        "backend.ingestion.dataset_storage.get_engine",
        lambda: fake_engine,
    )

    def failing_to_sql(self, **kwargs):
        raise RuntimeError("Erreur simulée pendant l'import")

    monkeypatch.setattr(pd.DataFrame, "to_sql", failing_to_sql)

    data = pd.DataFrame({"id": [1]})

    with pytest.raises(RuntimeError, match="Erreur simulée"):
        store_dataset(data, "failure.csv")

    assert fake_engine.transaction.rolled_back is True
    assert fake_engine.transaction.committed is False
