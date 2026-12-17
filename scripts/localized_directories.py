"""Build native directory and dated-issue pages from the public article catalogue."""

import json
import re
from collections import defaultdict
from html import escape, unescape

from localized_editions import CSP, DOMAIN, EDITIONS, FULL_EDITIONS, RTL, article_segment, edition_path, legal_footer, source_link


SECTIONS = ("daily", "topics", "manufacturers", "countries", "archive")
LOCALES = tuple(code for code in EDITIONS if code not in FULL_EDITIONS)
PATH_COMPONENT = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*\Z")
HEADLINE = re.compile(r"<h1(?:\s[^>]*)?>([^<]+)</h1>", re.IGNORECASE)
PRIMARY_KINDS = {"product", "manufacturer", "publication", "patent", "datasheet", "standard", "research", "paper", "repository"}
ORGANIZATION_ALIASES = {
    # https://www.rosenberger.com/imprint
    "Rosenberger Hochfrequenztechnik": "Rosenberger Hochfrequenztechnik GmbH & Co. KG",
}


def organization_name(name):
    return ORGANIZATION_ALIASES.get(name, name)


def archive_periods(article):
    original = (article.get("original_event_date") or article.get("original_source_publication_date")) if article.get("historical_archive") else None
    source = original or article.get("source_date")
    return (source[:4], source[:7]) if source else ("undated", None)


def read_directory_locales(root):
    data = json.loads((root / "research/directory_locales.json").read_text(encoding="utf-8"))
    if set(data) != set(LOCALES):
        raise ValueError("Directory translations must cover the 11 localized editions.")
    return data


def _navigation(code, labels, current):
    links = []
    for section in SECTIONS:
        selected = ' aria-current="page"' if current == section else ""
        links.append(f'<a href="{edition_path(code, section)}"{selected}>{escape(labels[section])}</a>')
    return f'<nav class="wrap" aria-label="{escape(labels["main_nav"])}">{"".join(links)}</nav>'


def localized_route_navigation(code, root, current=""):
    labels = read_directory_locales(root)[code]["ui"]
    return _navigation(code, labels, current)


def directory_alternates(segment):
    links = [f'<link rel="alternate" hreflang="{code}" href="{DOMAIN}{edition_path(code, segment)}">' for code in EDITIONS]
    links.append(f'<link rel="alternate" hreflang="x-default" href="{DOMAIN}{edition_path("de", segment)}">')
    return "\n".join(links)


def directory_language_navigation(code, segment, label):
    links = []
    for language, name in EDITIONS.items():
        selected = ' aria-current="page"' if code == language else ""
        direction = "rtl" if language in RTL else "ltr"
        links.append(f'<a href="{edition_path(language, segment)}" lang="{language}" dir="{direction}"{selected}>{escape(name)}</a>')
    return f'<nav class="topics edition-languages" aria-label="{escape(label)}">{"".join(links)}</nav>'


def article_href(code, article, destination, translated):
    segment = article_segment(article["slug"])
    page = destination / edition_path(code, segment).strip("/") / "index.html"
    if page.is_file():
        native = translated.get(article["slug"], {}).get("versions", {}).get(code, {})
        if not native.get("title"):
            match = HEADLINE.search(page.read_text(encoding="utf-8"))
            if not match:
                raise ValueError(f"Localized article is missing a headline: {page}")
            native = {"title": unescape(match.group(1).strip())}
        return edition_path(code, segment), code, native
    fallback = edition_path("en", segment)
    if not (destination / fallback.strip("/") / "index.html").is_file():
        raise ValueError(f"Directory article target missing: {fallback}")
    return fallback, "en", {"title": article["en"]["title"]}


def list_directory(code, entries):
    rows = (f'<li><a href="{edition_path(code, segment)}">{escape(title)}</a><span>{count}</span></li>'
            for title, segment, count in entries)
    return '<ul class="directory">' + "".join(rows) + '</ul>'


def date_label(value):
    return f'<time datetime="{escape(value)}" dir="ltr">{escape(value)}</time>'


def current_counts(labels, records):
    if not records:
        return f'<p class="empty">{escape(labels["empty"])}</p>'
    return f'<p class="maker-count">{escape(labels["articles"])} <bdi>{len(records)}</bdi></p>'


def country_label(labels, country):
    return labels["countries"].get(country, country)


