import argparse
from itertools import islice
from pathlib import Path
import sys
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from backend.arxiv import arxiv_papers, iter_arxiv_records
from src.db import get_engine


def import_records(batch_size: int = 2_000, limit: Optional[int] = None) -> int:
    if batch_size < 1:
        raise ValueError("batch_size must be greater than zero.")
    if limit is not None and limit < 1:
        raise ValueError("limit must be greater than zero.")

    engine = get_engine()
    inserted = 0
    processed = 0
    records = iter_arxiv_records()
    if limit is not None:
        records = islice(records, limit)

    try:
        with engine.connect() as connection:
            existing = connection.execute(
                select(func.count()).select_from(arxiv_papers)
            ).scalar_one()
        print(f"Existing arXiv papers in PostgreSQL: {existing:,}")

        batch = []
        for record in records:
            batch.append(record)
            if len(batch) == batch_size:
                inserted += _insert_batch(engine, batch)
                processed += len(batch)
                batch.clear()
                print(f"Processed: {processed:,}; inserted: {inserted:,}")

        if batch:
            inserted += _insert_batch(engine, batch)
            processed += len(batch)

        print(
            f"Import finished. Processed: {processed:,}; "
            f"inserted: {inserted:,}; already present or duplicate: "
            f"{processed - inserted:,}."
        )
    finally:
        engine.dispose()
    return inserted


def _insert_batch(engine, batch: list[dict]) -> int:
    statement = insert(arxiv_papers).on_conflict_do_nothing(
        index_elements=[arxiv_papers.c.id]
    )
    with engine.begin() as connection:
        result = connection.execute(statement, batch)
    return result.rowcount


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Stream arXiv JSONL metadata into PostgreSQL."
    )
    parser.add_argument("--batch-size", type=int, default=2_000)
    parser.add_argument(
        "--limit",
        type=int,
        help="Import only the first N records, useful for a smoke test.",
    )
    args = parser.parse_args()
    import_records(batch_size=args.batch_size, limit=args.limit)


if __name__ == "__main__":
    main()
