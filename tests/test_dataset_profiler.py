import pandas as pd
import pytest

from backend.ingestion.dataset_profiler import profile_dataset


def test_profile_basic_dataset():
    data = pd.DataFrame({
        "name": ["Salma", "Sara", "Yassine"],
        "age": [22, 24, 22],
    })

    result = profile_dataset(data)

    assert result["row_count"] == 3
    assert result["column_count"] == 2
    assert result["duplicate_rows"] == 0
    assert len(result["columns"]) == 2


def test_profile_missing_values():
    data = pd.DataFrame({
        "name": ["Salma", None, "Sara", None],
        "age": [22, 24, None, 25],
    })

    result = profile_dataset(data)

    name_profile = result["columns"][0]
    age_profile = result["columns"][1]

    assert name_profile["missing_count"] == 2
    assert name_profile["missing_percentage"] == 50.0
    assert age_profile["missing_count"] == 1
    assert age_profile["missing_percentage"] == 25.0


def test_profile_duplicate_rows():
    data = pd.DataFrame({
        "id": [1, 2, 2, 3],
        "name": ["A", "B", "B", "C"],
    })

    result = profile_dataset(data)

    assert result["duplicate_rows"] == 1


def test_profile_empty_column():
    data = pd.DataFrame({
        "name": ["Salma", "Sara"],
        "empty_column": [None, None],
    })

    result = profile_dataset(data)

    empty_profile = result["columns"][1]

    assert empty_profile["is_empty"] is True
    assert empty_profile["missing_count"] == 2
    assert any("entièrement vide" in item for item in result["recommendations"])


def test_profile_unique_values():
    data = pd.DataFrame({
        "city": ["Casablanca", "Rabat", "Casablanca", None],
    })

    result = profile_dataset(data)

    assert result["columns"][0]["unique_count"] == 2


def test_profile_preview_limit():
    data = pd.DataFrame({
        "id": range(20),
    })

    result = profile_dataset(data, preview_rows=5)

    assert len(result["preview"]) == 5


def test_profile_nested_json_values():
    data = pd.DataFrame({
        "customer": [
            {"name": "Salma", "city": "Casa"},
            {"name": "Salma", "city": "Casa"},
            {"name": "Sara", "city": "Rabat"},
        ],
        "tags": [["data", "AI"], ["data", "AI"], ["BI"]],
    })

    result = profile_dataset(data)

    assert result["duplicate_rows"] == 1
    assert result["columns"][0]["unique_count"] == 2


def test_profile_does_not_modify_original_data():
    data = pd.DataFrame({
        "name": ["Salma", None, "Sara"],
        "age": [22, 24, 25],
    })

    original = data.copy(deep=True)

    profile_dataset(data)

    pd.testing.assert_frame_equal(data, original)


def test_profile_rejects_invalid_input():
    with pytest.raises(TypeError):
        profile_dataset(["Salma", "Sara"])


def test_profile_rejects_invalid_preview_rows():
    data = pd.DataFrame({"id": [1, 2]})

    with pytest.raises(ValueError):
        profile_dataset(data, preview_rows=0)