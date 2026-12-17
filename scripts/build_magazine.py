"""Build a self-contained bilingual draft from the public editorial catalogue."""

import argparse
import hashlib
import json
import re
import shutil
import tempfile
from collections import defaultdict
from datetime import date, datetime, time, timezone
from email.utils import format_datetime
from html import escape, unescape
from pathlib import Path
from unicodedata import normalize
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET

from localized_editions import edition_alternates, edition_navigation, edition_path, generate_localized_editions
from localized_directories import (SECTIONS as DIRECTORY_SECTIONS, directory_alternates,
                                   directory_language_navigation, generate_localized_directories,
                                   ORGANIZATION_ALIASES, archive_periods, organization_name, read_directory_locales)
from release_gate import LEGAL_ROUTES, legal_path
from article_enhancements import enhance_articles, load_article_editions


ROOT = Path(__file__).resolve().parents[1]
DOMAIN = "https://musterteil.de"
CURATOR = "Amir Mobasheraghdam"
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
NAV = {
    "daily": ("Tagesausgabe", "Daily edition"),
    "topics": ("Technologien", "Technologies"),
    "type": ("Beitragsarten", "Article types"),
    "manufacturers": ("Hersteller", "Manufacturers"),
    "countries": ("Länder", "Countries"),
    "archive": ("Archiv", "Archive"),
    "editorial": ("Redaktion", "Editorial"),
    "sources": ("Quellen", "Sources"),
    "corrections": ("Korrekturen", "Corrections"),
    "impressum": ("Impressum", "Legal notice"),
    "privacy": ("Datenschutz", "Privacy"),
}
SECTION = {
    "principle": ("Technisches Prinzip", "Technical principle"),
    "novelty": ("Technische Neuerung", "What changes technically"),
    "specifications": ("Belegte Spezifikationen", "Documented specifications"),
    "advantages": ("Vorteile", "Advantages"),
    "limitations": ("Grenzen", "Limitations"),
    "applications": ("Industrielle Anwendungen", "Industrial applications"),
    "assessment": ("Technische Einordnung", "Engineering assessment"),
}
DATES = {
    "linkedin_post_date": ("LinkedIn-Beitrag", "LinkedIn post"),
    "source_date": ("Originalveröffentlichung", "Original publication"),
    "event_date": ("Dokumentiertes Ereignis", "Documented event"),
    "product_introduction_date": ("Produkteinführung", "Product introduction"),
    "patent_publication_date": ("Patentoffenlegung", "Patent publication"),
    "patent_grant_date": ("Patenterteilung", "Patent grant"),
    "discovered_at": ("Recherchiert", "Discovered"),
    "published_at": ("Beitrag veröffentlicht", "Article publication"),
}
SOURCE_KINDS = {
    "product": ("Produktseite", "Product page"),
    "publication": ("Originalmeldung", "Original announcement"),
    "linkedin": ("LinkedIn-Fundstelle", "LinkedIn discovery"),
    "image": ("Originalbild", "Original image"),
    "drawing": ("Zeichnung", "Drawing"),
    "video": ("Technikvideo", "Technical video"),
    "patent": ("Patentbeleg", "Patent record"),
    "datasheet": ("Datenblatt", "Datasheet"),
    "standard": ("Norm", "Standard"),
    "research": ("Fachpublikation", "Research publication"),
}
FRESHNESS = {
    "historical": ("Älterer Fund", "Earlier development"),
    "within-24h": ("Innerhalb von 24 Stunden", "Within 24 hours"),
    "within-7d": ("Innerhalb von sieben Tagen", "Within seven days"),
    "seven-days": ("Innerhalb von sieben Tagen", "Within seven days"),
}
LEGACY = {
    "mesh3d-cable-shield": ("LAPP", "DE", "cable", "concept", "2026-11-24"),
    "auto-eject-connector": ("Green Power", "KR", "connectors", "patent", "2026-03-25"),
    "wireterminal-x2000": ("SW Automatisierung", "AT", "assembly", "machine", "2026-11-16"),
    "twisterchain-rotation": ("igus", "DE", "energy-chains", "product", "2026-05-05"),
    "diy-wire-processing": ("sandy9159", "ZZ", "open-source", "open-source", None),
}
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*\Z")
CSP = (
    "default-src 'none'; style-src 'self'; img-src 'self'; font-src 'self'; "
    "script-src 'self'; connect-src 'none'; frame-src 'none'; worker-src 'none'; "
    "object-src 'none'; base-uri 'none'; form-action 'none'"
)


def tr(pair, lang):
    return pair[lang == "en"]


def esc(value):
    return escape(str(value), quote=True)


def path_for(lang, page=""):
    return "/" + ("en/" if lang == "en" else "") + (page.strip("/") + "/" if page else "")


