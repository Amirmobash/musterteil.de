"""Shared page shell and components. Every edition uses the same markup."""

import re
from collections import Counter
from html import escape

from catalogue import ROOT, image_size, images_for, organization_name, require_https, slugify
from localized_editions import (CSP, CURATOR, DOMAIN, EDITIONS, FULL_EDITIONS, OG_LOCALES, PUBLIC_EDITIONS, RTL, SCRIPT_CSP, SECTIONS,
                                alternates, direction, edition_path)


PERSIAN_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
SITE_PAGES = {
    "editorial": ("Über mich", "About me"),
    "sources": ("Quellen", "Sources"),
    "corrections": ("Korrekturen", "Corrections"),
    "impressum": ("Impressum", "Legal notice"),
    "privacy": ("Datenschutz", "Privacy"),
}
WIRE_ROW = 46


def esc(value):
    return escape(str(value), quote=True)


def external(url, label):
    return f'<a href="{esc(require_https(url))}" rel="noopener noreferrer" referrerpolicy="no-referrer">{esc(label)}</a>'


class Edition:
    """One public language with everything needed to render its pages."""

    def __init__(self, code, strings, catalogue, previews, release):
        self.code = code
        self.text = strings
        self.release = release
        self.previews = previews
        self.labels = catalogue["ui"][code]
        self.translations = catalogue["articles"]
        self.keys = catalogue["keys"]
        self.date_extras = catalogue["date_extras"].get(code, {})

    # Values -------------------------------------------------------------

    def path(self, segment=""):
        return edition_path(self.code, segment)

    def number(self, value):
        return str(value).translate(PERSIAN_DIGITS) if self.code == "fa" else str(value)

    def date(self, value):
        year, month, day = value.split("-")
        months = self.text["months"]
        shown = "1er" if self.code == "fr" and day == "01" else str(int(day))
        return self.number(self.text["date"].format(
            y=year, n=int(month), d=shown, m=months[int(month) - 1] if months else ""))

    def month(self, value):
        year, month = value.split("-")
        months = self.text.get("month_names") or self.text["months"]
        name = self.text["month_year"].format(y=year, n=int(month), m=months[int(month) - 1] if months else "")
        return self.number(name[:1].upper() + name[1:])

    def time(self, value, attributes=""):
        return f'<time datetime="{esc(value)}"{attributes}>{esc(self.date(value))}</time>'

    def country(self, code):
        return self.text["countries"].get(code, code)

    def prose(self, article):
        if self.code in FULL_EDITIONS:
            return article[self.code]
        prose = self.translations[article["slug"]]["versions"][self.code]
        if self.code in RTL:
            # Keep trademark signs attached to the Latin name before them.
            return {key: re.sub(r"([®™©])", "\\1\u200e", value) for key, value in prose.items()}
        return prose

    def has(self, article):
        return self.code in FULL_EDITIONS or self.code in self.translations.get(article["slug"], {}).get("versions", {})

    def captions(self, article):
        if self.code in FULL_EDITIONS:
            return [image[self.code] for image in images_for(article)]
        return self.translations[article["slug"]]["image_alt"][self.code]

    def source_labels(self, article):
        if self.code in FULL_EDITIONS:
            return [source[self.code] for source in article["sources"]]
        return self.translations[article["slug"]]["source_labels"][self.code]

    # Components ---------------------------------------------------------

    def delivered(self, image, size):
        return self.previews.get(image["path"], {}).get(size) or image["path"]

    def picture(self, image, alt, size, *, eager=False):
        source = self.delivered(image, size)
        width, height = image_size(ROOT / source)
        loading = ' fetchpriority="high"' if eager else ' loading="lazy" decoding="async"'
        return f'<img src="/{esc(source)}" alt="{esc(alt)}" width="{width}" height="{height}"{loading}>'

    def article_link(self, article, content, attributes=""):
        return f'<a href="{self.path("articles/" + article["slug"])}"{attributes}>{content}</a>'

    def maker_link(self, article):
        name = organization_name(article["organization"])
        return f'<a href="{self.path("manufacturers/" + slugify(name))}"><bdi>{esc(name)}</bdi></a>'

    def topic_link(self, article):
        return f'<a href="{self.path("topics/" + article["category"])}">{esc(self.text["topics"][article["category"]])}</a>'

    def thumbnail(self, article, *, size="card", eager=False):
        if not article.get("image"):
            return ""
        image = article["image"]
        shown = self.picture(image, self.captions(article)[0], size, eager=eager)
        credit = external(image["source_url"], image["credit"])
        return (f'<figure class="evidence-image">{self.article_link(article, shown, " tabindex=\"-1\"")}'
                f'<figcaption><bdi>{credit}</bdi></figcaption></figure>')

    def entry(self, article, *, heading="h3", lead=False, searchable=False, size="card"):
        prose = self.prose(article)
        dated = article.get("published_at") if self.release else article.get("source_date")
        attributes = ""
        if searchable:
            fields = {"category": article["category"], "country": article["country"], "type": article["type"],
                      "organization": organization_name(article["organization"]), "date": article.get("source_date") or ""}
            attributes = " data-article " + " ".join(f'data-{key}="{esc(value)}"' for key, value in fields.items())
        topic, kind = self.text["topics"][article["category"]], self.text["types"][article["type"]]
        facts = [self.maker_link(article), esc(self.country(article["country"]))]
        if dated:
            facts.append(self.time(dated))
        model = f'<span hidden>{esc(article["model"])}</span>' if searchable and article.get("model") else ""
        return (f'<article class="entry{" entry--lead" if lead else ""}"{attributes}>'
                f'{self.thumbnail(article, size="full" if lead else size, eager=lead)}'
                f'<div class="entry-text"><p class="entry-kind">{self.topic_link(article)} '
                f'{f"<span>{esc(kind)}</span>" if kind != topic else ""}</p>'
                f'<{heading}>{self.article_link(article, esc(prose["title"]))}</{heading}>'
                f'<p class="entry-summary">{esc(prose["summary"])}</p>'
                f'<ul class="entry-facts">{"".join(f"<li>{fact}</li>" for fact in facts)}</ul>{model}</div></article>')

    def entries(self, articles, **options):
        if not articles:
            return f'<p class="empty">{esc(self.text["empty"])} <a href="{self.path("archive")}">{esc(self.text["all_articles"])}</a></p>'
        return f'<div class="entries">{"".join(self.entry(article, **options) for article in articles)}</div>'

    def register(self, rows):
        """A plain index: name, detail and number of articles."""
        items = "".join(f'<li{"" if count else " class=\"is-empty\""}><a href="{self.path(segment)}"><bdi>{esc(name)}</bdi></a>'
                        f'<span class="register-detail">{esc(detail)}</span>'
                        f'<span class="register-count">{self.number(count)}</span></li>'
                        for name, segment, detail, count in rows)
        return f'<ul class="register">{items}</ul>'

    def harness(self, articles):
        """Draw the covered technologies as a cable harness. Wire width follows the number of articles."""
        counts = Counter(article["category"] for article in articles).most_common()
        items = "".join(f'<li><a href="{self.path("topics/" + topic)}">{esc(self.text["topics"][topic])}</a>'
                        f' <span>{self.number(count)}</span></li>' for topic, count in counts)
        return (wiring([count for _, count in counts]) +
                f'<nav class="harness" id="topics" aria-labelledby="topics-heading"><h2 id="topics-heading">'
                f'{esc(self.text["topics_heading"])}</h2><ul>{items}</ul></nav>')

    def search(self, articles):
        groups = (
            ("category", "topic", {a["category"]: self.text["topics"][a["category"]] for a in articles}),
            ("country", "country", {a["country"]: self.country(a["country"]) for a in articles}),
            ("organization", "organization", {name: name for name in (organization_name(a["organization"]) for a in articles)}),
            ("type", "type", {a["type"]: self.text["types"][a["type"]] for a in articles}),
        )
        selects = "".join(
            f'<label>{esc(self.text[label])}<select data-filter="{field}" name="{field}"><option value="">{esc(self.text["all"])}</option>'
            + "".join(f'<option value="{esc(key)}">{esc(value)}</option>'
                      for key, value in sorted(values.items(), key=lambda pair: pair[1].casefold()))
            + '</select></label>' for field, label, values in groups)
        return (f'<section class="search-panel" id="search-panel" aria-label="{esc(self.text["search"])}">'
                f'<div class="controls" id="search-controls" hidden><label class="search-field">{esc(self.text["search"])}'
                f'<input type="search" id="search" name="q" autocomplete="off" spellcheck="false" placeholder="{esc(self.text["search_hint"])}…"></label>'
                f'{selects}<label>{esc(self.text["from_date"])}<input type="date" id="date-from" name="from"></label>'
                f'<button id="reset" type="button">{esc(self.text["reset"])}</button></div>'
                f'<p id="results" role="status" hidden><span data-total data-digits="{"fa" if self.code == "fa" else "en"}"></span> {esc(self.text["shown"])}</p>'
                f'<p id="no-results" class="empty" hidden>{esc(self.text["no_match"])}</p></section>')

    # Page shell ---------------------------------------------------------

    def languages(self, segment, available, css_class):
        links = "".join(
            f'<a href="{edition_path(code, segment)}" lang="{code}" hreflang="{code}" dir="{direction(code)}"'
            f'{" aria-current=\"page\"" if code == self.code else ""}>{name}</a>'
            for code, name in EDITIONS.items() if code in available)
        if len(available) < 2:
            return ""
        label = esc(self.text["languages"])
        return (f'<details class="languages"><summary aria-label="{label}: {EDITIONS[self.code]}">{EDITIONS[self.code]}</summary>'
                f'<nav class="{css_class}" aria-label="{label}">{links}</nav></details>')

    def preloads(self):
        """Fonts arrive with the page, so text never shifts after it is drawn."""
        names = ["sofia-sans-latin", "sofia-sans-semi-condensed-latin"]
        names += {"fa": ["vazirmatn-arabic"], "ru": ["sofia-sans-cyrillic", "sofia-sans-semi-condensed-cyrillic"]}.get(self.code, [])
        return "\n".join(f'<link rel="preload" href="/assets/fonts/{name}.woff2" as="font" type="font/woff2" crossorigin>' for name in names)

    def footer(self):
        column = FULL_EDITIONS.index(self.code if self.code in FULL_EDITIONS else "en")
        links = [(self.path(page), SITE_PAGES[page][column], self.code) for page in ("editorial", "sources", "corrections")]
        links += [("/en/impressum/", "Legal notice", "en"), ("/en/privacy/", "Privacy", "en"),
                  ("/impressum/", "Impressum", "de"), (self.path() + "feed.xml", "RSS", self.code)]
        nav = "".join(f'<a href="{href}"{"" if language == self.code else f" lang=\"{language}\""}>{esc(name)}</a>'
                      for href, name, language in links)
        return (f'<footer><div class="wrap foot"><p><strong translate="no">musterteil.de</strong> {esc(self.text["credit"])}: <a href="{self.path("editorial")}"><bdi>{CURATOR}</bdi></a>. Free news magazine without cookies or tracking.</p>'
                f'<nav aria-label="{esc(self.text["legal"])}">{nav}</nav></div></footer>')

    def page(self, segment, title, description, body, *, available=PUBLIC_EDITIONS, article=None, searchable=False,
             indexed=True, policy=None, video=False):
        here = self.path(segment)
        section = segment.split("/", 1)[0]
        nav = "".join(f'<a href="{self.path(part)}"{" aria-current=\"page\"" if part == section else ""}>{esc(self.text["nav"][part])}</a>'
                      for part in SECTIONS)
        robots = ("index,follow" if indexed else "noindex,follow") if self.release else "noindex,nofollow"
        image = article and article.get("image")
        social = (f'<meta property="og:image" content="{DOMAIN}/{esc(self.delivered(image, "full"))}">\n<meta name="twitter:card" content="summary_large_image">'
                  if image else f'<meta property="og:image" content="{DOMAIN}/assets/icon-180.png">')
        if article and self.release:
            social += f'\n<meta property="article:published_time" content="{esc(article["published_at"])}">'
        token = self.release.get("search_console_verification") if self.release and not segment else None
        if token and not re.fullmatch(r"[A-Za-z0-9_-]+", token):
            raise ValueError("Invalid Google Search Console verification token.")
        extras = f'\n<meta name="google-site-verification" content="{esc(token)}">' if token else ""
        if self.code in FULL_EDITIONS:
            extras += f'\n<link rel="alternate" type="application/rss+xml" href="{self.path()}feed.xml" title="musterteil.de">'
        for script, wanted in (("search", searchable), ("article-video", video)):
            if wanted:
                extras += f'\n<script src="/assets/{script}.js" defer></script>'
        notice = "" if self.release else f'<p class="notice wrap">{"Redaktionelle Vorschau, nicht veröffentlicht" if self.code == "de" else "Editorial preview, not published"}</p>'
        switch = self.languages(segment, available, "article-languages" if article else "edition-languages")
        heading = esc(title) if title.startswith("musterteil") else f"{esc(title)} · musterteil.de"
        return f"""<!doctype html>
<html lang="{self.code}" dir="{direction(self.code)}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="{robots}">
<meta name="referrer" content="no-referrer">
<meta http-equiv="Content-Security-Policy" content="{esc(policy or (SCRIPT_CSP if searchable else CSP))}">
<title>{heading}</title>
<meta name="description" content="{esc(description)}">
<meta name="theme-color" content="#ffffff">
<link rel="canonical" href="{DOMAIN}{here}">
{alternates(segment, available)}
<link rel="icon" href="/assets/icon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="/assets/icon-180.png">
{self.preloads()}
<link rel="stylesheet" href="/assets/edition.css">
<meta property="og:site_name" content="musterteil.de">
<meta property="og:type" content="{"article" if article else "website"}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(description)}">
<meta property="og:url" content="{DOMAIN}{here}">
<meta property="og:locale" content="{OG_LOCALES[self.code]}">
{social}{extras}
</head>
<body>
<a class="skip" href="#main">{esc(self.text["skip"])}</a>
<header class="masthead"><div class="wrap bar">
<a class="brand" href="{self.path()}" dir="ltr" translate="no">musterteil<span>.de</span></a>
<nav class="sections" aria-label="{esc(self.text["main_nav"])}">{nav}</nav>
<a class="search-link" href="{self.path("archive")}#search-panel">{esc(self.text["search"])}</a>
{switch}
</div></header>
<main id="main" tabindex="-1">{notice}{body}</main>
{self.footer()}
</body>
</html>
"""


