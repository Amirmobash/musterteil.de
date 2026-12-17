"""Emit the mandatory V8 live search queries for the selected research tier."""

import argparse
import json
from datetime import date
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def quoted_terms(items):
    return "(" + " OR ".join(f'"{item}"' for item in items) + ")"


def queries(matrix, expansions, tier, inspection=None, year=None):
    rows = []
    languages = matrix["languages"]
    if set(expansions) != set(matrix["mandatory_daily_languages"]):
        raise ValueError("Expanded vocabulary must cover the 13 mandatory languages.")
    if [row["code"] for row in languages] != matrix["mandatory_daily_languages"]:
        raise ValueError("Search rows must match the ordered mandatory language list.")
    if inspection and set(inspection["languages"]) != set(matrix["mandatory_daily_languages"]):
        raise ValueError("Inspection vocabulary must cover every research language")
    for row in languages:
        code = row["code"]
        topics = row["topics"]
        if set(topics) != set(matrix["topic_ids"]) or not expansions[code]:
            raise ValueError(f"Incomplete search vocabulary: {code}")
        values = list(topics.values())
        families = {
            "manufacturing": quoted_terms(values[:6]),
            "industrial_processes": quoted_terms(values[6:]),
            "extended_technical_vocabulary": " OR ".join(expansions[code]),
            "linkedin": f'site:linkedin.com/posts {quoted_terms((row["seed"], values[1], values[2]))}',
        }
        if inspection:
            groups = inspection["languages"][code]
            names = ("surface", "geometry", "testing", "quality")
            families.update({f"inspection_{name}": quoted_terms(group.split("|"))
                             for name, group in zip(names, groups, strict=True)})
        for family, query in families.items():
            time_range = f" after:{year}-01-01 before:{year + 1}-01-01" if year else ""
            rows.append({"language": code, "family": family, "query": query + time_range,
                         "recency_days": tier["window_days"]})
    if inspection:
        for supplier in inspection["suppliers"]:
            rows.append({"language": "multi", "family": "inspection_watchlist", "query": f'"{supplier}" cable inspection{time_range}',
                         "recency_days": tier["window_days"]})
    return rows


def main():
    matrix = json.loads((ROOT / "research" / "languages.json").read_text(encoding="utf-8"))
    expanded = json.loads((ROOT / "research" / "expanded_terms.json").read_text(encoding="utf-8"))
    inspection = json.loads((ROOT / "research" / "inspection_terms.json").read_text(encoding="utf-8"))
    tiers = {tier["id"]: tier for tier in matrix["fallback_tiers"]}
    tiers["year"] = {"window_days": None}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tier", choices=tiers)
    parser.add_argument("--year", type=int, help="Historical source year, starting at 2014")
    args = parser.parse_args()
    year = args.year or (date.today().year if args.tier == "year" else None)
    if year and (args.tier not in {"archive", "year"} or not 2014 <= year <= date.today().year):
        parser.error("--year requires the archive/year tier and a year from 2014 to the present")
    print(json.dumps(queries(matrix, expanded, tiers[args.tier], inspection, year), ensure_ascii=False))


if __name__ == "__main__":
    main()
