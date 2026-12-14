"""Check mandatory publication media and translation backlog; no writes."""
import argparse
import json
from pathlib import Path
from urllib.parse import urlsplit
from release_gate import article_hash

ROOT = Path(__file__).resolve().parents[1]
LANGS = ("de", "en", "zh-Hans", "ja", "ko", "fr", "it", "es", "ru", "pt", "tr", "fa")
FIELDS = ("title", "summary", "principle", "novelty", "specifications", "advantages", "limitations", "applications", "assessment", "maturity")

def text(value):
    return isinstance(value, str) and bool(value.strip())

def https(value):
    if not text(value):
        return False
    parsed = urlsplit(value)
    return parsed.scheme == "https" and bool(parsed.hostname) and parsed.username is None

def media_ok(root, item):
    image = item.get("image")
    if not isinstance(image, dict):
        return False
    path = image.get("path", "")
    if not isinstance(path, str) or not path.startswith("assets/media/"):
        return False
    local = (root / path).resolve()
    return (local.is_relative_to((root / "assets/media").resolve()) and local.is_file()
            and local.stat().st_size > 0
            and all(text(image.get(k)) for k in ("credit", "rights", "de", "en"))
            and https(image.get("source_url")) and https(image.get("rights_url")))

def locale_data(root):
    path = root / "content/article_locales.json"
    return json.loads(path.read_text(encoding="utf-8")).get("articles", {}) if path.is_file() else {}

def missing_languages(item, locales):
    entry = locales.get(item["slug"], {})
    versions = entry.get("versions", {}) if entry.get("source_sha256") == article_hash(item) else {}
    return [lang for lang in LANGS if not all(text((item.get(lang) or versions.get(lang) or {}).get(k)) for k in FIELDS)]

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--enforce", action="store_true")
    args = parser.parse_args()
    rows = json.loads((ROOT / "content/articles.json").read_text(encoding="utf-8"))
    locales = locale_data(ROOT)
    public = [item for item in rows if item.get("published_at")]
    gaps = []
    for item in public:
        image_ok = media_ok(ROOT, item)
        missing = missing_languages(item, locales)
        primary = any(https(s.get("url")) and s.get("kind") not in {"linkedin","secondary","image","drawing","video"} for s in item.get("sources", []))
        if not image_ok or missing or not primary:
            gaps.append({"slug": item["slug"], "primary_image_record_complete": image_ok, "missing_full_languages": missing, "primary_source_present": primary})
    print(json.dumps({"public_records": len(public), "noncompliant_records": len(gaps), "missing_primary_image": sum(not x["primary_image_record_complete"] for x in gaps), "missing_full_translations": sum(len(x["missing_full_languages"]) for x in gaps), "gaps": gaps, "note": "Structural checks only: legal permission, relevance, source liveness, translation fidelity and actual rendered routes must also be verified."}, ensure_ascii=False, indent=2))
    if args.enforce and (gaps or not public):
        raise SystemExit("V12 publication blocked: resolve all image/source/translation gaps before deployment.")

if __name__ == "__main__":
    main()
