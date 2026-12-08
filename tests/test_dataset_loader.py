
from io import BytesIO

import pandas as pd
import pytest

from backend.ingestion.dataset_loader import (
    DatasetImportError,
    load_dataset,
)


def test_load_valid_csv():
    content = b"name,age\nSalma,22\nAli,25\n"

    data = load_dataset(BytesIO(content), "users.csv")

    assert isinstance(data, pd.DataFrame)
    assert data.shape == (2, 2)
    assert data["name"].tolist() == ["Salma", "Ali"]


def test_load_valid_json():
    content = b'[{"name":"Salma","age":22},{"name":"Ali","age":25}]'

    data = load_dataset(BytesIO(content), "users.json")

    assert isinstance(data, pd.DataFrame)
    assert data.shape == (2, 2)
    assert data["name"].tolist() == ["Salma", "Ali"]


def test_load_csv_with_utf8_bom():
    content = "\ufeffname,age\nSalma,22\n".encode("utf-8")

    data = load_dataset(BytesIO(content), "users.csv")

    assert data.columns.tolist() == ["name", "age"]


def test_reject_unsupported_format():
    with pytest.raises(DatasetImportError, match="Format non supporté"):
        load_dataset(BytesIO(b"data"), "users.xlsx")


def test_reject_empty_file():
    with pytest.raises(DatasetImportError, match="vide"):
        load_dataset(BytesIO(b""), "empty.csv")


def test_reject_invalid_csv():
    content = b'name,age\n"Salma,22\n'

    with pytest.raises(DatasetImportError):
        load_dataset(BytesIO(content), "invalid.csv")


def test_reject_invalid_json():
    content = b'{"name": "Salma", invalid}'

    with pytest.raises(DatasetImportError):
        load_dataset(BytesIO(content), "invalid.json")


def test_reject_missing_filename():
    with pytest.raises(DatasetImportError, match="nom du fichier"):
        load_dataset(BytesIO(b"data"))
