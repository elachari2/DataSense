"""Fetch a reproducible, multi-category arXiv metadata sample via the official Atom API."""

from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sys
import time
from typing import Any, Callable, Iterable
from urllib.parse import urlencode
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from backend.arxiv import ARXIV_DATASET_PATH, normalize_arxiv_record

ARXIV_API_ENDPOINT = "https://export.arxiv.org/api/query"
DEFAULT_CATEGORIES = ("cs.AI", "cs.LG", "cs.CL")
DEFAULT_YEARS = (2019, 2020, 2021, 2022, 2023, 2024)
DEFAULT_STATE_PATH = BASE_DIR / "data" / "raw" / "arxiv_fetch_state.json"
DEFAULT_MANIFEST_PATH = BASE_DIR / "data" / "raw" / "arxiv_sample_manifest.json"

ATOM_NS = "http://www.w3.org/2005/Atom"
ARXIV_NS = "http://arxiv.org/schemas/atom"
NS = {"atom": ATOM_NS, "arxiv": ARXIV_NS}
VERSION_SUFFIX_RE = re.compile(r"v(\d+)$")


def _clean_whitespace(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = " ".join(value.split())
    return cleaned or None


def _extract_arxiv_id(entry_id: str) -> tuple[str, str | None]:
    raw_id = entry_id.strip().rsplit("/abs/", 1)[-1].strip()
    match = VERSION_SUFFIX_RE.search(raw_id)
    if match:
        version_tag = f"v{match.group(1)}"
        canonical_id = raw_id[: match.start()]
        return canonical_id, version_tag
    return raw_id, None


def _parse_authors_parsed(author_names: list[str]) -> list[list[str]]:
    parsed: list[list[str]] = []
    for full_name in author_names:
        parts = full_name.strip().split()
        if not parts:
            continue
        if len(parts) == 1:
            parsed.append([parts[0], "", ""])
        else:
            parsed.append([parts[-1], " ".join(parts[:-1]), ""])
    return parsed


def _format_rfc2822_created(iso_timestamp: str | None) -> str | None:
    if not iso_timestamp:
        return None
    try:
        dt = datetime.fromisoformat(iso_timestamp.replace("Z", "+00:00"))
        return dt.astimezone(timezone.utc).strftime("%a, %d %b %Y %H:%M:%S GMT")
    except ValueError:
        return iso_timestamp


def parse_atom_feed(xml_payload: str | bytes) -> list[dict[str, Any]]:
    """Convert an arXiv Atom XML response into raw JSONL-compatible dictionaries."""
    root = ET.fromstring(xml_payload)
    records: list[dict[str, Any]] = []

    for entry in root.findall("atom:entry", NS):
        id_el = entry.find("atom:id", NS)
        title_el = entry.find("atom:title", NS)
        summary_el = entry.find("atom:summary", NS)
        updated_el = entry.find("atom:updated", NS)
        published_el = entry.find("atom:published", NS)

        if id_el is None or not (id_el.text or "").strip():
            continue

        arxiv_id, version_tag = _extract_arxiv_id(id_el.text or "")
        if not arxiv_id or "api/errors" in arxiv_id:
            continue

        author_names = [
            name
            for name in (
                _clean_whitespace(author.findtext("atom:name", default="", namespaces=NS))
                for author in entry.findall("atom:author", NS)
            )
            if name
        ]
        authors_str = ", ".join(author_names)
        title = _clean_whitespace(title_el.text if title_el is not None else None) or ""
        abstract = _clean_whitespace(summary_el.text if summary_el is not None else None) or ""

        raw_categories = [
            cat.attrib.get("term", "").strip()
            for cat in entry.findall("atom:category", NS)
            if cat.attrib.get("term", "").strip()
        ]
        primary_cat_el = entry.find("arxiv:primary_category", NS)
        if primary_cat_el is not None:
            primary_term = (primary_cat_el.attrib.get("term") or "").strip()
            if primary_term and primary_term not in raw_categories:
                raw_categories.insert(0, primary_term)
        categories_str = " ".join(dict.fromkeys(raw_categories))

        updated_raw = (
            (updated_el.text if updated_el is not None else None)
            or (published_el.text if published_el is not None else None)
            or ""
        ).strip()
        update_date = updated_raw[:10]

        comment = _clean_whitespace(entry.findtext("arxiv:comment", default=None, namespaces=NS))
        journal_ref = _clean_whitespace(
            entry.findtext("arxiv:journal_ref", default=None, namespaces=NS)
        )
        doi = _clean_whitespace(entry.findtext("arxiv:doi", default=None, namespaces=NS))

        versions: list[dict[str, str]] = []
        created_published = _format_rfc2822_created(
            published_el.text if published_el is not None else None
        )
        created_updated = _format_rfc2822_created(
            updated_el.text if updated_el is not None else None
        )
        if version_tag and version_tag != "v1":
            if created_published:
                versions.append({"version": "v1", "created": created_published})
            versions.append(
                {
                    "version": version_tag,
                    "created": created_updated or created_published or "",
                }
            )
        elif version_tag or created_published:
            versions.append(
                {
                    "version": version_tag or "v1",
                    "created": created_published or created_updated or "",
                }
            )

        raw_record: dict[str, Any] = {
            "id": arxiv_id,
            "submitter": author_names[0] if author_names else None,
            "authors": authors_str,
            "title": title,
            "comments": comment,
            "journal-ref": journal_ref,
            "doi": doi,
            "report-no": None,
            "categories": categories_str,
            "license": None,
            "abstract": abstract,
            "versions": versions or None,
            "update_date": update_date,
            "authors_parsed": _parse_authors_parsed(author_names) or None,
        }
        # Validate immediately with the project normalizer so invalid rows fail fast.
        normalize_arxiv_record(raw_record, source=ARXIV_API_ENDPOINT, line_number=len(records) + 1)
        records.append(raw_record)

    return records


def _fetch_atom_page(
    search_query: str,
    start: int,
    max_results: int,
    timeout_seconds: float = 30.0,
    max_retries: int = 3,
) -> bytes:
    params = urlencode(
        {
            "search_query": search_query,
            "start": start,
            "max_results": max_results,
            "sortBy": "submittedDate",
            "sortOrder": "ascending",
        }
    )
    url = f"{ARXIV_API_ENDPOINT}?{params}"
    headers = {"User-Agent": "DataSense-arXiv-Fetcher/1.0 (academic-project)"}
    last_error: Exception | None = None

    for attempt in range(max_retries + 1):
        try:
            req = Request(url, headers=headers)
            with urlopen(req, timeout=timeout_seconds) as response:
                return response.read()
        except Exception as exc:
            last_error = exc
            if attempt < max_retries:
                time.sleep(min(2.0 * (2**attempt), 15.0))
    raise RuntimeError(f"Failed to fetch arXiv API query {search_query!r}: {last_error}")


def _load_existing_records(output_path: Path) -> dict[str, dict[str, Any]]:
    records_by_id: dict[str, dict[str, Any]] = {}
    if not output_path.is_file():
        return records_by_id
    with output_path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            stripped = line.strip()
            if not stripped:
                continue
            raw = json.loads(stripped)
            normalize_arxiv_record(raw, source=str(output_path), line_number=line_number)
            records_by_id[raw["id"]] = raw
    return records_by_id


def _load_state(state_path: Path) -> set[str]:
    if not state_path.is_file():
        return set()
    payload = json.loads(state_path.read_text(encoding="utf-8"))
    return set(payload.get("completed_slices", []))


def _save_state(state_path: Path, completed_slices: Iterable[str]) -> None:
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(
        json.dumps(
            {
                "completed_slices": sorted(set(completed_slices)),
                "last_updated_utc": datetime.now(timezone.utc).isoformat(),
            },
            indent=2,
        ),
        encoding="utf-8",
    )


def _write_jsonl_and_manifest(
    records_by_id: dict[str, dict[str, Any]],
    output_path: Path,
    manifest_path: Path,
    categories: tuple[str, ...],
    years: tuple[int, ...],
    max_per_slice: int,
) -> dict[str, Any]:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    ordered = [records_by_id[key] for key in sorted(records_by_id)]
    tmp_path = output_path.with_suffix(".json.tmp")
    with tmp_path.open("w", encoding="utf-8") as handle:
        for record in ordered:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    tmp_path.replace(output_path)

    year_counts: Counter[str] = Counter()
    category_counts: Counter[str] = Counter()
    for record in ordered:
        year_counts[record["update_date"][:4]] += 1
        category_counts.update(record["categories"].split())

    manifest = {
        "source": "arXiv Official Atom API",
        "api_endpoint": ARXIV_API_ENDPOINT,
        "fetched_at_utc": datetime.now(timezone.utc).isoformat(),
        "output_file": str(output_path.relative_to(BASE_DIR))
        if output_path.is_relative_to(BASE_DIR)
        else str(output_path),
        "selection_criteria": {
            "target_categories": list(categories),
            "submitted_years": list(years),
            "max_per_category_year_slice": max_per_slice,
            "categories_mutually_exclusive": False,
        },
        "total_records": len(ordered),
        "size_bytes": output_path.stat().st_size,
        "update_year_distribution": dict(sorted(year_counts.items())),
        "top_categories": dict(category_counts.most_common(15)),
    }
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    return manifest


def fetch_arxiv_sample(
    *,
    categories: tuple[str, ...] = DEFAULT_CATEGORIES,
    years: tuple[int, ...] = DEFAULT_YEARS,
    max_per_slice: int = 45,
    page_size: int = 45,
    delay_seconds: float = 3.1,
    output_path: Path = ARXIV_DATASET_PATH,
    state_path: Path = DEFAULT_STATE_PATH,
    manifest_path: Path = DEFAULT_MANIFEST_PATH,
    reset: bool = False,
    fetcher: Callable[[str, int, int], bytes] | None = None,
) -> dict[str, Any]:
    """Fetch a resumable, deduplicated arXiv sample across category/year slices."""
    if max_per_slice < 1 or page_size < 1:
        raise ValueError("max_per_slice and page_size must be positive.")

    records_by_id = {} if reset else _load_existing_records(output_path)
    completed_slices = set() if reset else _load_state(state_path)
    fetch_fn = fetcher or _fetch_atom_page

    for category in categories:
        for year in years:
            slice_key = f"{category}:{year}"
            if slice_key in completed_slices:
                continue

            search_query = (
                f"cat:{category} AND submittedDate:[{year}01010000 TO {year}12312359]"
            )
            fetched_for_slice = 0
            start = 0
            while fetched_for_slice < max_per_slice:
                batch_limit = min(page_size, max_per_slice - fetched_for_slice)
                payload = fetch_fn(search_query, start, batch_limit)
                parsed_records = parse_atom_feed(payload)
                if not parsed_records:
                    break
                for rec in parsed_records:
                    records_by_id[rec["id"]] = rec
                fetched_for_slice += len(parsed_records)
                start += len(parsed_records)
                if len(parsed_records) < batch_limit:
                    break
                if delay_seconds > 0:
                    time.sleep(delay_seconds)

            completed_slices.add(slice_key)
            _save_state(state_path, completed_slices)
            _write_jsonl_and_manifest(
                records_by_id,
                output_path,
                manifest_path,
                categories,
                years,
                max_per_slice,
            )
            print(
                f"Slice {slice_key} complete: {fetched_for_slice} records "
                f"(total unique: {len(records_by_id)})"
            )
            if delay_seconds > 0:
                time.sleep(delay_seconds)

    return _write_jsonl_and_manifest(
        records_by_id,
        output_path,
        manifest_path,
        categories,
        years,
        max_per_slice,
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Fetch a reproducible arXiv sample via the official Atom API."
    )
    parser.add_argument(
        "--categories",
        nargs="+",
        default=list(DEFAULT_CATEGORIES),
        help="arXiv category codes to sample (default: cs.AI cs.LG cs.CL).",
    )
    parser.add_argument(
        "--years",
        nargs="+",
        type=int,
        default=list(DEFAULT_YEARS),
        help="Submitted years to cover (default: 2019..2024).",
    )
    parser.add_argument(
        "--max-per-slice",
        type=int,
        default=45,
        help="Maximum papers fetched per (category, year) slice.",
    )
    parser.add_argument(
        "--delay-seconds",
        type=float,
        default=3.1,
        help="Delay between API requests to respect arXiv rate limits.",
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Discard existing local sample/state and fetch from scratch.",
    )
    args = parser.parse_args()

    manifest = fetch_arxiv_sample(
        categories=tuple(args.categories),
        years=tuple(args.years),
        max_per_slice=args.max_per_slice,
        delay_seconds=args.delay_seconds,
        reset=args.reset,
    )
    print(
        f"arXiv sample ready: {manifest['total_records']} records "
        f"({manifest['size_bytes']:,} bytes) -> {manifest['output_file']}"
    )


if __name__ == "__main__":
    main()
