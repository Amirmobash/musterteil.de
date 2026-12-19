"""Load and validate the editorial catalogue, its translations, images and interface strings."""

import hashlib
import json
import re
import struct
from datetime import date
from pathlib import Path
from unicodedata import normalize
from urllib.parse import urlsplit

from localized_editions import EDITIONS, FULL_EDITIONS, PUBLIC_EDITIONS
from release_gate import article_hash


ROOT = Path(__file__).resolve().parents[1]
TAXONOMY = {
    "cable": ("Kabeltechnik", "Cable engineering"),
    "connectors": ("Steckverbinder", "Connectors"),
    "contacts": ("Kontakte und Terminals", "Contacts and terminals"),
    "crimping": ("Crimptechnik", "Crimp technology"),
    "assembly": ("Kabelkonfektionierung", "Cable assembly"),
    "marking": ("Kennzeichnung", "Identification and marking"),
    "winding": ("Wickeln und Trommeln", "Winding and reels"),
    "packaging": ("Verpackung", "Packaging"),
    "energy-chains": ("Energieketten", "Energy chains"),
    "manufacturing": ("Fertigung und Maschinen", "Manufacturing and machinery"),
    "automation": ("Robotik und Automatisierung", "Robotics and automation"),
    "quality": ("Qualität und Prüftechnik", "Quality and testing"),
    "research": ("Forschung", "Research"),
    "open-source": ("Open Source", "Open source"),
    "recycling": ("Recycling", "Recycling"),
    "materials": ("Werkstofftechnik", "Materials engineering"),
    "intralogistics": ("Intralogistik", "Intralogistics"),
}
TYPES = {
    "product": ("Neue Produkte", "New products"),
    "invention": ("Erfindungen", "Inventions"),
    "patent": ("Patente", "Patents"),
    "machine": ("Maschinen", "Machinery"),
    "concept": ("Technische Konzepte", "Engineering concepts"),
    "research": ("Wissenschaft", "Scientific developments"),
    "open-source": ("Open-Source-Projekte", "Open-source projects"),
}
COUNTRIES = {
    "AT": ("Österreich", "Austria"), "BE": ("Belgien", "Belgium"), "BR": ("Brasilien", "Brazil"),
    "CA": ("Kanada", "Canada"), "CH": ("Schweiz", "Switzerland"),
    "CN": ("China", "China"), "DE": ("Deutschland", "Germany"),
    "CU": ("Kuba", "Cuba"), "RU": ("Russland", "Russia"),
    "EE": ("Estland", "Estonia"), "ES": ("Spanien", "Spain"),
    "FI": ("Finnland", "Finland"), "FR": ("Frankreich", "France"),
    "GB": ("Vereinigtes Königreich", "United Kingdom"), "HR": ("Kroatien", "Croatia"), "IL": ("Israel", "Israel"),
    "IN": ("Indien", "India"), "IR": ("Iran", "Iran"),
    "IT": ("Italien", "Italy"), "JP": ("Japan", "Japan"),
    "KP": ("Nordkorea", "North Korea"), "KR": ("Südkorea", "South Korea"),
    "MY": ("Malaysia", "Malaysia"), "NL": ("Niederlande", "Netherlands"),
    "NO": ("Norwegen", "Norway"), "PL": ("Polen", "Poland"), "RO": ("Rumänien", "Romania"),
    "SE": ("Schweden", "Sweden"), "SG": ("Singapur", "Singapore"),
    "TR": ("Türkei", "Türkiye"), "TW": ("Taiwan", "Taiwan"), "US": ("USA", "United States"),
    "ZZ": ("Nicht bestätigt", "Unconfirmed"),
}
DATE_FIELDS = ("linkedin_post_date", "source_date", "event_date", "product_introduction_date",
               "patent_publication_date", "patent_grant_date", "discovered_at", "published_at",
               "original_event_date", "original_source_publication_date", "article_created_at", "article_updated_at")
FRESHNESS = frozenset({"historical", "within-24h", "within-7d", "seven-days"})
# Sources of these kinds lead to a story but do not prove it.
SUPPORTING_KINDS = frozenset({"linkedin", "secondary", "image", "drawing", "video"})
ORGANIZATION_ALIASES = {
    # https://www.rosenberger.com/imprint
    "Rosenberger Hochfrequenztechnik": "Rosenberger Hochfrequenztechnik GmbH & Co. KG",
}
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*\Z")


