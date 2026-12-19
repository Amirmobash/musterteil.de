"""Validate the built magazine without sending external network requests."""

import argparse
import json
import re
import sys
from functools import lru_cache
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]
DOMAIN = "https://musterteil.de"
sys.path.insert(0, str(ROOT / "scripts"))
from localized_editions import EDITIONS, RTL, SECTIONS as DIRECTORY_SECTIONS, edition_path
from catalogue import ORGANIZATION_ALIASES, load_article_editions, load_previews, slugify
from article_videos import article_policy, load_video_reviews, player_url
from release_gate import LEGAL_ROUTES, legal_hash, legal_path


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__(convert_charrefs=True)
        self.lang = None
        self.links = []
        self.images = set()
        self.sources = set()
        self.anchors = set()
        self.alternates = {}
        self.canonical = None
        self.robots = None
        self.policy = None
        self.referrer = None
        self.h1 = 0
        self.date_published = None
        self.html = path.read_text(encoding="utf-8")
        self.direction = None
        self.footer = False
        self.footer_links = set()
        self.mail_links = set()
        self.video_players = []
        self.scripts = []
        self.feed(self.html)

    def handle_endtag(self, tag):
        if tag == "footer":
            self.footer = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        assert tag not in {"iframe", "form", "object", "embed", "audio", "video", "base"}, tag
        assert not any(key.startswith("on") or key in {"style", "srcset", "ping", "autoplay"} for key in attrs), attrs
        if tag == "html":
            self.lang = attrs.get("lang")
            self.direction = attrs.get("dir")
        if tag == "footer":
            self.footer = True
        if "id" in attrs:
            assert attrs["id"] not in self.anchors, attrs
            self.anchors.add(attrs["id"])
        if tag == "h1":
            self.h1 += 1
        if tag == "script":
            assert attrs.get("src") in {"/assets/search.js", "/assets/article-video.js"} and set(attrs) == {"src", "defer"}, attrs
            self.scripts.append(attrs["src"])
        if "data-player" in attrs:
            assert tag == "button" and "hidden" in attrs and attrs.get("aria-expanded") == "false", attrs
            self.video_players.append(attrs["data-player"])
        if tag == "img":
            assert attrs["src"].startswith("/assets/media/") and attrs["alt"], attrs
            assert int(attrs["width"]) > 0 and int(attrs["height"]) > 0, attrs
            self.images.add(attrs["src"])
        if tag == "time" and attrs.get("itemprop") == "datePublished":
            self.date_published = attrs["datetime"]
        if tag == "meta":
            self.check_meta(attrs)
        if tag == "link":
            self.check_link(attrs)
        if tag == "a":
            destination = attrs["href"]
            parsed = urlsplit(destination)
            if parsed.scheme == "mailto":
                self.mail_links.add(parsed.path)
            elif parsed.hostname:
                assert parsed.scheme == "https" and "noreferrer" in attrs.get("rel", "").split(), attrs
                self.sources.add(destination)
            else:
                assert not parsed.scheme, attrs
                self.links.append(destination)
                if self.footer:
                    self.footer_links.add(destination)
        if "src" in attrs:
            assert not urlsplit(attrs["src"]).netloc and not urlsplit(attrs["src"]).scheme, attrs
            self.links.append(attrs["src"])

    def check_meta(self, attrs):
        if attrs.get("name") == "robots":
            self.robots = attrs["content"]
        if attrs.get("http-equiv") == "Content-Security-Policy":
            self.policy = attrs["content"]
        if attrs.get("name") == "referrer":
            self.referrer = attrs["content"]

    def check_link(self, attrs):
        rel = attrs.get("rel")
        url = attrs["href"]
        if rel == "canonical":
            self.canonical = url
        elif rel == "alternate" and attrs.get("hreflang"):
            self.alternates[attrs["hreflang"]] = url
        else:
            assert rel in {"stylesheet", "alternate", "icon", "apple-touch-icon", "preload"} and url.startswith("/") and not url.startswith("//"), attrs
            self.links.append(url)


def route(root, path):
    relative = path.relative_to(root).parent.as_posix()
    return "/" if relative == "." else f"/{relative}/"


@lru_cache(maxsize=4096)
def index_target(target):
    if target.is_dir():
        target = target / "index.html"
    target = target.resolve()
    return target, target.is_file()


def internal_target(root, page, url):
    parts = urlsplit(url)
    if not parts.path:
        target = page
    elif parts.path.startswith("/"):
        target = root / parts.path.lstrip("/")
    else:
        target = page.parent / parts.path
    return *index_target(target), parts.fragment


