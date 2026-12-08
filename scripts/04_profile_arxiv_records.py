from collections import Counter
from pathlib import Path
import sys

import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from backend.arxiv import iter_arxiv_records


REPORT_DIR = BASE_DIR / "reports"


def main() -> None:
    version_counts: Counter[int] = Counter()
    author_counts: Counter[int] = Counter()
    records = 0

    for record in iter_arxiv_records():
        records += 1
        version_counts[len(record["versions"] or [])] += 1
        author_counts[len(record["authors_parsed"] or [])] += 1

    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    rows = [
        {"measure": "versions", "count": count, "papers": papers}
        for count, papers in sorted(version_counts.items())
    ] + [
        {"measure": "parsed_authors", "count": count, "papers": papers}
        for count, papers in sorted(author_counts.items())
    ]
    pd.DataFrame(rows).to_csv(REPORT_DIR / "04_record_profile.csv", index=False)

    print(f"Records analyzed: {records:,}")
    print(f"Report written to {REPORT_DIR / '04_record_profile.csv'}")


if __name__ == "__main__":
    main()