def slugify(value):
    normalized = normalize("NFKD", value.casefold()).encode("ascii", errors="ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9]+", "-", normalized).strip("-")
    if not any(char.isascii() and char.isalpha() for char in normalized):
        return f"organization-{hashlib.sha256(value.encode('utf-8')).hexdigest()[:12]}"
    return slug


def country_label(code, lang):
    return tr(COUNTRIES.get(code, (code, code)), lang)


def label(table, key, lang):
    return tr(table[key], lang)


def uri_link(url, text):
    parts = urlsplit(url)
    if parts.scheme != "https" or not parts.hostname or parts.username is not None:
        raise ValueError(f"Unverified or invalid source target: {url}")
    return f'<a href="{esc(url)}" rel="noopener noreferrer" referrerpolicy="no-referrer">{esc(text)}</a>'


def images_for(item):
    primary = [item["image"]] if item.get("image") else []
    return primary + item.get("figures", [])


def figure(media, lang, *, lazy=False):
    load = ' loading="lazy"' if lazy else ""
    source = uri_link(media["source_url"], media["credit"])
    if permissions := media.get("rights_url"):
        source += " · " + uri_link(permissions, tr(("Nutzungsrechte", "Reuse rights"), lang))
    return (f'<figure class="evidence-image"><img src="/{esc(media["path"])}" alt="{esc(media[lang])}"{load}>'
            f'<figcaption>{source}</figcaption></figure>')


def validated_articles(catalogue):
    if not catalogue.exists():
        return []
    records = json.loads(catalogue.read_text(encoding="utf-8"))
    keys = set(LEGACY)
    for row in records:
        key = row["slug"]
        if not SLUG.fullmatch(key) or key in keys:
            raise ValueError(f"Duplicate or invalid article slug: {key}")
        keys.add(key)
        if (row["category"] not in TAXONOMY or row["type"] not in TYPES
                or not re.fullmatch(r"[A-Z]{2}", row["country"]) or not row["organization"].strip()):
            raise ValueError(f"Invalid catalogue classification: {key}")
        for field in DATES:
            if row.get(field):
                if date.fromisoformat(row[field]).isoformat() != row[field]:
                    raise ValueError(f"Expected YYYY-MM-DD in {key}.{field}")
        for field in ("original_event_date", "original_source_publication_date", "article_created_at", "article_updated_at"):
            if row.get(field) and date.fromisoformat(row[field]).isoformat() != row[field]:
                raise ValueError(f"Expected YYYY-MM-DD in {key}.{field}")
        if "rd_priority" in row and (type(row["rd_priority"]) is not int or not 0 <= row["rd_priority"] <= 100):
            raise ValueError(f"R&D priority must be from 0 to 100: {key}")
        for lang in ("de", "en"):
            for field in ("title", "summary", "maturity", *SECTION):
                if not row[lang][field].strip():
                    raise ValueError(f"Missing {lang} {field} in {key}")
        for source in row["sources"]:
            for lang in ("de", "en"):
                uri_link(source["url"], source[lang])
        if not row["sources"]:
            raise ValueError(f"No sources in {key}")
        if row.get("freshness") and row["freshness"] not in FRESHNESS:
            raise ValueError(f"Unknown article freshness: {key}")
        for image in images_for(row):
            original = ROOT / image["path"]
            if (not re.fullmatch(r"assets/media/[a-zA-Z0-9._-]+", image["path"])
                    or not original.resolve().is_relative_to((ROOT / "assets" / "media").resolve())
                    or not original.is_file() or original.suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp", ".gif"}
                    or not all(image.get(field) for field in ("rights", "credit", "source_url", "de", "en"))):
                raise ValueError(f"Image is missing local provenance or publication rights: {key}")
            uri_link(image["source_url"], image["credit"])
            if image.get("rights_url"):
                uri_link(image["rights_url"], image["credit"])
    return records


def legacy_articles():
    records = []
    for slug, (org, country, category, item_type, dated) in LEGACY.items():
        paths = {lang: ROOT / path_for(lang, f"articles/{slug}").strip("/") / "index.html"
                 for lang in ("de", "en")}
        if not all(path.is_file() for path in paths.values()):
            continue
        item = {"slug": slug, "organization": org, "country": country, "category": category,
                "type": item_type, "source_date": dated, "legacy": True}
        for lang, original in paths.items():
            raw = original.read_text(encoding="utf-8")
            title = unescape(re.search(r"<h1>(.*?)</h1>", raw).group(1))
            summary = unescape(re.search(r'<p class="lead">(.*?)</p>', raw).group(1))
            inner = re.search(r'<article class="article">(.*?)</article>', raw, re.S).group(1)
            item[lang] = {"title": title, "summary": summary, "inner": inner,
                          "maturity": tr(("Archivbeitrag", "Archived article"), lang)}
        records.append(item)
    return records


