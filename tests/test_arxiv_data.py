from datetime import date
import importlib
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from sqlalchemy.dialects.postgresql import dialect

from backend.arxiv import arxiv_papers, iter_arxiv_records, normalize_arxiv_record


FIXTURE_PATH = Path(__file__).parent / "fixtures" / "arxiv_metadata.jsonl"


def test_reader_streams_and_normalizes_arxiv_jsonl_records():
    records = iter_arxiv_records(FIXTURE_PATH)

    first = next(records)
    second = next(records)

    assert first["id"] == "2401.00001"
    assert first["journal_ref"] == "Journal of Examples"
    assert first["report_no"] is None
    assert first["update_date"] == date(2024, 1, 3)
    assert first["authors_parsed"] == [["Author", "A."], ["Researcher", "B."]]
    assert second["id"] == "2401.00002"
    assert second["report_no"] == "EXAMPLE-2"


def test_reader_rejects_malformed_json_with_source_location(tmp_path):
    source = tmp_path / "broken.jsonl"
    source.write_text("{not-json}\n", encoding="utf-8")

    with pytest.raises(ValueError, match=r"broken.jsonl:1: invalid JSON"):
        next(iter_arxiv_records(source))


def test_normalizer_rejects_missing_required_fields():
    with pytest.raises(ValueError, match="required field 'id'"):
        normalize_arxiv_record(
            {
                "authors": "A. Author",
                "title": "Title",
                "categories": "cs.AI",
                "abstract": "Abstract",
                "update_date": "2024-01-03",
            }
        )


def test_normalizer_rejects_invalid_update_date():
    with pytest.raises(ValueError, match="update_date"):
        normalize_arxiv_record(
            {
                "id": "2401.00001",
                "authors": "A. Author",
                "title": "Title",
                "categories": "cs.AI",
                "abstract": "Abstract",
                "update_date": "not-a-date",
            }
        )


def test_reader_reports_a_missing_dataset_path(tmp_path):
    with pytest.raises(FileNotFoundError, match="Place arxiv-metadata-oai-snapshot"):
        next(iter_arxiv_records(tmp_path / "missing.jsonl"))


def test_importer_writes_normalized_records_in_resumable_batches(monkeypatch):
    importer = importlib.import_module("scripts.05_import_arxiv_postgresql")
    engine = MagicMock()
    engine.connect.return_value.__enter__.return_value.execute.return_value.scalar_one.return_value = 0
    engine.begin.return_value.__enter__.return_value.execute.return_value.rowcount = 1
    records = list(iter_arxiv_records(FIXTURE_PATH))
    monkeypatch.setattr(importer, "get_engine", lambda: engine)
    monkeypatch.setattr(importer, "iter_arxiv_records", lambda: iter(records))

    inserted = importer.import_records(batch_size=1)

    assert inserted == 2
    assert engine.begin.call_count == 2
    engine.dispose.assert_called_once()
    statement = engine.begin.return_value.__enter__.return_value.execute.call_args.args[0]
    compiled = str(statement.compile(dialect=dialect()))
    assert "ON CONFLICT (id) DO NOTHING" in compiled