def verify(root, release):
    missing = Page(root / "404.html")
    assert missing.h1 == 1 and missing.robots.startswith("noindex") and not missing.canonical
    assert all(internal_target(root, root / "404.html", url)[1] for url in missing.links)
    pages = {path: Page(path) for path in root.rglob("*.html") if path != root / "404.html"}
    assert pages and root / "index.html" in pages and root / "en" / "index.html" in pages
    legal_pages = {route: pages[legal_path(root, route)] for route in LEGAL_ROUTES}
    protected = set().union(*(p.mail_links for p in legal_pages.values()))
    for page in legal_pages.values():
        for raw in re.findall(r"<address[^>]*>(.*?)</address>", page.html, re.S | re.I):
            for line in re.split(r"<br\s*/?>|\n", raw, flags=re.I):
                text = unescape(re.sub(r"<[^>]*>", "", line)).strip()
                if len(text) > 5 and any(char.isdigit() for char in text):
                    protected.add(text)
    home_alternates = {lang: DOMAIN + edition_path(lang) for lang in EDITIONS}
    home_alternates["x-default"] = DOMAIN + "/"
    catalogue = json.loads((ROOT / "content" / "articles.json").read_text(encoding="utf-8"))
    reviews = load_video_reviews(ROOT)
    localized = load_article_editions(ROOT, catalogue)["articles"]
    previews = load_previews(ROOT)
    aliases = {f"manufacturers/{slugify(alias)}" for alias in ORGANIZATION_ALIASES}
    for entry in ("research/languages.json", "research/locale_editions.json", "content/articles.json", "publication.json"):
        text = (ROOT / entry).read_text(encoding="utf-8")
        assert not any(token.casefold() in text.casefold() for token in protected), entry
    for path, page in pages.items():
        original = route(root, path)
        assert page.h1 == 1 and "main" in page.anchors, path
        assert page.canonical == DOMAIN + original, path
        if DOMAIN + original in home_alternates.values():
            assert page.lang in EDITIONS and original == edition_path(page.lang), path
            assert page.alternates == home_alternates, path
            if page.lang in RTL:
                assert page.direction == "rtl", path
        elif re.fullmatch(r"/(?:[^/]+/)?articles/[^/]+/", original):
            slug = original.rstrip("/").split("/")[-1]
            segment = "articles/" + slug
            assert page.lang in EDITIONS and original == edition_path(page.lang, segment), path
            expected = {code: DOMAIN + edition_path(code, segment) for code in EDITIONS if root / edition_path(code, segment).strip("/") / "index.html" in pages}
            expected["x-default"] = DOMAIN + edition_path("de", segment)
            assert page.alternates == expected, path
            if page.lang in RTL:
                assert page.direction == "rtl", path
        elif original.removeprefix(edition_path(page.lang)).strip("/").split("/")[0] in DIRECTORY_SECTIONS:
            segment = original.removeprefix(edition_path(page.lang)).strip("/")
            assert page.lang in EDITIONS and original == edition_path(page.lang, segment), path
            expected = {code: DOMAIN + edition_path(code, segment) for code in EDITIONS}
            expected["x-default"] = expected["de"]
            assert page.alternates == expected, path
            assert all(root / edition_path(code, segment).strip("/") / "index.html" in pages for code in EDITIONS), path
            if page.lang in RTL:
                assert page.direction == "rtl", path
        else:
            de = "/" + original.removeprefix("/en/") if original.startswith("/en/") else original
            en = "/en" + de
            assert page.lang == ("en" if original == en else "de"), path
            assert page.alternates == {lang: DOMAIN + target for lang, target in (("de", de), ("en", en), ("x-default", de))}, path
            assert all(root / target.strip("/") / "index.html" in pages for target in (de, en)), path
        is_legal = original in LEGAL_ROUTES
        if is_legal:
            assert page.robots == "noindex,follow" and page.mail_links, path
            assert legal_hash(path) == legal_hash(legal_path(ROOT, original)), path
        else:
            assert not page.mail_links and not any(token.casefold() in page.html.casefold() for token in protected), path
            # Alias and empty directory pages stay reachable but are kept out of search engines.
            segment = original.removeprefix(edition_path(page.lang)).strip("/")
            thin = segment in aliases or (segment.split("/")[0] in {"topics", "type"} and "/" in segment and 'class="entries"' not in page.html)
            expected_robots = "noindex,follow" if thin else "index,follow"
            assert page.robots == (expected_robots if release else "noindex,nofollow"), path
            required = {"/en/impressum/", "/en/privacy/"} if page.lang == "en" else {"/impressum/", "/privacy/"}
            assert required <= page.footer_links, path
        assert page.referrer == "no-referrer" and page.policy, path
        for directive in ("default-src 'none'", "connect-src 'none'", "form-action 'none'"):
            assert directive in page.policy.split("; "), (path, directive)
        article_match = re.fullmatch(r"/(?:[^/]+/)?articles/([^/]+)/", original)
        videos = reviews.get(article_match[1], {}).get("videos", []) if article_match else []
        if article_match and article_match[1] in reviews:
            expected_players = [player_url(video, page.lang) for video in videos if video["mode"] == "embed"]
            assert page.policy == article_policy(videos) and page.video_players == expected_players, path
            assert {video["source_url"] for video in videos} <= page.sources, path
            assert ("/assets/article-video.js" in page.scripts) == bool(expected_players), path
        else:
            assert "frame-src 'none'" in page.policy.split("; ") and not page.video_players, path
            assert "/assets/article-video.js" not in page.scripts, path
        assert {"script-src 'self'", "script-src 'none'"} & set(page.policy.split("; ")), path
        for url in page.links:
            target, exists, fragment = internal_target(root, path, url)
            assert target.is_relative_to(root) and exists, (path, url)
            if fragment and target in pages:
                assert fragment in pages[target].anchors, (path, url)
    substantive = catalogue if not release else [entry for entry in catalogue if (root / "articles" / entry["slug"] / "index.html").exists()]
    assert substantive, "The magazine needs verified catalogue articles."
    for entry in substantive:
        slug = entry["slug"]
        codes = ("de", "en", *localized.get(slug, {}).get("versions", {}))
        paths = [root / edition_path(code, "articles/" + slug).strip("/") / "index.html" for code in codes]
        for path in paths:
            assert path in pages, path
            assert "source-highlight" in pages[path].html and "article-languages" in pages[path].html, path
            panel = re.search(r'<aside class="source-highlight">(.*?)</aside>', pages[path].html, flags=re.S)
            primary = {source["url"] for source in entry["sources"]
                       if source["kind"] not in {"linkedin", "secondary", "image", "drawing", "video"}}
            assert panel and any(url in unescape(panel[1]) for url in primary), path
            assert pages[path].html.index('class="source-highlight"') < pages[path].html.index('itemprop="articleBody"'), path
        for path in paths:
            article = pages[path]
            assert {source["url"] for source in entry["sources"]}.issubset(article.sources), path
            for image in ([entry["image"]] if entry.get("image") else []) + entry.get("figures", []):
                shown = previews.get(image["path"], {}).get("full", image["path"])
                assert "/" + shown in article.images and "/" + image["path"] in article.links, path
                assert image["source_url"] in article.sources, path
                assert not image.get("rights_url") or image["rights_url"] in article.sources, path
            if release:
                assert article.date_published == entry["published_at"] and article.date_published, path
    sitemap = ET.parse(root / "sitemap.xml")
    assert {node.text for node in sitemap.findall(".//{*}loc")} == {page.canonical for path, page in pages.items()
                                                                   if route(root, path) not in LEGAL_ROUTES
                                                                   and page.robots != "noindex,follow"}
    robots = (root / "robots.txt").read_text(encoding="utf-8")
    assert ("Sitemap: " + DOMAIN in robots) if release else ("Disallow: /" in robots)
    for prefix in ("", "en"):
        feed = ET.parse(root / prefix / "feed.xml")
        links = {node.text for node in feed.findall("./channel/item/link")}
        expected = {DOMAIN + ("/en" if prefix else "") + f'/articles/{entry["slug"]}/' for entry in substantive} if release else set()
        assert links == expected, prefix
    for route_name in ("daily", "topics", "manufacturers", "countries", "archive", "type", "editorial", "impressum", "privacy", "corrections", "sources"):
        for prefix in ("", "en"):
            assert (root / prefix / route_name / "index.html") in pages, route_name
    return len(pages), len(substantive)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", nargs="?", type=Path, default=ROOT / "dist")
    parser.add_argument("--release", action="store_true")
    args = parser.parse_args()
    pages, articles = verify(args.root.resolve(), args.release)
    print(f"Validated {pages} pages, {len(EDITIONS)} language editions and {articles} catalogue articles, including legal isolation and crawl rules.")


if __name__ == "__main__":
    main()