class Magazine:
    def __init__(self, path, articles, release=None):
        self.path = path
        self.articles = articles
        self.release = release
        self.routes = set()

    def page(self, lang, route, title, description, body, *, searchable=False, article=None):
        here = path_for(lang, route)
        de, en = (path_for(code, route) for code in ("de", "en"))
        language_link = en if lang == "de" else de
        language_name = "EN" if lang == "de" else "DE"
        links = []
        for part in ("daily", "topics", "manufacturers", "countries", "archive"):
            current = ' aria-current="page"' if route == part else ""
            links.append(f'<a href="{path_for(lang, part)}"{current}>{esc(label(NAV, part, lang))}</a>')
        nav = "".join(links)
        footer = "".join(f'<a href="{path_for(lang, part)}">{esc(label(NAV, part, lang))}</a>'
                         for part in ("editorial", "sources", "corrections", "impressum", "privacy"))
        note = tr(("Redaktionelle Vorschau · Veröffentlichung ausstehend",
                   "Editorial preview · Publication pending"), lang)
        notice = f'<p class="notice">{note}</p>' if not self.release else ""
        robots = "index,follow" if self.release else "noindex,nofollow"
        page_type = "article" if article else "website"
        social_metadata = ""
        verification = ""
        if self.release and not route:
            token = self.release.get("search_console_verification")
            if token:
                if not re.fullmatch(r"[A-Za-z0-9_-]+", token):
                    raise ValueError("Invalid Google Search Console verification token.")
                verification = f'<meta name="google-site-verification" content="{esc(token)}">'
        if article and self.release:
            social_metadata = f'<meta property="article:published_time" content="{esc(article["published_at"])}">'
            if article.get("image"):
                social_metadata += f'\n<meta property="og:image" content="{DOMAIN}/{esc(article["image"]["path"])}">'
        locale = "de_DE" if lang == "de" else "en_GB"
        feed = path_for(lang) + "feed.xml"
        script = '<script src="/assets/search.js" defer></script>' if searchable else ""
        alternates = edition_alternates() if not route else f"""
<link rel="alternate" hreflang="de" href="{DOMAIN}{de}">
<link rel="alternate" hreflang="en" href="{DOMAIN}{en}">
<link rel="alternate" hreflang="x-default" href="{DOMAIN}{de}">"""
        language_nav = edition_navigation(lang) if not route else ""
        if route.split("/", 1)[0] in DIRECTORY_SECTIONS:
            alternates = directory_alternates(route)
            language_nav = directory_language_navigation(lang, route, tr(("Sprachausgaben", "Language editions"), lang))
        output = f"""<!doctype html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="{robots}">
<meta name="referrer" content="no-referrer">
{verification}
<meta http-equiv="Content-Security-Policy" content="{esc(CSP)}">
<title>{esc(title)} · musterteil.de</title>
<meta name="description" content="{esc(description)}">
<link rel="canonical" href="{DOMAIN}{here}">
{alternates}
<link rel="alternate" type="application/rss+xml" href="{feed}" title="musterteil.de">
<meta property="og:type" content="{page_type}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(description)}">
<meta property="og:url" content="{DOMAIN}{here}">
<meta property="og:locale" content="{locale}">
{social_metadata}
<link rel="stylesheet" href="/assets/edition.css">
{script}
</head>
<body>
<a class="skip" href="#main">{tr(("Zum Inhalt", "Skip to content"), lang)}</a>
<header class="masthead"><div class="wrap top">
<a class="brand" href="{path_for(lang)}">musterteil<span>.de</span></a>
<a class="lang" href="{language_link}" lang="{language_name.lower()}" hreflang="{language_name.lower()}">{language_name}</a>
</div><div class="navline"><nav class="wrap" aria-label="{tr(("Hauptnavigation", "Main navigation"), lang)}">{nav}</nav></div></header>
<main id="main" class="wrap">{notice}{language_nav}{body}</main>
<footer><div class="wrap foot"><strong>musterteil.de</strong><nav aria-label="{tr(("Redaktion und Rechtliches", "Editorial and legal"), lang)}">
{footer}<a href="{feed}">RSS</a></nav></div></footer>
</body></html>
"""
        target = self.path / here.strip("/") / "index.html"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(output, encoding="utf-8")
        self.routes.add(here)

    def card(self, item, lang, *, featured=False):
        content = item[lang]
        category = label(TAXONOMY, item["category"], lang)
        date_field = "published_at" if self.release else "source_date"
        dated = item.get(date_field)
        date_html = self.article_date(item, date_field, lang) if dated else ""
        org = organization_name(item["organization"])
        fields = {"category": item["category"], "country": item["country"], "organization": org,
                  "type": item["type"], "date": item.get("source_date") or ""}
        attributes = "" if featured else " data-article " + " ".join(
            f'data-{key}="{esc(value)}"' for key, value in fields.items()
        )
        classname = "card feature" if featured else "card"
        photo = figure(item["image"], lang, lazy=not featured) if item.get("image") else ""
        maturity = esc(content["maturity"])
        heading = "h2" if featured else "h3"
        country = esc(country_label(item["country"], lang))
        date_label = tr(("Ausgabe", "Edition") if self.release else ("Quelle", "Source"), lang)
        dateline = f" · {date_label} {date_html}" if dated else ""
        return f"""<article class="{classname}"{attributes}>
{photo}<div class="cardbody">
<div class="cardtop"><span>{esc(category)}</span><span>{maturity}</span></div>
<{heading}><a href="{path_for(lang, f'articles/{item["slug"]}')}">{esc(content["title"])}</a></{heading}>
<p class="muted">{esc(org)} · {country}{dateline}</p>
<p>{esc(content["summary"])}</p></div></article>"""

    def grid(self, items, lang):
        if not items:
            return f'<p class="empty">{tr(("In dieser Vorschau sind noch keine Beiträge vorhanden.", "No articles in this preview yet."), lang)}</p>'
        return f'<div class="grid">{"".join(self.card(item, lang) for item in items)}</div>'

    def search(self, items, lang):
        organizations = {organization_name(item["organization"]) for item in items}
        filters = {
            "category": (("Technologie", "Technology"), {i["category"]: label(TAXONOMY, i["category"], lang) for i in items}),
            "country": (("Land", "Country"), {i["country"]: country_label(i["country"], lang) for i in items}),
            "organization": (("Organisation", "Organization"), {name: name for name in organizations}),
            "type": (("Beitragsart", "Article type"), {i["type"]: label(TYPES, i["type"], lang) for i in items}),
        }
        controls = []
        for field, (heading, values) in filters.items():
            options = "".join(f'<option value="{esc(key)}">{esc(value)}</option>'
                              for key, value in sorted(values.items(), key=lambda entry: entry[1].casefold()))
            controls.append(f'<label>{tr(heading, lang)}<select data-filter="{field}">'
                            f'<option value="">{tr(("Alle", "All"), lang)}</option>{options}</select></label>')
        return f"""<section class="search-panel" aria-label="{tr(("Beiträge filtern", "Filter articles"), lang)}">
<div class="controls" id="search-controls" hidden>
<label>{tr(("Beiträge durchsuchen", "Search articles"), lang)}<input type="search" id="search" autocomplete="off"></label>
{"".join(controls)}
<label>{tr(("Quelldatum ab", "Source date from"), lang)}<input type="date" id="date-from"></label>
<button id="reset" type="button">{tr(("Zurücksetzen", "Reset"), lang)}</button>
</div>
<p id="results" role="status" hidden><span data-total></span> {tr(("Beiträge sichtbar", "articles shown"), lang)}</p>
</section>{self.grid(items, lang)}"""

    def home(self, lang):
        title = tr(("Industrie im Detail", "Industry in detail"), lang)
        desc = tr(("Technische Berichterstattung über Kabel, Steckverbinder, Energieketten und ihre Fertigung.",
                   "Technical reporting on cables, connectors, energy chains and the processes that make them."), lang)
        lead = f"""<section class="hero"><div><p class="eyebrow">{tr(("Industrielles Innovationsmagazin", "Industrial innovation magazine"), lang)}</p>
<h1>{title}</h1><p>{desc}</p></div>
<a class="primary" href="{path_for(lang, 'daily')}">{label(NAV, "daily", lang)} <span aria-hidden="true">↗</span></a></section>"""
        items = self.articles
        featured = next((item for item in items if item.get("featured")), next(iter(items), None))
        feature = self.card(featured, lang, featured=True) if featured else ""
        section = tr(("Aktuelle Beiträge", "Latest articles"), lang)
        section_header = f'<h2 class="section-title" id="topics">{section}</h2>'
        self.page(lang, "", title, desc, lead + feature + section_header + self.search(items, lang),
                  searchable=True)

    def index(self, lang, route, title, entries):
        items = "".join(f'<li><a href="{path_for(lang, destination)}">{esc(name)}</a>'
                        f'<span>{count}</span></li>' for name, destination, count in entries)
        by_type = f'<p><a href="{path_for(lang, "type")}">{label(NAV, "type", lang)}</a></p>' if route == "topics" else ""
        listing = f'<h1>{esc(title)}</h1>{by_type}<ul class="directory">{items}</ul>'
        if route == "archive":
            listing += self.search(self.articles, lang)
        self.page(lang, route, title, title, listing, searchable=route == "archive")

    def manufacturer_directory(self, lang, directory, groups):
        cards = []
        for name, destination, count in directory:
            records = groups[name]
            media = next((item["image"] for item in records if item.get("image")), None)
            picture = figure(media, lang, lazy=True) if media else ""
            region = " · ".join(dict.fromkeys(country_label(item["country"], lang) for item in records))
            topics = " · ".join(dict.fromkeys(label(TAXONOMY, item["category"], lang) for item in records))
            models = " · ".join(dict.fromkeys(item["model"] for item in records if item.get("model")))
            model_line = f'<p class="maker-model">{esc(models)}</p>' if models else ""
            count_label = tr(("Beiträge", "Articles"), lang)
            cards.append(f'<article class="maker-card">{picture}<div class="maker-body">'
                         f'<p class="eyebrow">{esc(region)}</p><h2><a href="{path_for(lang, destination)}">{esc(name)}</a></h2>'
                         f'<p class="muted">{esc(topics)}</p>{model_line}'
                         f'<p class="maker-count">{count} · {count_label}</p></div></article>')
        intro = tr(("Technologien und Produkte der erfassten Organisationen. Öffnen Sie ein Profil für technische Details, Originalquellen und zugehörige Beiträge.",
                    "Technologies and products from the organizations covered. Open a profile for technical details, original sources and related articles."), lang)
        return f'<h1>{esc(label(NAV, "manufacturers", lang))}</h1><p class="directory-intro">{intro}</p><div class="manufacturer-directory">{"".join(cards)}</div>'

    def manufacturer_profile(self, lang, title, records):
        region = " · ".join(dict.fromkeys(country_label(item["country"], lang) for item in records))
        topics = " · ".join(dict.fromkeys(label(TAXONOMY, item["category"], lang) for item in records))
        count_label = tr(("Erfasste Beiträge", "Articles covered"), lang)
        intro = f'<h1>{esc(title)}</h1><div class="maker-profile-meta"><span>{esc(region)}</span><span>{esc(topics)}</span><span>{count_label}: {len(records)}</span></div>'
        items = []
        for item in records:
            prose = item[lang]
            fields = "".join(f'<section><h3>{esc(tr(SECTION[field], lang))}</h3><p>{esc(prose[field])}</p></section>'
                             for field in ("principle", "specifications", "applications") if prose.get(field))
            model = f'<p class="maker-model"><strong>{tr(("Modell", "Model"), lang)}:</strong> {esc(item["model"])}</p>' if item.get("model") else ""
            sources = "".join(f'<li>{uri_link(source["url"], source[lang])}</li>' for source in item.get("sources", []))
            source_panel = f'<div class="profile-sources"><h3>{tr(("Originalquellen", "Original sources"), lang)}</h3><ul>{sources}</ul></div>' if sources else ""
            image_note = ""
            if not images_for(item) and sources:
                image_note = f'<p class="image-note">{tr(("Keine freigegebene Abbildung verfügbar. Originalmaterial siehe Quellen.", "No cleared image available. See the sources for original material."), lang)}</p>'
            items.append(f'<section class="profile-item">{self.card(item, lang)}<div class="profile-detail">{model}{fields}{image_note}{source_panel}</div></section>')
        return intro + '<div class="profile-list">' + "".join(items) + '</div>'

    def directories(self, lang):
        organizations, countries, by_topic, by_type, years, months = (defaultdict(list) for _ in range(6))
        for item in self.articles:
            organizations[organization_name(item["organization"])].append(item)
            countries[item["country"]].append(item)
            by_topic[item["category"]].append(item)
            by_type[item["type"]].append(item)
            year, month = archive_periods(item)
            years[year].append(item)
            if month:
                months[month].append(item)
        for route, table, groups in (("topics", TAXONOMY, by_topic), ("type", TYPES, by_type)):
            self.index(lang, route, label(NAV, route, lang) if route in NAV else
                       tr(("Beitragsarten", "Article types"), lang),
                       [(tr(text, lang), f"{route}/{key}", len(groups[key])) for key, text in table.items()])
            for key, text in table.items():
                title = tr(text, lang)
                self.page(lang, f"{route}/{key}", title, title, f"<h1>{esc(title)}</h1>" + self.grid(groups[key], lang))
        for route, groups, display, key in (
            ("manufacturers", organizations, lambda value: value, slugify),
            ("countries", countries, lambda value: country_label(value, lang), str.lower),
            ("archive", years, lambda value: tr(("Ohne Datum", "Undated"), lang) if value == "undated" else value, str),
        ):
            keys = sorted(groups, key=lambda value: display(value).casefold(), reverse=route == "archive")
            directory = [(display(value), f"{route}/{key(value)}", len(groups[value])) for value in keys]
            if len({entry[1] for entry in directory}) != len(directory):
                raise ValueError(f"Ambiguous directory keys under {route}")
            if route == "manufacturers":
                title = label(NAV, route, lang)
                self.page(lang, route, title, title, self.manufacturer_directory(lang, directory, groups))
            else:
                self.index(lang, route, label(NAV, route, lang), directory)
            for value, (text, destination, _) in zip(keys, directory, strict=True):
                body = self.manufacturer_profile(lang, text, groups[value]) if route == "manufacturers" else f"<h1>{esc(text)}</h1>" + self.grid(groups[value], lang)
                if route == "archive":
                    month_links = []
                    for month, records in sorted(months.items(), reverse=True):
                        if month[:4] == value:
                            month_route = f"archive/{value}/{month}"
                            month_links.append(f'<a href="{path_for(lang, month_route)}">{month}</a>')
                            self.page(lang, month_route, month, month, f"<h1>{month}</h1>" + self.grid(records, lang))
                    if month_links:
                        body = f'<h1>{esc(text)}</h1><nav class="topics">{"".join(month_links)}</nav>' + self.grid(groups[value], lang)
                self.page(lang, destination, text, text, body)
        for alias, official in ORGANIZATION_ALIASES.items():
            if official in organizations:
                target = path_for(lang, f"manufacturers/{slugify(official)}")
                body = f'<h1>{esc(alias)}</h1><p><a href="{target}"><bdi>{esc(official)}</bdi></a></p>'
                self.page(lang, f"manufacturers/{slugify(alias)}", alias, alias, body)

    def daily(self, lang):
        field = "published_at" if self.release else "discovered_at"
        days = sorted({item[field] for item in self.articles if item.get(field)}, reverse=True)
        latest = max(days, default=None)
        date_section = f'<p class="eyebrow"><time datetime="{latest}">{latest}</time></p>' if latest else ""
        items = [item for item in self.articles if latest and item.get(field) == latest]
        title = label(NAV, "daily", lang)
        desc = tr(("Beiträge der jüngsten Ausgabe. Ereignisdaten stehen in den Artikeln.",
                   "Articles from the latest edition. Event dates are shown in each article."), lang)
        links = "".join(f'<li><a href="{path_for(lang, f"daily/{day}")}">{day}</a></li>' for day in days)
        self.page(lang, "daily", title, desc,
                  date_section + f"<h1>{title}</h1><p>{desc}</p>" + self.grid(items, lang) + f'<ul class="issue-dates">{links}</ul>')
        for day in days:
            matching = [item for item in self.articles if item.get(field) == day]
            self.page(lang, f"daily/{day}", f"{title} · {day}", desc,
                      f'<h1>{title} <time datetime="{day}">{day}</time></h1>' + self.grid(matching, lang))

    def write_article(self, item, lang):
        prose = item[lang]
        title = prose["title"]
        credit = tr(("Recherche und Zusammenstellung: ", "Research and curation: "), lang)
        ai = tr(("Recherche und Textarbeit mit KI-Unterstützung.", "AI-assisted research and writing."), lang)
        curator = f'<p class="byline">{credit}<span itemprop="contributor" itemscope itemtype="https://schema.org/Person"><a itemprop="url" href="{path_for(lang, "editorial")}"><span itemprop="name">{CURATOR}</span></a></span></p>'
        if item.get("legacy"):
            content = prose["inner"]
            content = re.sub(r'<p class="byline">.*?</p>', curator, content, count=1)
            body = f'<article class="article">{content}</article>'
        else:
            visuals = "".join(figure(media, lang, lazy=index > 0) for index, media in enumerate(images_for(item)))
            sources = []
            for source in item["sources"]:
                kind = tr(SOURCE_KINDS.get(source.get("kind"), ("Weiterführender Beleg", "Further evidence")), lang)
                sources.append(f'<li><span>{esc(kind)}</span>{uri_link(source["url"], source[lang])}</li>')
            metadata = "".join(
                f'<div><dt>{esc(tr(heading, lang))}</dt><dd>{self.article_date(item, field, lang)}</dd></div>'
                for field, heading in DATES.items()
                if field in {"source_date", "discovered_at", "published_at"} or field in item
                   or (field == "linkedin_post_date" and any(source.get("kind") == "linkedin" for source in item["sources"]))
            )
            extra = "".join(f'<div><dt>{tr(heading, lang)}</dt><dd>{esc(item[field])}</dd></div>'
                            for field, heading in (("model", ("Modell", "Model")), ("patent", ("Patent", "Patent")))
                            if item.get(field))
            sections = "".join(f'<section><h2>{esc(tr(heading, lang))}</h2><p>{esc(prose[field])}</p></section>'
                               for field, heading in SECTION.items())
            expected = item["organization"]
            dep = path_for(lang, "manufacturers/" + slugify(expected))
            country = path_for(lang, "countries/" + item["country"].lower())
            category = path_for(lang, "topics/" + item["category"])
            maturity = esc(prose["maturity"])
            if item.get("freshness"):
                maturity += " · " + esc(label(FRESHNESS, item["freshness"], lang))
            body = f"""<article class="article" itemscope itemtype="https://schema.org/Article">
<p class="eyebrow"><a href="{category}">{esc(label(TAXONOMY, item["category"], lang))}</a> · {maturity}</p>
<h1 itemprop="headline">{esc(title)}</h1>
<p class="muted"><a href="{dep}">{esc(expected)}</a> · <a href="{country}">{esc(country_label(item["country"], lang))}</a></p>
{curator}<p class="muted">{ai}</p><p class="lead" itemprop="description">{esc(prose["summary"])}</p>
<dl class="facts">{metadata}{extra}</dl>
{visuals}
<div itemprop="articleBody">{sections}</div>
<section class="sources"><h2>{tr(("Originalquellen", "Original sources"), lang)}</h2><ul>{"".join(sources)}</ul></section>
</article>"""
        self.page(lang, f'articles/{item["slug"]}', title, prose["summary"], body, article=item)

    @staticmethod
    def article_date(item, field, lang):
        if not item.get(field):
            return tr(("Ausstehend", "Pending"), lang) if field == "published_at" else tr(("Nicht bestätigt", "Unconfirmed"), lang)
        dated = esc(item[field])
        prop = ' itemprop="datePublished"' if field == "published_at" else ""
        return f'<time datetime="{dated}"{prop}>{dated}</time>'

    def info(self, lang):
        for route in ("impressum", "privacy"):
            here = path_for(lang, route)
            target = legal_path(self.path, here)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(legal_path(ROOT, here), target)
            self.routes.add(here)
        title = label(NAV, "editorial", lang)
        bio = tr(("Kurator des nichtkommerziellen Technikmagazins", "Curator of the non-commercial engineering magazine"), lang)
        standards = tr(("Die Redaktion prüft technische Aussagen, Veröffentlichungsdaten und Bildrechte anhand der Originalquellen. Recherche und Text entstehen mit KI-Unterstützung.",
                        "The editorial process checks technical claims, publication dates and image rights against original sources. Research and writing are AI-assisted."), lang)
        body = (f'<article class="article"><h1>{esc(title)}</h1><p itemscope itemtype="https://schema.org/Person">'
                f'<strong itemprop="name">{CURATOR}</strong> · {bio}</p><p>{standards}</p></article>')
        self.page(lang, "editorial", title, title, body)
        title = label(NAV, "sources", lang)
        desc = tr(("Die direkten Belege stehen in jedem Beitrag. Herstellerangaben, Patentstatus und redaktionelle Bewertung werden getrennt.",
                   "Direct evidence is listed with each article. Manufacturer claims, patent status and editorial assessment are treated separately."), lang)
        self.page(lang, "sources", title, desc, f"<h1>{title}</h1><p>{desc}</p>" + self.grid(self.articles, lang))
        title = label(NAV, "corrections", lang)
        desc = tr(("Sachliche Korrekturen werden mit Datum, betroffener Aussage und zusätzlichem Beleg am Beitrag dokumentiert. Den Kontaktweg finden Sie im Impressum.",
                   "Factual corrections are recorded on the article with the date, affected statement and supporting evidence. The legal notice provides contact details."), lang)
        self.page(lang, "corrections", title, desc,
                  f'<article class="article"><h1>{title}</h1><p>{desc}</p><a href="{path_for(lang, "impressum")}">{label(NAV, "impressum", lang)}</a></article>')

    def feed(self, lang):
        rss = ET.Element("rss", version="2.0")
        channel = ET.SubElement(rss, "channel")
        ET.SubElement(channel, "title").text = "musterteil.de"
        ET.SubElement(channel, "description").text = tr(("Industrielles Innovationsmagazin", "Industrial innovation magazine"), lang)
        ET.SubElement(channel, "link").text = DOMAIN + path_for(lang)
        ET.SubElement(channel, "language").text = lang
        if self.release:
            for article in self.articles:
                entry = ET.SubElement(channel, "item")
                url = DOMAIN + path_for(lang, f'articles/{article["slug"]}')
                ET.SubElement(entry, "guid").text = url
                ET.SubElement(entry, "link").text = url
                ET.SubElement(entry, "title").text = article[lang]["title"]
                ET.SubElement(entry, "description").text = article[lang]["summary"]
                published = datetime.combine(date.fromisoformat(article["published_at"]), time.min, timezone.utc)
                ET.SubElement(entry, "pubDate").text = format_datetime(published, usegmt=True)
        output = self.path / path_for(lang).strip("/") / "feed.xml"
        ET.ElementTree(rss).write(output, encoding="utf-8", xml_declaration=True)

    def generate(self):
        assets = self.path / "assets"
        assets.mkdir()
        for filename in ("edition.css", "magazine.css", "search.js", "article-video.js"):
            shutil.copyfile(ROOT / "assets" / filename, assets / filename)
        for item in self.articles:
            for media in images_for(item):
                relative = Path(media["path"])
                target = self.path / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / relative, target)
        for lang in ("de", "en"):
            self.home(lang)
            self.daily(lang)
            self.directories(lang)
            self.info(lang)
            for item in self.articles:
                if not item.get("sources"):
                    self.write_article(item, lang)
            self.feed(lang)
        localized = load_article_editions(ROOT, self.articles)
        directory_locales = read_directory_locales(ROOT)
        self.routes.update(enhance_articles(ROOT, self.path, self.articles, bool(self.release), localized,
                                            directory_locales))
        self.routes.update(generate_localized_directories(ROOT, self.path, self.articles,
                                                          release=bool(self.release), taxonomy=TAXONOMY,
                                                          organization_slug=slugify, directories=directory_locales,
                                                          translated=localized["articles"]))
        self.routes.update(generate_localized_editions(ROOT, self.path, self.articles, localized["articles"],
                                                       directory_locales,
                                                       release=bool(self.release)))
        sitemap = ET.Element("urlset", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")
        published = {edition_path(lang, f'articles/{item["slug"]}'): item["published_at"]
                     for item in self.articles
                     for lang in ("de", "en", *localized["articles"].get(item["slug"], {}).get("versions", {}))
                     } if self.release else {}
        for route in sorted(self.routes - LEGAL_ROUTES):
            location = ET.SubElement(sitemap, "url")
            ET.SubElement(location, "loc").text = DOMAIN + route
            if route in published:
                ET.SubElement(location, "lastmod").text = published[route]
        ET.ElementTree(sitemap).write(self.path / "sitemap.xml", encoding="utf-8", xml_declaration=True)
        robots = f"User-agent: *\nAllow: /\nSitemap: {DOMAIN}/sitemap.xml\n" if self.release else "User-agent: *\nDisallow: /\n"
        (self.path / "robots.txt").write_text(robots, encoding="utf-8")
        (self.path / ".nojekyll").touch()
        shutil.copyfile(ROOT / "CNAME", self.path / "CNAME")
        return len(self.routes)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalogue", type=Path, default=ROOT / "content" / "articles.json")
    parser.add_argument("--output", default="dist",
                        help="Output folder: dist, dist-preview, or dist-preview-YYYY-MM-DD[-HHMMSS].")
    parser.add_argument("--release", action="store_true", help="Require approved legal pages and article records.")
    args = parser.parse_args()
    if not re.fullmatch(r"dist(?:-preview(?:-\d{4}-\d{2}-\d{2}(?:-\d{6})?)?)?", args.output):
        parser.error("Choose dist or a supported dist-preview folder name inside this checkout.")
    release = None
    articles = validated_articles(args.catalogue)
    if args.release:
        if args.catalogue.resolve() != (ROOT / "content" / "articles.json").resolve():
            parser.error("The release must use the official article catalogue.")
        from release_gate import validate_articles, validate_release
        try:
            release = validate_release(ROOT)
            articles = validate_articles(release, articles)
        except (OSError, ValueError) as error:
            raise SystemExit(str(error)) from error
    else:
        articles.extend(legacy_articles())
    articles.sort(key=lambda item: (item.get("published_at") or "", item.get("discovered_at") or "", item.get("source_date") or ""), reverse=True)
    destination = ROOT / args.output
    if destination.is_symlink() or (destination.exists() and destination.resolve() != destination):
        raise ValueError("Build destination must remain inside this checkout.")
    with tempfile.TemporaryDirectory(prefix=".magazine-build-", dir=ROOT) as temporary:
        staged = Path(temporary) / "edition"
        staged.mkdir()
        pages = Magazine(staged, articles, release).generate()
        previous = Path(temporary) / "previous"
        if destination.exists():
            destination.rename(previous)
        try:
            staged.rename(destination)
        except OSError:
            if previous.exists():
                previous.rename(destination)
            raise
    mode = "release" if release else "draft"
    print(f"Built {pages} multilingual {mode} routes and {len(articles)} articles in {destination}")


if __name__ == "__main__":
    main()
