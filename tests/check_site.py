"""Validate the built magazine without sending external network requests."""

import argparse
import json
from functools import lru_cache
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]
DOMAIN = "https://musterteil.de"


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
        self.feed(path.read_text(encoding="utf-8"))

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        assert tag not in {"iframe", "form", "object", "embed", "audio", "video", "base"}, tag
        assert not any(key.startswith("on") or key in {"style", "srcset", "ping", "autoplay"} for key in attrs), attrs
        if tag == "html":
            self.lang = attrs.get("lang")
        if "id" in attrs:
            assert attrs["id"] not in self.anchors, attrs
            self.anchors.add(attrs["id"])
        if tag == "h1":
            self.h1 += 1
        if tag == "script":
            assert attrs == {"src": "/assets/search.js", "defer": None}, attrs
        if tag == "img":
            assert attrs["src"].startswith("/assets/media/") and attrs["alt"], attrs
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
            if parsed.hostname:
                assert parsed.scheme == "https" and "noreferrer" in attrs.get("rel", "").split(), attrs
                self.sources.add(destination)
            else:
                assert not parsed.scheme, attrs
                self.links.append(destination)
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
            assert rel in {"stylesheet", "alternate"} and url.startswith("/") and not url.startswith("//"), attrs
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
    pages = {path: Page(path) for path in root.rglob("*.html")}
    assert pages and root / "index.html" in pages and root / "en" / "index.html" in pages
    for path, page in pages.items():
        original = route(root, path)
        de = "/" + original.removeprefix("/en/") if original.startswith("/en/") else original
        en = "/en" + de
        assert page.lang == ("en" if original == en else "de"), path
        assert page.h1 == 1 and "main" in page.anchors, path
        assert page.canonical == DOMAIN + original, path
        assert page.alternates == {lang: DOMAIN + target for lang, target in (("de", de), ("en", en), ("x-default", de))}, path
        assert all(root / target.strip("/") / "index.html" in pages for target in (de, en)), path
        assert page.robots == ("index,follow" if release else "noindex,nofollow"), path
        assert page.referrer == "no-referrer" and page.policy, path
        for directive in ("default-src 'none'", "connect-src 'none'", "script-src 'self'", "frame-src 'none'", "form-action 'none'"):
            assert directive in page.policy.split("; "), (path, directive)
        for url in page.links:
            target, exists, fragment = internal_target(root, path, url)
            assert target.is_relative_to(root) and exists, (path, url)
            if fragment and target in pages:
                assert fragment in pages[target].anchors, (path, url)
    catalogue = json.loads((ROOT / "content" / "articles.json").read_text(encoding="utf-8"))
    substantive = catalogue if not release else [entry for entry in catalogue if (root / "articles" / entry["slug"] / "index.html").exists()]
    assert substantive, "The magazine needs verified catalogue articles."
    for entry in substantive:
        paths = [root / prefix / "articles" / entry["slug"] / "index.html" for prefix in ("", "en")]
        for path in paths:
            article = pages[path]
            assert {source["url"] for source in entry["sources"]}.issubset(article.sources), path
            for image in ([entry["image"]] if entry.get("image") else []) + entry.get("figures", []):
                assert "/" + image["path"] in article.images and image["source_url"] in article.sources, path
                assert not image.get("rights_url") or image["rights_url"] in article.sources, path
            if release:
                assert article.date_published == entry["published_at"] and article.date_published, path
    sitemap = ET.parse(root / "sitemap.xml")
    assert {node.text for node in sitemap.findall(".//{*}loc")} == {page.canonical for page in pages.values()}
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
    print(f"Validated {pages} bilingual pages and {articles} catalogue articles, including crawl rules, evidence links and local resources.")


if __name__ == "__main__":
    main()
