"""Measure complete article editions and recorded media provenance."""
import argparse
import json
from collections import Counter
from pathlib import Path

from article_enhancements import load_article_editions
from localized_editions import EDITIONS, edition_path

ROOT = Path(__file__).resolve().parents[1]


def build_report(destination):
    rows = json.loads((ROOT / "content/articles.json").read_text(encoding="utf-8"))
    editions = load_article_editions(ROOT, rows)
    fields = editions["keys"]
    counts = Counter()
    gaps = []
    for row in rows:
        slug = row["slug"]
        images = ([row["image"]] if row.get("image") else []) + row.get("figures", [])
        valid = [im for im in images if all(im.get(k) for k in ("path", "rights", "credit", "source_url")) and (ROOT / im["path"]).is_file()]
        has_primary = bool(row.get("image") and row["image"] in valid)
        counts["primary_image_record_present"] += has_primary
        counts["article_with_image_record"] += bool(valid)
        missing = []
        translated = editions["articles"].get(slug, {}).get("versions", {})
        for lang in EDITIONS:
            prose = row[lang] if lang in {"de", "en"} else translated.get(lang, {})
            route = destination / edition_path(lang, f"articles/{slug}").strip("/") / "index.html"
            if all(isinstance(prose.get(key), str) and prose[key].strip() for key in fields) and route.is_file():
                counts[lang] += 1
            else:
                missing.append(lang)
        words = sum(len(row["en"][key].split()) for key in fields)
        gaps.append({"slug": slug, "primary_image_record_present": has_primary,
                     "missing_full_fields_or_route": missing,
                     "english_word_count": words, "source_count": len(row["sources"])})
    target = len(rows) * len(EDITIONS)
    return {"articles": len(rows), "target_article_language_pairs": target,
            "primary_image_records": counts["primary_image_record_present"],
            "articles_without_image_records": len(rows) - counts["article_with_image_record"],
            "full_fields_and_route_by_language": {lang: counts[lang] for lang in EDITIONS},
            "missing_article_language_pairs": target - sum(counts[lang] for lang in EDITIONS),
            "gaps": gaps, "note": "Structural verification of source-bound translations and media records."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", nargs="?", type=Path, default=ROOT)
    parser.add_argument("--require-complete", action="store_true", help="Fail if any article edition is missing.")
    args = parser.parse_args()
    report = build_report(args.destination.resolve())
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if args.require_complete and report["missing_article_language_pairs"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
