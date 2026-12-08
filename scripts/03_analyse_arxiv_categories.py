from collections import Counter
from pathlib import Path
import sys

import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from backend.arxiv import iter_arxiv_records


REPORT_DIR = BASE_DIR / "reports"


def main() -> None:
    category_counts: Counter[str] = Counter()
    year_counts: Counter[int] = Counter()

    for record in iter_arxiv_records():
        year_counts[record["update_date"].year] += 1
        category_counts.update(record["categories"].split())

    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(
        [
            {"category": category, "paper_count": count}
            for category, count in category_counts.most_common()
        ]
    ).to_csv(REPORT_DIR / "03_category_counts.csv", index=False)
    pd.DataFrame(
        [
            {"year": year, "paper_count": count}
            for year, count in sorted(year_counts.items())
        ]
    ).to_csv(REPORT_DIR / "03_update_year_counts.csv", index=False)

    print(f"Categories analyzed: {len(category_counts):,}")
    print(f"Reports written to {REPORT_DIR}")


if __name__ == "__main__":
    main()
