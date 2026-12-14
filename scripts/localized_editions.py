"""Build localized magazine entry pages from checked-in public summaries."""

import json
import re
import shutil
from html import escape
from urllib.parse import urlsplit


DOMAIN = "https://musterteil.de"
CURATOR = "Amir Mobasheraghdam"
EDITIONS = {
    "de": "Deutsch", "en": "English", "zh-Hans": "简体中文", "ja": "日本語",
    "ko": "한국어", "fr": "Français", "it": "Italiano", "es": "Español",
    "ru": "Русский", "pt": "Português", "tr": "Türkçe", "fa": "فارسی",
}
FULL_EDITIONS = ("de", "en")
RTL = {"fa"}
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*\Z")
CSP = (
    "default-src 'none'; style-src 'self'; img-src 'self'; font-src 'self'; "
    "script-src 'none'; connect-src 'none'; frame-src 'none'; object-src 'none'; "
    "worker-src 'none'; base-uri 'none'; form-action 'none'"
)


def edition_path(language, segment=""):
    base = "/" if language == "de" else f"/{language}/"
    return base + (f"{segment.strip('/')}/" if segment else "")


def edition_alternates():
    links = [f'<link rel="alternate" hreflang="{code}" href="{DOMAIN}{edition_path(code)}">'
             for code in EDITIONS]
    links.append(f'<link rel="alternate" hreflang="x-default" href="{DOMAIN}/">')
    return "\n".join(links)


def edition_navigation(language, label=None):
    if label is None:
        label = "Sprachausgaben" if language == "de" else "Language editions"
    links = []
    for code, name in EDITIONS.items():
        current = ' aria-current="page"' if code == language else ""
        direction = "rtl" if code in RTL else "ltr"
        links.append(f'<a href="{edition_path(code)}" lang="{code}" hreflang="{code}" dir="{direction}"{current}>{name}</a>')
    return f'<nav class="topics edition-languages" aria-label="{escape(label)}">{"".join(links)}</nav>'


def full_edition_links(segment):
    links = [f'<a href="{edition_path(code, segment)}" lang="{code}" hreflang="{code}">{EDITIONS[code]}</a>'
             for code in FULL_EDITIONS]
    return ' <span aria-hidden="true">·</span> '.join(links)