def read_json(root, name):
    return json.loads((root / name).read_text(encoding="utf-8"))


def require_https(url):
    parts = urlsplit(url)
    if parts.scheme != "https" or not parts.hostname or parts.username is not None:
        raise ValueError(f"Unverified or invalid source target: {url}")
    return url


def organization_name(name):
    return ORGANIZATION_ALIASES.get(name, name)


def slugify(value):
    normalized = normalize("NFKD", value.casefold()).encode("ascii", errors="ignore").decode("ascii")
    if not any(char.isalpha() for char in normalized):
        return f"organization-{hashlib.sha256(value.encode('utf-8')).hexdigest()[:12]}"
    return re.sub(r"[^a-z0-9]+", "-", normalized).strip("-")


def archive_periods(article):
    original = (article.get("original_event_date") or article.get("original_source_publication_date")) if article.get("historical_archive") else None
    source = original or article.get("source_date")
    return (source[:4], source[:7]) if source else ("undated", None)


def images_for(article):
    return ([article["image"]] if article.get("image") else []) + article.get("figures", [])


def primary_sources(article):
    return [(index, source) for index, source in enumerate(article["sources"])
            if source.get("kind") not in SUPPORTING_KINDS]


def load_articles(path, fields):
    """Return the catalogue after checking classification, dates, texts, sources and image provenance."""
    records = json.loads(path.read_text(encoding="utf-8"))
    media_root = (ROOT / "assets" / "media").resolve()
    seen = set()
    for row in records:
        key = row["slug"]
        if not SLUG.fullmatch(key) or key in seen:
            raise ValueError(f"Duplicate or invalid article slug: {key}")
        seen.add(key)
        if (row["category"] not in TAXONOMY or row["type"] not in TYPES
                or not re.fullmatch(r"[A-Z]{2}", row["country"]) or not row["organization"].strip()):
            raise ValueError(f"Invalid catalogue classification: {key}")
        for field in DATE_FIELDS:
            if row.get(field) and date.fromisoformat(row[field]).isoformat() != row[field]:
                raise ValueError(f"Expected YYYY-MM-DD in {key}.{field}")
        if "rd_priority" in row and (type(row["rd_priority"]) is not int or not 0 <= row["rd_priority"] <= 100):
            raise ValueError(f"R&D priority must be from 0 to 100: {key}")
        if row.get("freshness") and row["freshness"] not in FRESHNESS:
            raise ValueError(f"Unknown article freshness: {key}")
        for language in PUBLIC_EDITIONS:
            for field in fields:
                if not row[language][field].strip():
                    raise ValueError(f"Missing {language} {field} in {key}")
        if not row["sources"]:
            raise ValueError(f"No sources in {key}")
        for source in row["sources"]:
            require_https(source["url"])
            if not all(source[language].strip() for language in PUBLIC_EDITIONS):
                raise ValueError(f"Missing source label in {key}")
        for image in images_for(row):
            original = ROOT / image["path"]
            if (not re.fullmatch(r"assets/media/[a-zA-Z0-9._-]+", image["path"])
                    or not original.resolve().is_relative_to(media_root)
                    or not original.is_file() or original.suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp", ".gif"}
                    or not all(image.get(field) for field in ("rights", "credit", "source_url", *PUBLIC_EDITIONS))):
                raise ValueError(f"Image is missing local provenance or publication rights: {key}")
            require_https(image["source_url"])
            if image.get("rights_url"):
                require_https(image["rights_url"])
    return records


