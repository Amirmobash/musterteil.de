"""Enforce sources, image rights, complete texts and video reviews for every public article."""

import argparse
import hashlib
import json
from collections import Counter
from html import unescape
from pathlib import Path
from urllib.parse import urlsplit

from catalogue import load_article_editions
from article_videos import article_policy, load_video_reviews, render_videos
from localized_editions import FULL_EDITIONS, PUBLIC_EDITIONS, edition_path


ROOT = Path(__file__).resolve().parents[1]
DISCOVERY_ONLY = frozenset({"linkedin", "secondary", "image", "drawing", "video"})


def text(value):
    return isinstance(value, str) and bool(value.strip())


def https(value):
    if not text(value):
        return False
    target = urlsplit(value)
    return target.scheme == "https" and bool(target.hostname) and target.username is None


def image_ok(root, image, records):
    if not isinstance(image, dict):
        return False
    path = image.get("path")
    if not text(path) or not path.startswith("assets/media/"):
        return False
    local = (root / path).resolve()
    if (not local.is_relative_to((root / "assets/media").resolve()) or not local.is_file()
            or local.suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp", ".gif"}):
        return False
    evidence = records.get(path, {})
    if (not all(text(image.get(key)) for key in ("credit", "rights", *PUBLIC_EDITIONS))
            or not all(https(image.get(key)) for key in ("source_url", "rights_url"))
            or not https(evidence.get("permission_evidence_url"))):
        return False
    payload = local.read_bytes()
    recognizable = (payload.startswith((b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff", b"GIF8"))
                    or (payload.startswith(b"RIFF") and payload[8:12] == b"WEBP"))
    return recognizable and hashlib.sha256(payload).hexdigest() == evidence.get("sha256")


def publication_report(root, rows, rendered=None):
    data = load_article_editions(root, rows)
    rights_file = root / "content/image_rights.json"
    rights = json.loads(rights_file.read_text(encoding="utf-8")) if rights_file.is_file() else {}
    video_reviews = load_video_reviews(root)
    public = [item for item in rows if item.get("published_at")]
    counts = Counter()
    video_counts = dict(discovered=0, embedded=0, external=0, unavailable=0, awaiting_authorization=0)
    gaps = []
    for item in public:
        slug = item["slug"]
        image = "image" not in item or image_ok(root, item["image"], rights)
        figures = all(image_ok(root, figure, rights) for figure in item.get("figures", []))
        versions = data["articles"].get(slug, {}).get("versions", {})
        review = video_reviews.get(slug)
        videos = review["videos"] if review else []
        media_errors = [] if review else ["Missing dated video search review"]
        video_counts["discovered"] += len(videos)
        video_counts["embedded"] += sum(video["mode"] == "embed" for video in videos)
        video_counts["external"] += sum(video["mode"] == "external" for video in videos)
        video_counts["awaiting_authorization"] += sum(video.get("reason") == "permission_unverified" for video in videos)
        if review and not videos:
            video_counts[review["result"]] += 1
        missing = []
        for language in PUBLIC_EDITIONS:
            prose = item.get(language, {}) if language in FULL_EDITIONS else versions.get(language, {})
            complete = all(text(prose.get(field)) for field in data["keys"])
            if rendered is not None:
                path = edition_path(language, f"articles/{slug}").strip("/")
                candidate = rendered / path / "index.html"
                complete = complete and candidate.is_file()
                if complete:
                    html = candidate.read_text(encoding="utf-8")
                    if (render_videos(videos, language) not in html or '<iframe' in html.lower()
                            or article_policy(videos) not in unescape(html)):
                        media_errors.append(f"Video output or consent policy differs: {language}")
            if complete:
                counts[language] += 1
            else:
                missing.append(language)
        primary = any(https(source.get("url")) and source.get("kind") not in DISCOVERY_ONLY
                      for source in item.get("sources", []))
        priority = type(item.get("rd_priority")) is int and 0 <= item["rd_priority"] <= 100
        if not (image and figures and primary and priority and not missing and not media_errors):
            gaps.append({"slug": slug, "primary_image_complete": image, "supplementary_images_complete": figures,
                         "missing_full_languages": missing, "primary_source_present": primary,
                         "rd_priority_complete": priority, "video_errors": media_errors})
    return {"public_records": len(public), "noncompliant_records": len(gaps),
            "missing_primary_image": sum(not gap["primary_image_complete"] for gap in gaps),
            "missing_full_translations": sum(len(gap["missing_full_languages"]) for gap in gaps),
            "full_articles_by_language": {code: counts[code] for code in PUBLIC_EDITIONS}, "videos": video_counts, "gaps": gaps}


def enforce(report):
    if not report["public_records"] or report["noncompliant_records"]:
        raise ValueError("Publication blocked: every public article must pass source, image, translation and video checks.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--enforce", action="store_true", help="Fail when any public article is incomplete.")
    parser.add_argument("--rendered", type=Path, help="Also check the full article routes in this build directory.")
    args = parser.parse_args()
    rows = json.loads((ROOT / "content/articles.json").read_text(encoding="utf-8"))
    try:
        report = publication_report(ROOT, rows, args.rendered)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        if args.enforce:
            enforce(report)
    except ValueError as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