def wiring(counts):
    """Two drawings of one harness: wide for large screens, upright for phones. Both stretch to their box."""
    rows = len(counts)
    height = rows * WIRE_ROW
    widths = [2.5 + 1.1 * count for count in counts]
    bundle = sum(widths) + 1.5 * (rows - 1)

    def paths(anchor, start, bend):
        output, offset = [], anchor - bundle / 2
        for index, width in enumerate(widths):
            y = offset + width / 2
            offset += width + 1.5
            end = (index + .5) * WIRE_ROW
            # The outermost wires of a bundle leave it first.
            turn = start + bend * abs(index - (rows - 1) / 2) / max(rows - 1, 1) * -.5 + bend * .25
            output.append(f'<path d="M0 {y:.1f}H{turn:.0f}C{turn + (1000 - turn) * .55:.0f} {y:.1f} {turn + (1000 - turn) * .4:.0f} {end:.1f} 1000 {end:.1f}" '
                          f'stroke-width="{width:.1f}"/>')
        return "".join(output)

    def drawing(css_class, anchor, start, bend, jacket):
        edge = bundle / 2 + 5
        return (f'<svg class="wiring {css_class}" viewBox="0 0 1000 {height}" height="{height}" preserveAspectRatio="none" aria-hidden="true" focusable="false">'
                f'<g class="wires">{paths(anchor, start, bend)}</g>'
                f'<rect class="jacket" x="-10" y="{anchor - edge:.1f}" width="{jacket + 10}" height="{2 * edge:.1f}"/></svg>')

    return (drawing("wiring--wide", height - bundle / 2 - 26, 560, 200, 500)
            + drawing("wiring--narrow", height / 2, 330, 160, 240))


