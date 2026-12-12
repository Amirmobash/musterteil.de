"""Measure editorial backlog without changing approvals or publication."""
import json
from pathlib import Path
from collections import Counter
ROOT = Path(__file__).resolve().parents[1]
LANGS = ("de", "en", "zh-Hans", "ja", "ko", "fr", "it", "es", "ru", "pt", "tr", "fa", "he")
FIELDS = ("title", "summary", "principle", "novelty", "specifications", "advantages", "limitations", "applications", "assessment", "maturity")
def main():
    rows = json.loads((ROOT / "content/articles.json").read_text(encoding="utf-8"))
    counts = Counter()
    gaps = []
    for row in rows:
        images = ([row["image"]] if row.get("image") else []) + row.get("figures", [])
        valid = [im for im in images if all(im.get(k) for k in ("path", "rights", "credit", "source_url")) and (ROOT / im["path"]).is_file()]
        if row.get("image") and row["image"] in valid:
            counts["primary_image_record_present"] += 1
        missing = []
        for lang in LANGS:
            prose = row.get(lang, {})
            fields = [k for k in FIELDS if not str(prose.get(k, "")).strip()]
            route = ROOT / ("" if lang == "de" else lang) / "articles" / row["slug"] / "index.html"
            if not fields and route.is_file():
                counts["full_fields_and_route:" + lang] += 1
            else:
                missing.append(lang)
        words = sum(len(str(row.get("en", {}).get(k, "")).split()) for k in FIELDS)
        gaps.append({"slug": row["slug"], "primary_image_record_present": bool(row.get("image") and row["image"] in valid), "missing_full_fields_or_route": missing, "english_word_count": words, "source_count": len(row.get("sources", []))})
    report = {"articles": len(rows), "target_article_language_pairs": len(rows) * len(LANGS), "primary_image_records": counts["primary_image_record_present"], "full_fields_and_route_by_language": {l: counts["full_fields_and_route:" + l] for l in LANGS}, "gaps": gaps, "note": "Structural audit only: does not establish translation accuracy, image permission, link liveness or editorial approval."}
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == "__main__":
    main()