def source_link(source):
    url = source["url"]
    parsed = urlsplit(url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username is not None:
        raise ValueError(f"Invalid localized edition source URL: {url}")
    return (f'<a href="{escape(url)}" rel="noopener noreferrer" referrerpolicy="no-referrer">'
            f'{escape(source["label"])}</a>')


def article_segment(slug):
    if not SLUG.fullmatch(slug):
        raise ValueError(f"Invalid localized edition article slug: {slug}")
    return f"articles/{slug}"


def catalogue_card(article, code, translated, release):
    segment = article_segment(article["slug"])
    date = article.get("published_at") if release else None
    date_html = f' · <time datetime="{escape(date)}" dir="ltr">{escape(date)}</time>' if date else ""
    language = code if translated else "en"
    title = (translated or article["en"])["title"]
    marker = '' if translated else ' <small lang="en" dir="ltr">(EN)</small>'
    return f"""<article class="card" data-catalogue-card>
<h3 lang="{language}" dir="{'rtl' if language in RTL else 'ltr'}"><a href="{edition_path(language, segment)}" hreflang="{language}">{escape(title)}</a>{marker}</h3>
<p class="muted"><bdi>{escape(article['organization'])}</bdi>{date_html}</p>
<p>{full_edition_links(segment)}</p>
</article>"""


def archive_card(record, destination):
    segment = article_segment(record["slug"])
    has_full_pair = all((destination / edition_path(code, segment).strip("/") / "index.html").is_file()
                        for code in FULL_EDITIONS)
    full_links = f'<p>{full_edition_links(segment)}</p>' if has_full_pair else ""
    sources = "".join(source_link(source) for source in record["sources"])
    return f"""<article class="card" data-localized-summary>
<h3>{escape(record['title'])}</h3>
<p class="muted" dir="ltr">{escape(record['attribution'])}</p>
<p>{escape(record['summary'])}</p>
{full_links}<div class="sources">{sources}</div>
</article>"""


def legal_footer(locale):
    return f"""<footer><div class="wrap foot">
<p><bdi>{CURATOR}</bdi> · {escape(locale['ai'])}</p>
<nav aria-label="{escape(locale['legal'])}">
<a href="/impressum/" lang="de">Impressum (DE)</a>
<a href="/privacy/" lang="de">Datenschutz (DE)</a>
<a href="/en/impressum/" lang="en">Legal notice (EN)</a>
<a href="/en/privacy/" lang="en">Privacy (EN)</a>
</nav></div></footer>"""


def render_locale(code, locale, catalogue, navigation, destination, release):
    robots = "index,follow" if release else "noindex,nofollow"
    direction = "rtl" if code in RTL else "ltr"
    canonical = DOMAIN + edition_path(code)
    title = escape(locale["title"])
    description = escape(locale["description"])
    notice = "" if release else f'<aside class="notice">{escape(locale["preview"])}</aside>'
    archives = "\n".join(archive_card(archive, destination) for archive in locale["archives"]) if not release else ""
    archive_html = f'<section><h2>{escape(locale["archive"])}</h2><div class="grid">{archives}</div></section>' if archives else ""
    return f"""<!doctype html>
<html lang="{code}" dir="{direction}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="{robots}">
<meta name="referrer" content="no-referrer">
<meta http-equiv="Content-Security-Policy" content="{escape(CSP)}">
<title>{title} · musterteil.de</title>
<meta name="description" content="{description}">
<link rel="canonical" href="{canonical}">
{edition_alternates()}
<meta property="og:type" content="website">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{description}">
<meta property="og:url" content="{canonical}">
<link rel="stylesheet" href="/assets/edition.css">
</head>
<body>
<a class="skip" href="#main">{escape(locale['skip'])}</a>
<header class="masthead"><div class="top wrap"><a class="brand" href="{edition_path(code)}" dir="ltr">musterteil<span>.de</span></a></div>
<div class="navline">{navigation}</div></header>
<main id="main" class="wrap">
{notice}
{edition_navigation(code, locale['navigation'])}
<section class="hero"><h1>{title}</h1><p>{description}</p><p>{escape(locale['credit'])} <bdi>{CURATOR}</bdi></p></section>
<p><a href="{edition_path(code, 'daily')}">{escape(locale['latest'])}</a></p>
<section><h2>{escape(locale['catalogue'])}</h2><div class="grid">{catalogue}</div></section>
{archive_html}
</main>
{legal_footer(locale)}
</body>
</html>
"""


def generate_localized_editions(root, destination, articles, translations, directories, *, release):
    """Write the 11 summary editions and return the generated homepage routes."""
    data = root / "research" / "locale_editions.json"
    locales = json.loads(data.read_text(encoding="utf-8"))
    expected = set(EDITIONS) - set(FULL_EDITIONS)
    if set(locales) != expected or any(row["name"] != EDITIONS[code] for code, row in locales.items()):
        raise ValueError("Localized edition data does not match the supported language list.")
    stylesheet = root / "assets" / "magazine.css"
    built_stylesheet = destination / "assets" / "magazine.css"
    if stylesheet.resolve() != built_stylesheet.resolve():
        built_stylesheet.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(stylesheet, built_stylesheet)
    for code, locale in locales.items():
        catalogue = "\n".join(catalogue_card(article, code,
                                              translations.get(article["slug"], {}).get("versions", {}).get(code),
                                              release) for article in articles)
        page = destination / code / "index.html"
        labels = directories[code]["ui"]
        navigation = "".join(f'<a href="{edition_path(code, section)}">{escape(labels[section])}</a>'
                             for section in ("daily", "topics", "manufacturers", "countries", "archive"))
        navigation = f'<nav class="wrap" aria-label="{escape(labels["main_nav"])}">{navigation}</nav>'
        page.parent.mkdir(parents=True, exist_ok=True)
        page.write_text(render_locale(code, locale, catalogue, navigation, destination, release), encoding="utf-8")
    return {edition_path(code) for code in locales}
