"""Emit the mandatory V8 live search queries for the selected research tier."""

import argparse
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def quoted_terms(items):
    return "(" + " OR ".join(f'"{item}"' for item in items) + ")"


def queries(matrix, expansions, tier):
    rows = []
    languages = matrix["languages"]
    if set(expansions) != set(matrix["mandatory_daily_languages"]):
        raise ValueError("Expanded vocabulary must cover the 13 mandatory languages.")
    if [row["code"] for row in languages] != matrix["mandatory_daily_languages"]:
        raise ValueError("Search rows must match the ordered mandatory language list.")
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
        for family, query in families.items():
            rows.append({"language": code, "family": family, "query": query, "recency_days": tier["window_days"]})
    return rows


def main():
    matrix = json.loads((ROOT / "research" / "languages.json").read_text(encoding="utf-8"))
    expanded = json.loads((ROOT / "research" / "expanded_terms.json").read_text(encoding="utf-8"))
    tiers = {tier["id"]: tier for tier in matrix["fallback_tiers"]}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tier", choices=tiers)
    args = parser.parse_args()
    print(json.dumps(queries(matrix, expanded, tiers[args.tier]), ensure_ascii=False))


if __name__ == "__main__":
    main()