def load_article_editions(root, articles):
    """Merge article translations and reject any that no longer match their approved source text."""
    data = read_json(root, "content/article_locales.json")
    translations = data["articles"]
    for path in sorted((root / "content/article_locales.d").glob("*.json")):
        additions = json.loads(path.read_text(encoding="utf-8"))
        if translations.keys() & additions.keys():
            raise ValueError(f"Duplicate article locale record in {path.name}")
        translations.update(additions)
    if data["names"] != EDITIONS or set(data["ui"]) != set(EDITIONS):
        raise ValueError("Article UI and language editions disagree")

    def complete(values, count):
        return len(values) == count and all(isinstance(value, str) and value.strip() for value in values)

    for article in articles:
        slug = article["slug"]
        if slug not in translations:
            continue
        entry = translations[slug]
        if entry["source_sha256"] != article_hash(article):
            raise ValueError(f"Translation source changed: {slug}")
        for code, text in entry["versions"].items():
            if code not in EDITIONS or code in FULL_EDITIONS:
                raise ValueError(f"Unknown translated edition: {slug}/{code}")
            if not complete([text.get(key) for key in data["keys"]], len(data["keys"])):
                raise ValueError(f"Incomplete article translation: {slug}/{code}")
            if not complete(entry.get("image_alt", {}).get(code, []), len(images_for(article))):
                raise ValueError(f"Missing localized image caption: {slug}/{code}")
            if not complete(entry.get("source_labels", {}).get(code, []), len(article["sources"])):
                raise ValueError(f"Missing localized source labels: {slug}/{code}")
    return data


def load_interface(root):
    """Return the interface strings of every edition with its topic, country and navigation names."""
    interface = read_json(root, "content/interface.json")
    directories = read_json(root, "research/directory_locales.json")
    header = read_json(root, "content/article_locales.json")["header_nav"]
    expected = set(interface["en"]) - {"month_names"}
    if set(interface) != set(EDITIONS) or set(directories) != set(EDITIONS) - set(FULL_EDITIONS):
        raise ValueError("Interface strings must cover every public edition.")
    interface = {code: interface[code] for code in PUBLIC_EDITIONS}
    for code, strings in interface.items():
        if set(strings) - {"month_names"} != expected or set(strings["types"]) != set(TYPES):
            raise ValueError(f"Incomplete interface strings: {code}")
        if code in FULL_EDITIONS:
            column = FULL_EDITIONS.index(code)
            strings["topics"] = {key: names[column] for key, names in TAXONOMY.items()}
            strings["countries"] = {key: names[column] for key, names in COUNTRIES.items()}
            strings["nav"] = dict(header[code])
            strings["undated"] = ("Ohne Datum", "Undated")[column]
        else:
            strings["topics"] = directories[code]["topics"]
            strings["countries"] = directories[code]["countries"]
            strings["nav"] = directories[code]["ui"]
            strings["undated"] = directories[code]["ui"]["undated"]
        if set(strings["topics"]) != set(TAXONOMY):
            raise ValueError(f"Localized technology labels do not match the taxonomy: {code}")
    return interface


def image_size(path):
    """Read pixel dimensions with the standard library so pages can reserve image space."""
    data = path.read_bytes()
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return struct.unpack(">II", data[16:24])
    if data.startswith(b"GIF8"):
        return struct.unpack("<HH", data[6:10])
    if data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        kind = data[12:16]
        if kind == b"VP8X":
            return (int.from_bytes(data[24:27], "little") + 1, int.from_bytes(data[27:30], "little") + 1)
        if kind == b"VP8L":
            bits = int.from_bytes(data[21:25], "little")
            return ((bits & 0x3FFF) + 1, (bits >> 14 & 0x3FFF) + 1)
        width, height = struct.unpack("<HH", data[26:30])
        return (width & 0x3FFF, height & 0x3FFF)
    if data.startswith(b"\xff\xd8"):
        offset = 2
        while offset < len(data) - 9:
            marker, length = data[offset + 1], int.from_bytes(data[offset + 2:offset + 4], "big")
            if 0xC0 <= marker <= 0xCF and marker not in {0xC4, 0xC8, 0xCC}:
                height, width = struct.unpack(">HH", data[offset + 5:offset + 9])
                return width, height
            offset += 2 + length
    raise ValueError(f"Cannot read image dimensions: {path.name}")


def load_previews(root):
    """Return the delivery copies of large originals, each bound to the hash of its original."""
    previews = read_json(root, "content/image_previews.json")
    for original, entry in previews.items():
        if hashlib.sha256((root / original).read_bytes()).hexdigest() != entry["sha256"]:
            raise ValueError(f"Original image changed. Run scripts/make_previews.py: {original}")
        for size in ("card", "full"):
            if size in entry and not (root / entry[size]).is_file():
                raise ValueError(f"Preview is missing: {entry[size]}")
    return previews