def scale_drawing(row):
    """Draw two values so that their sizes compare directly: diameters, lengths or single events."""
    parts = []
    for name, value in row["values"]:
        if row["kind"] == "diameter":
            largest = max(number for _, number in row["values"])
            radius = 78 * value / largest
            drawing = (f'<svg viewBox="0 0 160 160" aria-hidden="true">'
                       f'<circle class="sheath" cx="{radius + 1:.1f}" cy="{158 - radius:.1f}" r="{radius:.1f}"/></svg>')
            shown = f'{value} {row["unit"]}'
        elif row["kind"] == "length":
            largest = max(number for _, number in row["values"])
            drawing = (f'<svg viewBox="0 0 400 34" preserveAspectRatio="none" aria-hidden="true">'
                       f'<rect class="sheath" width="{400 * value / largest:.1f}" height="34"/></svg>')
            shown = f'{value} {row["unit"]}'
        else:
            done, total = value
            columns = 13
            dots = "".join(f'<circle class="{"hit" if index < done else "miss"}" cx="{index % columns * 24 + 12}" cy="{index // columns * 24 + 12}" r="8"/>'
                           for index in range(total))
            drawing = f'<svg viewBox="0 0 {columns * 24} {((total - 1) // columns + 1) * 24}" aria-hidden="true">{dots}</svg>'
            shown = f"{done} of {total}"
        parts.append(f'<div><dt>{esc(name)}</dt><dd>{drawing}<strong>{esc(shown)}</strong></dd></div>')
    return f'<dl class="scale-{row["kind"]}">{"".join(parts)}</dl>'