def catalogue_card(article, code, directories, target, organization_slug, *, profile=None):
    locale = directories[code]
    labels = locale["ui"]
    href, language, text = target
    title = escape(text["title"])
    direction = "rtl" if language in RTL else "ltr"
    category = escape(locale["topics"][article["category"]])
    country = escape(country_label(locale, article["country"]))
    date = article.get("source_date")
    origin = edition_path(code, "countries/" + article["country"].lower())
    manufacturer = organization_name(article["organization"])
    maker = edition_path(code, "manufacturers/" + organization_slug(manufacturer))
    topic = edition_path(code, "topics/" + article["category"])
    metadata = f'<a href="{maker}"><bdi>{escape(manufacturer)}</bdi></a> · <a href="{origin}">{country}</a>'
    if date:
        metadata += f' · {escape(labels["source_date"])} {date_label(date)}'
    if article.get("model"):
        metadata += f' · <bdi>{escape(article["model"])}</bdi>'
    fallback = f'<p class="muted">{escape(labels["english_fallback"])}</p>' if language == "en" else ""
    summary = f'<p>{escape(text["summary"])}</p>' if text.get("summary") else ""
    details = ""
    picture = ""
    if profile is not None:
        details = "".join(f'<p><strong>{escape(labels[key])}</strong> {escape(text[key])}</p>'
                          for key in ("specifications", "limitations") if text.get(key))
        localized_labels = profile.get("source_labels", {}).get(code)
        for index, source in enumerate(article.get("sources", [])):
            if source.get("kind") not in PRIMARY_KINDS:
                continue
            label = localized_labels[index] if localized_labels else source["en"]
            link = source_link({"url": source["url"], "label": label})
            lang = code if localized_labels else "en"
            details += f'<p class="muted"><bdi lang="{lang}">{link}</bdi></p>'
            break
        if article.get("image") and profile.get("image_alt", {}).get(code):
            media = article["image"]
            credit = source_link({"url": media["source_url"], "label": media["credit"]})
            if media.get("rights_url"):
                credit += " · " + source_link({"url": media["rights_url"], "label": media["rights"]})
            alt = escape(profile["image_alt"][code][0])
            picture = (f'<figure class="evidence-image"><img src="/{escape(media["path"])}" alt="{alt}" loading="lazy">'
                       f'<figcaption>{alt} · <bdi>{credit}</bdi></figcaption></figure>')
    return f"""<article class="card" data-directory-article>{picture}<div class="cardbody">
<p class="eyebrow"><a href="{topic}">{category}</a></p>
<h3><a href="{href}" lang="{language}" dir="{direction}" hreflang="{language}">{title}</a></h3>
<p class="muted">{metadata}</p>{fallback}{summary}{details}
</div></article>"""


def html_page(code, segment, title, body, labels, locale, release):
    canonical = DOMAIN + edition_path(code, segment)
    direction = "rtl" if code in RTL else "ltr"
    section = segment.split("/", 1)[0]
    robots = "index,follow" if release else "noindex,nofollow"
    notice = "" if release else f'<aside class="notice">{escape(locale["preview"])}</aside>'
    label = escape(title)
    editions = directory_language_navigation(code, segment, locale["navigation"])
    return f"""<!doctype html>
<html lang="{code}" dir="{direction}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="{robots}">
<meta name="referrer" content="no-referrer">
<meta http-equiv="Content-Security-Policy" content="{escape(CSP)}">
<title>{label} · musterteil.de</title>
<meta name="description" content="{label}">
<link rel="canonical" href="{canonical}">
{directory_alternates(segment)}
<link rel="stylesheet" href="/assets/edition.css">
</head>
<body>
<a class="skip" href="#main">{escape(locale["skip"])}</a>
<header class="masthead"><div class="wrap top"><a class="brand" href="{edition_path(code)}" dir="ltr">musterteil<span>.de</span></a></div>
<div class="navline">{_navigation(code, labels, section)}</div></header>
<main id="main" class="wrap">{notice}{editions}<h1>{label}</h1>{body}</main>
{legal_footer(locale)}
</body>
</html>
"""


def article_groups(articles, organization_slug, release):
    groups = {section: defaultdict(list) for section in SECTIONS}
    organizations = {}
    for article in articles:
        name = organization_name(article["organization"])
        registry_key = organization_slug(name)
        if not PATH_COMPONENT.fullmatch(registry_key) or (registry_key in organizations and organizations[registry_key] != name):
            raise ValueError(f"Invalid or ambiguous manufacturer profile slug: {registry_key}")
        organizations[registry_key] = name
        country = article["country"].lower()
        category = article["category"]
        if not PATH_COMPONENT.fullmatch(country) or not PATH_COMPONENT.fullmatch(category):
            raise ValueError("Invalid country or topic route in article catalogue.")
        groups["manufacturers"][registry_key].append(article)
        groups["countries"][country].append(article)
        groups["topics"][category].append(article)
        year, month = archive_periods(article)
        groups["archive"][year].append(article)
        if month:
            groups["archive"][f"{year}/{month}"].append(article)
        issue = article.get("published_at" if release else "discovered_at")
        if issue:
            groups["daily"][issue].append(article)
    return groups, organizations


