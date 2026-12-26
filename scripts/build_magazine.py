"""Build the static magazine from the editorial catalogue."""

import argparse
import re
import shutil
import tempfile
from collections import defaultdict
from datetime import date, datetime, time, timezone
from email.utils import format_datetime
from pathlib import Path
from xml.etree import ElementTree as ET

from article_videos import article_policy, load_video_reviews, render_videos
from catalogue import (ORGANIZATION_ALIASES, ROOT, TAXONOMY, TYPES, archive_periods, images_for, load_article_editions,
                       load_articles, load_interface, load_previews, organization_name, primary_sources, read_json, slugify)
from layout import SITE_PAGES, Edition, esc, external, scale_drawing
from localized_editions import CURATOR, DEFAULT_EDITION, DOMAIN, EDITIONS, FULL_EDITIONS, PUBLIC_EDITIONS
from release_gate import LEGAL_ROUTES, legal_path


HOME_ARTICLES = 12
DAILY_ISSUES = 5
ASSETS = ("edition.css", "magazine.css", "search.js", "article-video.js", "icon.svg", "icon-180.png")
# Labels used only by the German and English editions.
TYPE_INDEX = ("Beitragsarten", "Article types")
ARCHIVE_LABELS = {"de": "Historischer Archivbeitrag", "en": "Retrospective archive article", "zh-Hans": "档案回顾", "ja": "アーカイブ回顧記事", "ko": "아카이브 회고 기사", "fr": "Article rétrospectif", "it": "Articolo retrospettivo", "es": "Artículo retrospectivo", "ru": "Ретроспективная статья", "pt": "Artigo retrospetivo", "tr": "Arşiv retrospektifi", "fa": "مقالهٔ مروری آرشیو"}
SOURCES_INTRO = ("Die direkten Belege stehen in jedem Beitrag. Herstellerangaben, Patentstatus und redaktionelle Bewertung werden getrennt.",
                 "Direct evidence is listed with each article. Manufacturer claims, patent status and editorial assessment are treated separately.")
CORRECTIONS = ("Sachliche Korrekturen werden mit Datum, betroffener Aussage und zusätzlichem Beleg am Beitrag dokumentiert. Den Kontaktweg finden Sie im Impressum.",
               "Factual corrections are recorded on the article with the date, affected statement and supporting evidence. The legal notice provides contact details.")


HOUSE_RULES = '''<section class="house" aria-labelledby="house"><div class="wrap house-grid">
<h2 id="house">A news magazine that asks nothing of you</h2>
<ul>
<li><strong>News, not a shop.</strong> musterteil.de reports on new and historical developments in cables, connectors and wire processing. Nothing is sold here and no services are offered.</li>
<li><strong>Free.</strong> Reading costs nothing. There are no advertisements, sponsored posts, paid links or subscriptions.</li>
<li><strong>Nothing is stored about you.</strong> No cookies, no tracking, no analytics, no accounts, no forms. Your browser keeps nothing from this site.</li>
<li><strong>Videos only on request.</strong> A video loads from its provider only after you press play on it.</li>
<li><strong>Ask for removal.</strong> If a post concerns you or your company and you want it changed or removed, send an email to the address in the <a href="/en/impressum/">legal notice</a>.</li>
</ul>
<p class="house-note">To deliver pages, our host GitHub Pages processes your IP address. The <a href="/en/privacy/">privacy notice</a> explains this.</p>
</div></section>'''


