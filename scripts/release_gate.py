"""Fail closed unless the owner approved the policy and each included article passes review."""

import argparse
import hashlib
import json
import re
from datetime import date
from pathlib import Path


POLICY_VERSION = "V7"
CHECKS = frozenset({"primary_sources", "dates", "deduplication", "technical_review",
                    "translation", "rights", "public_data"})
LEGAL_ROUTES = frozenset({"/impressum/", "/privacy/", "/en/impressum/", "/en/privacy/"})


def present(value):
    return isinstance(value, str) and bool(value.strip())


def article_hash(record):
    """Exclude the record of approval from the content to which approval applies."""
    content = {key: value for key, value in record.items() if key != "review"}
    return hashlib.sha256(json.dumps(content, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def legal_path(root, route):
    if route not in LEGAL_ROUTES:
        raise ValueError(f"Unknown legal route: {route}")
    return root / route.strip("/") / "index.html"


def legal_hash(path):
    # Normalize Git's line endings so the owner's approval also works in Actions.
    return hashlib.sha256(path.read_text(encoding="utf-8").encode("utf-8")).hexdigest()


def validate_release(root):
    config = json.loads((root / "publication.json").read_text(encoding="utf-8"))
    if not present(config.get("owner_approved_at")) or not present(config.get("owner_approval_reference")):
        raise ValueError("Release blocked: written owner approval is pending.")
    if date.fromisoformat(config["owner_approved_at"]) > date.today():
        raise ValueError("Owner approval date is in the future.")
    if config.get("approved_policy_version") != POLICY_VERSION:
        raise ValueError("Release blocked: owner must approve the current editorial policy.")
    if not re.fullmatch(r"[a-f0-9]{40}", config.get("legal_source_commit", "")):
        raise ValueError("Release blocked: record the owner-approved legal source commit.")
    hashes = config.get("legal_page_sha256", {})
    if set(hashes) != LEGAL_ROUTES:
        raise ValueError("Release blocked: four approved legal pages are required.")
    for route, expected in hashes.items():
        if legal_hash(legal_path(root, route)) != expected:
            raise ValueError(f"Release blocked: {route} differs from its approval.")
    return config


def validate_articles(config, records):
    approved = []
    for record in records:
        published = record.get("published_at")
        if not published:
            continue
        if date.fromisoformat(published) > date.today():
            raise ValueError(f"{record['slug']}: publication date is in the future.")
        fingerprint = article_hash(record)
        direct = config.get("article_approvals", {}).get(record["slug"]) == fingerprint
        review = record.get("review", {})
        standing = (
            config.get("automatic_publication") is True
            and review.get("policy_version") == POLICY_VERSION
            and review.get("content_sha256") == fingerprint
            and CHECKS.issubset({name for name, result in review.get("checks", {}).items() if result is True})
            and present(review.get("evidence_id"))
        )
        if not (direct or standing):
            raise ValueError(f"{record['slug']}: publication date requires review under the approved policy.")
        if not any(s.get("kind") not in {"linkedin", "secondary", "image", "drawing", "video"}
                   for s in record["sources"]):
            raise ValueError(f"{record['slug']}: a primary technical source is required.")
        # Existing directly approved records remain available for migration.
        # Every new or changed record must meet the V12 minimum before inclusion.
        if not direct:
            from audit_publication import media_ok, locale_data, missing_languages
            root = Path(__file__).resolve().parents[1]
            if not media_ok(root, record):
                raise ValueError(f"{record['slug']}: V12 requires a real local primary image and documented rights.")
            if missing := missing_languages(record, locale_data(root)):
                raise ValueError(f"{record['slug']}: V12 missing complete translations: {missing}")
        approved.append(record)
    if not approved:
        raise ValueError("Release blocked: there are no reviewed articles with a publication date.")
    return approved


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--automatic", action="store_true", help="Require standing publication authorization.")
    args = parser.parse_args()
    try:
        config = validate_release(Path(__file__).resolve().parents[1])
        if args.automatic and config.get("automatic_publication") is not True:
            raise ValueError("Standing publication authorization is missing.")
    except (OSError, ValueError) as error:
        raise SystemExit(str(error))
