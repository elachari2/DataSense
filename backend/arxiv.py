"""Streaming reader and normalized schema for the arXiv metadata snapshot."""

import json
from datetime import date
from pathlib import Path
from typing import Any, Iterator, Mapping

from sqlalchemy import Column, Date, MetaData, Table, Text
from sqlalchemy.dialects.postgresql import JSONB


BASE_DIR = Path(__file__).resolve().parents[1]
ARXIV_DATASET_PATH = (
    BASE_DIR / "data" / "raw" / "arxiv-metadata-oai-snapshot.json"
)

arxiv_metadata = MetaData()
arxiv_papers = Table(
    "arxiv_papers",
    arxiv_metadata,
    Column("id", Text, primary_key=True),
    Column("submitter", Text),
    Column("authors", Text, nullable=False),
    Column("title", Text, nullable=False),
    Column("comments", Text),
    Column("journal_ref", Text),
    Column("doi", Text),
    Column("report_no", Text),
    Column("categories", Text, nullable=False),
    Column("license", Text),
    Column("abstract", Text, nullable=False),
    Column("versions", JSONB),
    Column("update_date", Date, nullable=False),
    Column("authors_parsed", JSONB),
)

_REQUIRED_TEXT_FIELDS = ("id", "authors", "title", "categories", "abstract")


def normalize_arxiv_record(
    record: Mapping[str, Any],
    *,
    source: str = "<record>",
    line_number: int = 1,
) -> dict[str, Any]:
    """Validate a source record and map its keys to database column names."""
    location = f"{source}:{line_number}"
    if not isinstance(record, Mapping):
        raise ValueError(f"{location}: expected a JSON object.")

    normalized: dict[str, Any] = {}
    for field in _REQUIRED_TEXT_FIELDS:
        value = record.get(field)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(
                f"{location}: required field {field!r} must be a non-empty string."
            )
        normalized[field] = value.strip()

    field_mapping = {
        "submitter": "submitter",
        "comments": "comments",
        "journal-ref": "journal_ref",
        "doi": "doi",
        "report-no": "report_no",
        "license": "license",
    }
    for source_field, target_field in field_mapping.items():
        value = record.get(source_field)
        if value is not None and not isinstance(value, str):
            raise ValueError(
                f"{location}: field {source_field!r} must be a string or null."
            )
        normalized[target_field] = value

    update_date = record.get("update_date")
    if not isinstance(update_date, str):
        raise ValueError(f"{location}: field 'update_date' must be an ISO date.")
    try:
        normalized["update_date"] = date.fromisoformat(update_date)
    except ValueError as error:
        raise ValueError(
            f"{location}: field 'update_date' must be an ISO date."
        ) from error

    for field in ("versions", "authors_parsed"):
        value = record.get(field)
        if value is not None and not isinstance(value, list):
            raise ValueError(f"{location}: field {field!r} must be a JSON array or null.")
        normalized[field] = value

    return normalized


def iter_arxiv_records(
    path: Path = ARXIV_DATASET_PATH,
) -> Iterator[dict[str, Any]]:
    """Read and normalize one JSON Lines record at a time."""
    if not path.is_file():
        raise FileNotFoundError(
            f"arXiv dataset not found at {path}. "
            "Place arxiv-metadata-oai-snapshot.json in data/raw/."
        )

    record_count = 0
    with path.open("r", encoding="utf-8") as source_file:
        for line_number, line in enumerate(source_file, start=1):
            try:
                record = json.loads(line)
            except json.JSONDecodeError as error:
                raise ValueError(
                    f"{path}:{line_number}: invalid JSON record."
                ) from error
            normalized = normalize_arxiv_record(
                record,
                source=str(path),
                line_number=line_number,
            )
            record_count += 1
            yield normalized
    if record_count == 0:
        raise ValueError(f"{path}: dataset contains no records.")
