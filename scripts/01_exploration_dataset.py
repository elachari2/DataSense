from collections import Counter
from pathlib import Path
import sys

import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from backend.arxiv import ARXIV_DATASET_PATH, arxiv_papers, iter_arxiv_records


REPORT_DIR = BASE_DIR / "reports"


def main() -> None:
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    missing_counts: Counter[str] = Counter()
    total_records = 0

    print(f"Exploring arXiv dataset: {ARXIV_DATASET_PATH}")
    for record in iter_arxiv_records():
        total_records += 1
        for field, value in record.items():
            if value is None or value == "":
                missing_counts[field] += 1
        if total_records % 100_000 == 0:
            print(f"Records inspected: {total_records:,}")

    pd.DataFrame(
        [
            {
                "dataset": ARXIV_DATASET_PATH.name,
                "records": total_records,
                "fields": len(arxiv_papers.columns),
                "size_bytes": ARXIV_DATASET_PATH.stat().st_size,
            }
        ]
    ).to_csv(REPORT_DIR / "01_profiling_summary.csv", index=False)
    pd.DataFrame(
        [
            {"field": field, "missing_values": count}
            for field, count in sorted(missing_counts.items())
        ],
        columns=["field", "missing_values"],
    ).to_csv(REPORT_DIR / "01_missing_values.csv", index=False)

    print(f"Records inspected: {total_records:,}")
    print(f"Reports written to {REPORT_DIR}")


if __name__ == "__main__":
    main()