def _write_directory(destination, code, segment, title, body, labels, locale, release):
    route = edition_path(code, segment)
    path = destination / route.strip("/") / "index.html"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(html_page(code, segment, title, body, labels, locale, release), encoding="utf-8")
    return route


def generate_localized_directories(root, destination, articles, *, release, taxonomy, organization_slug,
                                   directories, translated):
    """Return every generated localized directory route for sitemap integration."""
    locales = json.loads((root / "research/locale_editions.json").read_text(encoding="utf-8"))
    groups, organizations = article_groups(articles, organization_slug, release)
    routes = set()
    for code, directory in directories.items():
        labels = directory["ui"]
        if set(taxonomy) != set(directory["topics"]):
            raise ValueError(f"Localized technology labels do not match the taxonomy: {code}")
        targets = {record["slug"]: article_href(code, record, destination, translated) for record in articles}
        headings = {
            "manufacturers": organizations,
            "countries": {country: country_label(directory, country.upper()) for country in groups["countries"]},
            "topics": directory["topics"],
            "archive": {period: (labels["undated"] if period == "undated" else period.rsplit("/", 1)[-1])
                        for period in groups["archive"]},
            "daily": {day: day for day in groups["daily"]},
        }
        for section in SECTIONS:
            names = headings[section]
            if section in {"daily", "archive"}:
                keys = sorted(names, key=lambda key: (key != "undated", key), reverse=True)
            else:
                keys = sorted(names, key=lambda key: names[key].casefold())
            entries = [(names[key], f"{section}/{key}", len(groups[section][key])) for key in keys]
            body = list_directory(code, entries)
            if section == "archive":
                years = [entry for entry in entries if entry[1].count("/") == 1]
                body = f'<p class="directory-intro">{escape(labels["archive_basis"])}</p>' + list_directory(code, years)
            if section == "daily" and keys:
                newest = keys[0]
                date_kind = labels["edition_date"] if release else labels["preview_date"]
                issue_link = edition_path(code, f"daily/{newest}")
                headline = f'<p class="eyebrow">{escape(labels["latest"])}</p>'
                cards = "".join(catalogue_card(record, code, directories, targets[record["slug"]], organization_slug)
                                for record in groups[section][newest])
                body = headline + f'<p>{escape(date_kind)} <a href="{issue_link}">{date_label(newest)}</a></p>' + f'<div class="grid">{cards}</div>' + body
            if not keys:
                body = current_counts(labels, [])
            routes.add(_write_directory(destination, code, section, labels[section], body, labels, locales[code], release))
            for key, (title, segment, _) in zip(keys, entries, strict=True):
                records = groups[section][key]
                intro = current_counts(labels, records)
                if section == "archive" and "/" not in key:
                    months = [entry for entry in entries if entry[1].startswith(segment + "/")]
                    if months:
                        intro += list_directory(code, months)
                if section == "manufacturers":
                    models = dict.fromkeys(record["model"] for record in records if record.get("model"))
                    if models:
                        descriptions = " · ".join(f'<bdi>{escape(model)}</bdi>' for model in models)
                        intro += f'<p class="maker-model"><strong>{escape(labels["models"])}</strong> {descriptions}</p>'
                cards = "".join(catalogue_card(record, code, directories, targets[record["slug"]], organization_slug,
                                               profile=translated.get(record["slug"], {}) if section == "manufacturers" else None)
                                for record in records)
                body = intro + (f'<div class="grid">{cards}</div>' if cards else "")
                routes.add(_write_directory(destination, code, segment, title, body, labels, locales[code], release))
        for alias, official in ORGANIZATION_ALIASES.items():
            official_slug = organization_slug(official)
            if official_slug not in organizations:
                continue
            target = edition_path(code, f"manufacturers/{official_slug}")
            body = f'<p><a href="{target}"><bdi>{escape(official)}</bdi></a></p>'
            segment = f"manufacturers/{organization_slug(alias)}"
            routes.add(_write_directory(destination, code, segment, alias, body, labels, locales[code], release))
    return routes
