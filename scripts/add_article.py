"""Add a drafted article to the catalogue and mark it as awaiting the editor's review.

Usage: python scripts/add_article.py draft.json
The draft has the fields of content/articles.json without `review`, plus:
  `videos`: entries for content/article_videos.json (may be empty)
  `permission_evidence_url`: page that documents the right to publish the image (may be empty if there is no image)
Leave out `image` when no original image with a documented right to publish exists.
  `evidence`: one sentence on how sources, dates and rights were checked
"""

import hashlib
import json
import sys
from datetime import date
from pathlib import Path

from release_gate import CHECKS, POLICY_VERSION, article_hash


ROOT = Path(__file__).resolve().parents[1]


def load(name):
    return json.loads((ROOT / "content" / name).read_text(encoding="utf-8"))


def save(name, data):
    (ROOT / "content" / name).write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main():
    draft = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    videos, permission, evidence = (draft.pop(key) for key in ("videos", "permission_evidence_url", "evidence"))
    today = date.today().isoformat()
    articles = load("articles.json")
    known = {source["url"] for item in articles for source in item["sources"] if source["kind"] != "license"}
    if any(item["slug"] == draft["slug"] for item in articles):
        raise SystemExit("This slug exists already.")
    repeated = [source["url"] for source in draft["sources"] if source["url"] in known]
    if repeated:
        raise SystemExit(f"Already covered source: {repeated}")
    draft.update(discovered_at=today, published_at=today, article_created_at=today, article_updated_at=today)
    draft["review"] = {"policy_version": POLICY_VERSION, "checks": dict.fromkeys(sorted(CHECKS), True),
                       "content_sha256": article_hash(draft), "evidence_id": evidence}
    articles.insert(0, draft)
    rights = load("image_rights.json")
    for image in [*([draft["image"]] if draft.get("image") else []), *draft.get("figures", [])]:
        rights[image["path"]] = {"sha256": hashlib.sha256((ROOT / image["path"]).read_bytes()).hexdigest(),
                                 "permission_evidence_url": permission, "credit": image["credit"], "scope": image["rights"]}
    reviews = load("article_videos.json")
    reviews[draft["slug"]] = {"checked_on": today, "videos": videos, **({} if videos else {"result": "unavailable"})}
    save("articles.json", articles)
    save("image_rights.json", rights)
    save("article_videos.json", reviews)
    save("awaiting_review.json", [*load("awaiting_review.json"), draft["slug"]])
    print(f"Added {draft['slug']}.")


if __name__ == "__main__":
    main()