BENCH = '''<section class="bench" aria-labelledby="bench"><div><h2 id="bench">From the editor\u2019s workbench</h2>
<p>Amir Mobasheraghdam compiles this magazine. He works in mechanical design, embedded systems and industrial automation, and publishes his own test equipment as open projects.</p>
<p><a href="/editorial/">About Amir</a></p></div>
<ul><li><a href="https://github.com/Amirmobash/fiber-optic-tester" rel="noopener noreferrer" referrerpolicy="no-referrer">Fiber Optic Tester</a><span>Two-channel Arduino device that shows whether light gets through a fiber. It is not a calibrated loss meter.</span></li>
<li><a href="https://github.com/Amirmobash/kabeldiagnose-system" rel="noopener noreferrer" referrerpolicy="no-referrer">Cable diagnosis system</a><span>Eight-channel prototype that finds shorts, open circuits and wiring faults.</span></li>
<li><a href="https://github.com/Amirmobash/LROX-STEP" rel="noopener noreferrer" referrerpolicy="no-referrer">LROX STEP</a><span>CAD reference models for mounting sensors.</span></li></ul></section>'''


def unique(values):
    return list(dict.fromkeys(values))


class Magazine:
    def __init__(self, path, articles, catalogue, release):
        self.path = path
        self.articles = articles
        self.catalogue = catalogue
        self.release = release
        self.videos = load_video_reviews(ROOT)
        self.profiles = read_json(ROOT, "content/about_editorial.json")
        self.awaiting = set(read_json(ROOT, "content/awaiting_review.json"))
        self.routes = {}

    def write(self, edition, segment, title, description, body, **options):
        route = edition.path(segment)
        if route in self.routes:
            raise ValueError(f"Two pages share the route {route}")
        target = self.path / route.strip("/") / "index.html"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(edition.page(segment, title, description, body, **options), encoding="utf-8")
        article = options.get("article")
        if options.get("indexed", True):
            self.routes[route] = article["published_at"] if article and self.release else None
        else:
            self.routes[route] = False

    # Pages --------------------------------------------------------------

    def home(self, edition, articles):
        text = edition.text
        lead = next((item for item in articles if item.get("featured")), articles[0])
        latest = [item for item in articles if item is not lead][:HOME_ARTICLES]
        body = (f'<div class="hero"><div class="wrap hero-grid"><div class="hero-text"><h1>{esc(text["home_title"])}</h1>'
                f'<p>{esc(text["home_intro"])}</p></div>{edition.harness(articles)}</div></div>'
                f'{HOUSE_RULES}<div class="wrap">{edition.entry(lead, heading="h2", lead=True)}</div>'
                f'{self.comparisons(edition, articles)}<div class="wrap">'
                f'<section aria-labelledby="latest"><h2 class="section-title" id="latest">{esc(text["latest"])}</h2>'
                f'{self.front(edition, latest)}'
                f'<p class="more"><a class="button" href="{edition.path("archive")}">{esc(text["all_articles"])}</a></p></section>{BENCH if edition.code == "en" else ""}</div>')
        self.write(edition, "", text["home_title"], text["home_description"], body)

    @staticmethod
    def comparisons(edition, articles):
        """Pairs of documented values from the articles, drawn in proportion."""
        if edition.code != "en":
            return ""
        known = {item["slug"]: item for item in articles}
        figures = "".join(
            f'<figure class="scale"><h3>{edition.article_link(known[row["article"]], esc(row["title"]))}</h3>'
            f'{scale_drawing(row)}<figcaption>{esc(row["note"])}</figcaption></figure>'
            for row in read_json(ROOT, "content/comparisons.json") if row["article"] in known)
        return (f'<section class="scales" aria-labelledby="scales"><div class="wrap"><h2 id="scales">Drawn to scale</h2>'
                f'<div class="scale-grid">{figures}</div></div></section>') if figures else ""

    @staticmethod
    def front(edition, articles):
        """One large story, two smaller ones, then plain headlines."""
        main, side, rest = articles[:1], articles[1:3], articles[3:]
        field = "published_at" if edition.release else "source_date"
        briefs = "".join(f'<li>{edition.article_link(item, esc(edition.prose(item)["title"]))}'
                         f'<span>{esc(organization_name(item["organization"]))}{f", {edition.time(item[field])}" if item.get(field) else ""}</span></li>'
                         for item in rest)
        return (f'<div class="front"><div>{"".join(edition.entry(item, size="full") for item in main)}</div>'
                f'<div class="front-side">{"".join(edition.entry(item) for item in side)}</div></div>'
                f'{f"<ul class=\"briefs\">{briefs}</ul>" if briefs else ""}')

    def listing(self, edition, segment, title, articles, *, heading=None, intro="", before="", **options):
        """Title, optional introduction and a set of articles."""
        description = intro or f'{title}. {edition.text["home_description"]}'
        lead = f'<p class="lead">{esc(intro)}</p>' if intro else ""
        body = (f'<div class="wrap"><header class="page-head"><h1>{heading or esc(title)}</h1>{lead}</header>'
                f'{before}{edition.entries(articles, heading="h2")}</div>')
        self.write(edition, segment, title, description, body, indexed=bool(articles), **options)

    def index(self, edition, segment, title, intro, rows, *, after="", **options):
        body = (f'<div class="wrap"><header class="page-head"><h1>{esc(title)}</h1>'
                f'{f"<p class=\"lead\">{esc(intro)}</p>" if intro else ""}</header>{edition.register(rows)}{after}</div>')
        self.write(edition, segment, title, intro or f'{title}. {edition.text["home_description"]}', body, **options)

    def classifications(self, edition, articles):
        tables = [("topics", edition.text["nav"]["topics"], edition.text["topics"], "category")]
        if edition.code in FULL_EDITIONS:
            column = FULL_EDITIONS.index(edition.code)
            tables.append(("type", TYPE_INDEX[column], {key: names[column] for key, names in TYPES.items()}, "type"))
        for route, heading, names, field in tables:
            groups = defaultdict(list)
            for item in articles:
                groups[item[field]].append(item)
            rows = sorted(((names[key], f"{route}/{key}", " · ".join(unique(organization_name(item["organization"]) for item in groups[key])[:3]),
                            len(groups[key])) for key in names if groups[key]), key=lambda row: (-row[3], row[0].casefold()))
            self.index(edition, route, heading, "", rows)
            for key, name in names.items():
                self.listing(edition, f"{route}/{key}", name, groups[key])

    def manufacturers(self, edition, articles):
        text = edition.text
        groups = defaultdict(list)
        for item in articles:
            groups[organization_name(item["organization"])].append(item)
        names = sorted(groups, key=str.casefold)
        if len({slugify(name) for name in names}) != len(names):
            raise ValueError("Ambiguous manufacturer routes.")
        rows = [(name, "manufacturers/" + slugify(name),
                 " · ".join(unique([edition.country(item["country"]) for item in groups[name]]
                                   + [text["topics"][item["category"]] for item in groups[name]])), len(groups[name])) for name in names]
        self.index(edition, "manufacturers", text["nav"]["manufacturers"], text["makers_intro"], rows)
        for name, segment, detail, _ in rows:
            records = groups[name]
            models = unique(item["model"] for item in records if item.get("model"))
            model_list = f'<p class="models"><strong>{esc(text["models"])}</strong> {" · ".join(f"<bdi>{esc(model)}</bdi>" for model in models)}</p>' if models else ""
            profiles = "".join(self.profile(edition, item) for item in records)
            body = (f'<div class="wrap"><header class="page-head"><h1><bdi>{esc(name)}</bdi></h1>'
                    f'<p class="lead">{esc(detail)}</p>{model_list}</header>{profiles}</div>')
            self.write(edition, segment, name, f"{name}: {detail}", body)
        for alias, official in ORGANIZATION_ALIASES.items():
            if official in groups:
                body = (f'<div class="wrap"><header class="page-head"><h1>{esc(alias)}</h1></header>'
                        f'<p><a href="{edition.path("manufacturers/" + slugify(official))}"><bdi>{esc(official)}</bdi></a></p></div>')
                self.write(edition, "manufacturers/" + slugify(alias), alias, official, body, indexed=False)

    @staticmethod
    def profile(edition, article):
        prose, text = edition.prose(article), edition.text
        labels = edition.source_labels(article)
        facts = "".join(f'<h3>{esc(text[key])}</h3><p>{esc(prose[key])}</p>' for key in ("specifications", "limitations"))
        sources = "".join(f'<li><bdi>{external(source["url"], labels[index])}</bdi></li>' for index, source in primary_sources(article)[:3])
        return (f'<section class="profile">{edition.entry(article, heading="h2")}<div class="profile-facts">{facts}'
                f'<h3>{esc(text["sources"])}</h3><ul>{sources}</ul></div></section>')

    def countries(self, edition, articles):
        groups = defaultdict(list)
        for item in articles:
            groups[item["country"]].append(item)
        rows = sorted(((edition.country(code), "countries/" + code.lower(),
                        " · ".join(unique(organization_name(item["organization"]) for item in records)), len(records))
                       for code, records in groups.items()), key=lambda row: row[0].casefold())
        self.index(edition, "countries", edition.text["nav"]["countries"], "", rows)
        for code, records in groups.items():
            self.listing(edition, "countries/" + code.lower(), edition.country(code), records)

    def archive(self, edition, articles):
        text = edition.text
        years, months = defaultdict(list), defaultdict(list)
        for item in articles:
            year, month = archive_periods(item)
            years[year].append(item)
            if month:
                months[month].append(item)

        def name(year):
            return text["undated"] if year == "undated" else edition.number(year)

        def links(pairs):
            return '<nav class="periods">' + "".join(
                f'<a href="{edition.path(segment)}">{esc(label)} <span>{edition.number(count)}</span></a>' for segment, label, count in pairs) + '</nav>'

        order = sorted(years, key=lambda year: (year != "undated", year), reverse=True)
        title = text["nav"]["archive"]
        ranked = sorted(articles, key=lambda item: item.get("source_date") or "", reverse=True)
        body = (f'<div class="wrap"><header class="page-head"><h1>{esc(title)}</h1><p class="lead">{esc(text["archive_intro"])}</p></header>'
                + links((f"archive/{year}", name(year), len(years[year])) for year in order)
                + edition.search(articles) + edition.entries(ranked, heading="h2", searchable=True) + '</div>')
        self.write(edition, "archive", title, text["archive_intro"], body, searchable=True)
        for year, records in years.items():
            periods = [(f"archive/{year}/{month}", edition.month(month), len(months[month]))
                       for month in sorted(months, reverse=True) if month[:4] == year]
            self.listing(edition, f"archive/{year}", f"{title} {name(year)}", records, heading=esc(name(year)),
                         before=links(periods) if periods else "")
        for month, records in months.items():
            self.listing(edition, f"archive/{month[:4]}/{month}", edition.month(month), records)

    def daily(self, edition, articles):
        text = edition.text
        field = "published_at" if self.release else "discovered_at"
        issues = defaultdict(list)
        for item in articles:
            if item.get(field):
                issues[item[field]].append(item)
        days = sorted(issues, reverse=True)
        title = text["nav"]["daily"]
        sections = "".join(f'<section class="issue"><h2 class="section-title"><a href="{edition.path("daily/" + day)}">{edition.time(day)}</a></h2>'
                           f'{edition.entries(issues[day])}</section>' for day in days[:DAILY_ISSUES])
        older = "".join(f'<li><a href="{edition.path("daily/" + day)}">{edition.time(day)}</a></li>' for day in days[DAILY_ISSUES:])
        body = (f'<div class="wrap"><header class="page-head"><h1>{esc(title)}</h1></header>{sections}'
                f'{f"<ul class=\"issue-dates\">{older}</ul>" if older else ""}</div>')
        self.write(edition, "daily", title, f'{title}. {text["home_description"]}', body)
        for day, records in issues.items():
            self.listing(edition, f"daily/{day}", f'{text["issue"]} {edition.date(day)}', records,
                         heading=f'{esc(text["issue"])} {edition.time(day)}')

    def facts(self, edition, item):
        text, labels = edition.text, edition.labels
        rows = [(text["organization"], edition.maker_link(item)), (text["country"], esc(edition.country(item["country"])))]
        for index, field in enumerate(("published_at", "source_date", "event_date"), start=17):
            if item.get(field):
                rows.append((labels[index], edition.time(item[field], ' itemprop="datePublished"' if field == "published_at" else "")))
        for field, label in edition.date_extras.items():
            if item.get(field):
                rows.append((label, edition.time(item[field])))
        if item.get("model"):
            rows.append((labels[21], f'<bdi>{esc(item["model"])}</bdi>'))
        if item.get("patent"):
            rows.append((text["types"]["patent"], f'<bdi>{esc(item["patent"])}</bdi>'))
        return "".join(f'<div><dt>{esc(label)}</dt><dd>{value}</dd></div>' for label, value in rows)

    def article(self, edition, item, articles):
        text, labels, prose = edition.text, edition.labels, edition.prose(item)
        sources = edition.source_labels(item)
        segment = "articles/" + item["slug"]
        videos = self.videos.get(item["slug"], {}).get("videos", [])
        direct = "".join(f'<li><bdi>{external(source["url"], sources[index])}</bdi></li>' for index, source in primary_sources(item)[:2])
        related_visual = self.catalogue["articles"].get(item["slug"], {}).get("related_visual_url")
        if related_visual:
            direct += f'<li>{external(related_visual, labels[23])}</li>'
        figures = []
        for index, (image, caption) in enumerate(zip(images_for(item), edition.captions(item), strict=True)):
            rights = f' {external(image["rights_url"], text["rights"])}' if image.get("rights_url") else ""
            figures.append(f'<figure class="evidence-image"><a href="/{esc(image["path"])}">{edition.picture(image, caption, "full", eager=not index)}</a>'
                           f'<figcaption>{esc(caption)} <span><bdi>{external(image["source_url"], image["credit"])}</bdi>{rights}</span></figcaption></figure>')
        figure = figures[0] if figures else f'<p class="image-note">{esc(labels[8])}</p>'
        # The story runs as text. Only the parts readers look up get a heading.
        headings = dict(zip(edition.keys[2:9], labels))
        sections = "".join(
            f'<section class="chapter">{f"<h2>{esc(headings[parts[0]])}</h2>" if titled else ""}'
            + "".join(f"<p>{esc(prose[part])}</p>" for part in parts) + "</section>"
            for titled, parts in ((False, ("principle", "novelty", "advantages")), (True, ("specifications",)),
                                  (True, ("limitations",)), (True, ("assessment", "applications"))))
        pending = f". {esc(text['ai'])} {esc(text['awaiting'])}" if item["slug"] in self.awaiting else ""
        maturity = prose["maturity"]
        if item.get("historical_archive"):
            maturity = f"{ARCHIVE_LABELS[edition.code]}. {maturity}"
        about = edition.path("editorial")
        source_list = "".join(f'<li><bdi>{external(source["url"], label)}</bdi></li>' for source, label in zip(item["sources"], sources, strict=True))
        others = sorted((other for other in articles if other is not item),
                        key=lambda other: (other["category"] == item["category"],
                                           organization_name(other["organization"]) == organization_name(item["organization"]),
                                           other.get("published_at") or ""), reverse=True)[:4]
        related = "".join(f'<li>{edition.article_link(other, esc(edition.prose(other)["title"]))}'
                          f'<span>{esc(text["topics"][other["category"]])}</span></li>' for other in others)
        available = [code for code in PUBLIC_EDITIONS if code in FULL_EDITIONS
                     or code in self.catalogue["articles"].get(item["slug"], {}).get("versions", {})]
        body = f"""<div class="wrap"><article class="story" itemscope itemtype="https://schema.org/Article">
<header class="story-head"><p class="entry-kind">{edition.topic_link(item)} <span>{esc(text["types"][item["type"]])}</span></p>
<h1 itemprop="headline">{esc(prose["title"])}</h1>
<p class="lead" itemprop="description">{esc(prose["summary"])}</p>
<aside class="source-highlight"><h2>{esc(text["sources"])}</h2><ul>{direct}<li><a href="#original-sources">{esc(text["all"])} ({edition.number(len(item["sources"]))})</a></li></ul></aside></header>
{figure}
<div class="story-body"><aside class="data-sheet"><dl class="facts">{self.facts(edition, item)}</dl></aside>
<div class="story-text"><p class="maturity"><strong>{esc(text["status"])}</strong> {esc(maturity)}</p>
<div itemprop="articleBody">{sections}</div>{"".join(figures[1:])}{render_videos(videos, edition.code)}
<section class="sources" id="original-sources"><h2>{esc(text["sources"])}</h2><ul>{source_list}</ul></section>
<p class="byline">{esc(text["credit"])}: <span itemprop="author" itemscope itemtype="https://schema.org/Person"><a itemprop="url" href="{about}"><bdi itemprop="name">{CURATOR}</bdi></a></span>{pending}</p></div></div>
</article>
<section class="related" aria-labelledby="related"><h2 class="section-title" id="related">{esc(text["more"])}</h2><ul>{related}</ul></section></div>"""
        self.write(edition, segment, prose["title"], prose["summary"], body, article=item, available=available,
                   policy=article_policy(videos), video=any(video["mode"] == "embed" for video in videos))

    def editorial(self, edition, articles):
        column = FULL_EDITIONS.index(edition.code)
        # The approved legal pages keep their addresses and are copied without changes.
        for route in LEGAL_ROUTES:
            target = legal_path(self.path, route)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(legal_path(ROOT, route), target)
        title = f"{SITE_PAGES['editorial'][column]}: {CURATOR}"
        self.write(edition, "editorial", title, title, f'<div class="wrap">{self.profiles[edition.code]}</div>')
        self.listing(edition, "sources", SITE_PAGES["sources"][column], articles, intro=SOURCES_INTRO[column])
        title, text = SITE_PAGES["corrections"][column], CORRECTIONS[column]
        body = (f'<div class="wrap"><article class="article"><h1>{title}</h1><p>{text}</p>'
                f'<p><a href="/en/impressum/">{SITE_PAGES["impressum"][column]}</a></p></article></div>')
        self.write(edition, "corrections", title, text, body)

    def art(self, edition):
        """Art engineering: the editor's own works, with his photographs."""
        data = read_json(ROOT, "content/art_engineering.json")
        works = data["works"]

        def picture(image, *, eager=False):
            return edition.picture(image, image["alt"], "full", eager=eager)

        cards = "".join(
            f'<article class="work"><a class="work-image" href="{edition.path("art-engineering/" + work["slug"])}" tabindex="-1">'
            f'{picture(work["images"][0])}</a><p class="entry-kind"><span>{esc(work["kind"])}</span></p>'
            f'<h2><a href="{edition.path("art-engineering/" + work["slug"])}">{esc(work["title"])}</a></h2>'
            f'<p class="entry-summary">{esc(work["tagline"])}</p></article>' for work in works)
        body = (f'<div class="wrap"><header class="page-head"><h1>{esc(data["title"])}</h1><p class="lead">{esc(data["intro"])}</p></header>'
                f'<div class="works">{cards}</div></div>')
        self.write(edition, "art-engineering", data["title"], data["intro"], body)
        for work in works:
            first, *rest = work["images"]
            chapters = "".join(f'<section class="chapter"><h2>{esc(chapter["heading"])}</h2>'
                               + "".join(f"<p>{esc(text)}</p>" for text in chapter["paragraphs"]) + "</section>"
                               for chapter in work["chapters"])
            build = work["build"]
            chapters += (f'<section class="chapter"><h2>Build your own</h2><p>{esc(build["text"])} '
                         f'{external(build["url"], build["label"])}</p></section>')
            facts = "".join(f"<div><dt>{esc(name)}</dt><dd>{esc(value)}</dd></div>" for name, value in work["facts"])
            gallery = "".join(f'<figure><a href="/{esc(image["path"])}">{picture(image)}</a></figure>' for image in rest)
            body = f"""<div class="wrap"><article class="story artwork">
<header class="story-head"><p class="entry-kind"><a href="{edition.path("art-engineering")}">{esc(data["title"])}</a> <span>{esc(work["kind"])}</span></p>
<h1>{esc(work["title"])}</h1>
<p class="lead">{esc(work["tagline"])}</p></header>
<figure class="evidence-image"><a href="/{esc(first["path"])}">{picture(first, eager=True)}</a><figcaption>{esc(work["credit"])}</figcaption></figure>
<div class="story-body"><aside class="data-sheet"><dl class="facts">{facts}</dl></aside>
<div class="story-text"><p class="maturity">{esc(work["lead"])}</p>{chapters}
{f'<div class="gallery">{gallery}</div>' if gallery else ""}
<p class="byline">{esc(work["credit"])}. <a href="{edition.path("art-engineering")}">All works</a></p></div></div>
</article></div>"""
            self.write(edition, "art-engineering/" + work["slug"], work["title"], work["lead"], body)

    # Site files ---------------------------------------------------------

    def feed(self, edition):
        rss = ET.Element("rss", version="2.0")
        channel = ET.SubElement(rss, "channel")
        ET.SubElement(channel, "title").text = "musterteil.de"
        ET.SubElement(channel, "description").text = edition.text["home_description"]
        ET.SubElement(channel, "link").text = DOMAIN + edition.path()
        ET.SubElement(channel, "language").text = edition.code
        for item in self.articles if self.release else []:
            entry = ET.SubElement(channel, "item")
            url = DOMAIN + edition.path("articles/" + item["slug"])
            ET.SubElement(entry, "guid").text = url
            ET.SubElement(entry, "link").text = url
            ET.SubElement(entry, "title").text = edition.prose(item)["title"]
            ET.SubElement(entry, "description").text = edition.prose(item)["summary"]
            published = datetime.combine(date.fromisoformat(item["published_at"]), time.min, timezone.utc)
            ET.SubElement(entry, "pubDate").text = format_datetime(published, usegmt=True)
        ET.ElementTree(rss).write(self.path / edition.path().strip("/") / "feed.xml", encoding="utf-8", xml_declaration=True)

    def missing_page(self, edition):
        """GitHub Pages serves this file for unknown addresses."""
        body = ('<div class="wrap"><header class="page-head"><h1>This page does not exist</h1>'
                '<p class="lead">The address is misspelled or the article has moved. The archive lists every article.</p></header>'
                f'<p class="more"><a class="button" href="{edition.path("archive")}">All articles</a></p></div>')
        html = edition.page("", "Page not found", "This address does not exist on musterteil.de.", body, indexed=False)
        html = re.sub(r'<link rel="(?:canonical|alternate)"[^>]*>\n|<meta (?:property="og:|name="google)[^>]*>\n', "", html)
        (self.path / "404.html").write_text(html, encoding="utf-8")

    def copy_assets(self, previews):
        shutil.copytree(ROOT / "assets/fonts", self.path / "assets/fonts")
        wanted = [f"assets/{name}" for name in ASSETS]
        for item in self.articles:
            for image in images_for(item):
                wanted.append(image["path"])
                wanted += [path for size, path in previews.get(image["path"], {}).items() if size != "sha256"]
        wanted += [image["path"] for work in read_json(ROOT, "content/art_engineering.json")["works"] for image in work["images"]]
        for name in unique(wanted):
            target = self.path / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, target)

    def generate(self):
        previews = load_previews(ROOT)
        self.copy_assets(previews)
        for code, strings in load_interface(ROOT).items():
            edition = Edition(code, strings, self.catalogue, previews, self.release)
            articles = [item for item in self.articles if edition.has(item)]
            self.home(edition, articles)
            self.daily(edition, articles)
            self.classifications(edition, articles)
            self.manufacturers(edition, articles)
            self.countries(edition, articles)
            self.archive(edition, articles)
            for item in articles:
                self.article(edition, item, articles)
            if code in FULL_EDITIONS:
                self.editorial(edition, articles)
                self.feed(edition)
            if code == DEFAULT_EDITION:
                self.art(edition)
                self.missing_page(edition)
        self.redirects()
        self.sitemap()
        robots = f"User-agent: *\nAllow: /\nSitemap: {DOMAIN}/sitemap.xml\n" if self.release else "User-agent: *\nDisallow: /\n"
        (self.path / "robots.txt").write_text(robots, encoding="utf-8")
        (self.path / ".nojekyll").touch()
        shutil.copyfile(ROOT / "CNAME", self.path / "CNAME")
        return len(self.routes) + len(LEGAL_ROUTES)

    def redirects(self):
        """Keep addresses of the former language editions working."""
        for code in EDITIONS:
            if code in {"de", *(set(PUBLIC_EDITIONS) - {DEFAULT_EDITION})}:
                continue
            for route in self.routes:
                former = f"/{code}{route}"
                if former in self.routes or former in LEGAL_ROUTES:
                    continue
                target = self.path / former.strip("/") / "index.html"
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>musterteil.de</title>
<meta http-equiv="refresh" content="0; url={route}"><link rel="canonical" href="{DOMAIN}{route}">
</head><body><p><a href="{route}">This page has moved</a></p></body></html>
''', encoding="utf-8")
        shutil.copyfile(self.path / "feed.xml", self.path / "en/feed.xml")

    def sitemap(self):
        sitemap = ET.Element("urlset", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")
        for route, modified in sorted((route, modified) for route, modified in self.routes.items() if modified is not False):
            location = ET.SubElement(sitemap, "url")
            ET.SubElement(location, "loc").text = DOMAIN + route
            if modified:
                ET.SubElement(location, "lastmod").text = modified
        ET.ElementTree(sitemap).write(self.path / "sitemap.xml", encoding="utf-8", xml_declaration=True)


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
    articles = load_articles(args.catalogue, read_json(ROOT, "content/article_locales.json")["keys"])
    if args.release:
        if args.catalogue.resolve() != (ROOT / "content" / "articles.json").resolve():
            parser.error("The release must use the official article catalogue.")
        from release_gate import validate_articles, validate_release
        try:
            release = validate_release(ROOT)
            articles = validate_articles(release, articles)
        except (OSError, ValueError) as error:
            raise SystemExit(str(error)) from error
    if not articles:
        raise SystemExit("The magazine needs at least one article.")
    articles.sort(key=lambda item: (item.get("published_at") or "", item.get("discovered_at") or "", item.get("source_date") or ""), reverse=True)
    catalogue = load_article_editions(ROOT, articles)
    destination = ROOT / args.output
    if destination.is_symlink() or (destination.exists() and destination.resolve() != destination):
        raise ValueError("Build destination must remain inside this checkout.")
    with tempfile.TemporaryDirectory(prefix=".magazine-build-", dir=ROOT) as temporary:
        staged = Path(temporary) / "edition"
        staged.mkdir()
        pages = Magazine(staged, articles, catalogue, release).generate()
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
    print(f"Built {pages} pages in {len(PUBLIC_EDITIONS)} language ({mode}, {len(articles)} articles) in {destination}")


if __name__ == "__main__":
    main()
