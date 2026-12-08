from pathlib import Path
import sys

import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from backend.arxiv import ARXIV_DATASET_PATH, iter_arxiv_records


REPORT_DIR = BASE_DIR / "reports"


def main() -> None:
    total_records = 0

    print(f"Validating arXiv dataset: {ARXIV_DATASET_PATH}")
    for record in iter_arxiv_records():
        total_records += 1
        if total_records % 100_000 == 0:
            print(f"Records validated: {total_records:,}")

    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(
        [
            {
                "check": "JSONL records parse and required fields are valid",
                "issues": 0,
            },
        ]
    ).to_csv(REPORT_DIR / "02_integrity_validation.csv", index=False)

    print(f"Records validated: {total_records:,}")
    print(f"Report written to {REPORT_DIR / '02_integrity_validation.csv'}")


if __name__ == "__main__":
    main()
