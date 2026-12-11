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


def present(value):
    return isinstance(value, str) and bool(value.strip())


def article_hash(record):
    """Exclude the record of approval from the content to which approval applies."""
    content = {key: value for key, value in record.items() if key != "review"}
    return hashlib.sha256(json.dumps(content, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def validate_release(root):
    config = json.loads((root / "publication.json").read_text(encoding="utf-8"))
    if not present(config.get("owner_approved_at")) or not present(config.get("owner_approval_reference")):
        raise ValueError("Release blocked: written owner approval is pending.")
    if date.fromisoformat(config["owner_approved_at"]) > date.today():
        raise ValueError("Owner approval date is in the future.")
    if config.get("approved_policy_version") != POLICY_VERSION:
        raise ValueError("Release blocked: owner must approve the current editorial policy.")
    for section, fields in {
        "provider": ("name", "service_address", "contact_email"),
        "responsible_editor": ("name", "service_address"),
        "privacy": ("controller", "host"),
    }.items():
        for field in fields:
            if not present(config.get(section, {}).get(field)):
                raise ValueError(f"Confirmed {section}.{field} is required.")
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", config["provider"]["contact_email"]):
        raise ValueError("A valid public contact email is required.")
    for field in ("hosting_processing_confirmed", "contact_processing_confirmed"):
        if config["privacy"].get(field) is not True:
            raise ValueError(f"Confirmed privacy handling is required: {field}.")
    for lang in ("de", "en"):
        for page in ("impressum", "privacy", "editorial"):
            paragraphs = config.get("legal_pages", {}).get(lang, {}).get(page)
            if not isinstance(paragraphs, list) or not paragraphs or not all(present(p) for p in paragraphs):
                raise ValueError(f"Approved {lang} {page} text is missing.")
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
