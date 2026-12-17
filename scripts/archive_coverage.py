"""Report genuine archive coverage from 2014 to the current year."""

import argparse
import json
from collections import Counter
from datetime import date
from pathlib import Path

from localized_directories import archive_periods


ROOT = Path(__file__).resolve().parents[1]


def coverage(rows):
    years = dict.fromkeys((str(year) for year in range(2014, date.today().year + 1)), 0)
    months, categories, countries, organizations = Counter(), Counter(), Counter(), Counter()
    for row in rows:
        year, month = archive_periods(row)
        years[year] = years.get(year, 0) + 1
        if month:
            months[month] += 1
        categories[row["category"]] += 1
        countries[row["country"]] += 1
        organizations[row["organization"]] += 1
    return {"total": len(rows), "years": years, "months": dict(months), "categories": dict(categories),
            "countries": dict(countries), "organizations": dict(organizations),
            "unrepresented_years": [year for year, count in years.items() if not count]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pending", type=Path, help="Optional private catalogue path; output remains in the caller's workspace.")
    args = parser.parse_args()
    catalogue = json.loads((ROOT / "content/articles.json").read_text(encoding="utf-8"))
    report = {"checked_on": date.today().isoformat(), "public": coverage([item for item in catalogue if item.get("published_at")])}
    if args.pending:
        report["pending"] = coverage(json.loads(args.pending.read_text(encoding="utf-8")))
    print(json.dumps(report, ensure_ascii=False, indent=2))
