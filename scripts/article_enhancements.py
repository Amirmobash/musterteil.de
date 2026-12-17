"""Render source-first full articles from approved catalogue and localized records."""
import json
import re
from html import escape
from urllib.parse import urlsplit
from localized_editions import EDITIONS, RTL, edition_path as route
from localized_directories import SECTIONS as DIRECTORY_SECTIONS
from article_videos import article_policy, load_video_reviews, render_videos
from release_gate import article_hash

DOMAIN = "https://musterteil.de"
RIGHTS_LABELS = {
    "de": "Nutzungsrechte", "en": "Reuse rights", "zh-Hans": "使用许可", "ja": "利用条件",
    "ko": "이용 조건", "fr": "Droits de réutilisation", "it": "Diritti di riutilizzo",
    "es": "Derechos de reutilización", "ru": "Условия использования", "pt": "Direitos de reutilização",
    "tr": "Yeniden kullanım hakları", "fa": "مجوز استفادهٔ مجدد",
}
ARCHIVE_LABELS = {"de": "Historischer Archivbeitrag", "en": "Retrospective archive article", "zh-Hans": "档案回顾", "ja": "アーカイブ回顧記事", "ko": "아카이브 회고 기사", "fr": "Article rétrospectif", "it": "Articolo retrospettivo", "es": "Artículo retrospectivo", "ru": "Ретроспективная статья", "pt": "Artigo retrospetivo", "tr": "Arşiv retrospektifi", "fa": "مقالهٔ مروری آرشیو"}
PRIORITY_LABELS = {"de": "Redaktionelle F&E-Priorität", "en": "Editorial R&D priority", "zh-Hans": "编辑部研发优先级", "ja": "編集部の研究開発優先度", "ko": "편집부 연구개발 우선순위", "fr": "Priorité de R&D selon la rédaction", "it": "Priorità di R&S secondo la redazione", "es": "Prioridad editorial de I+D", "ru": "Редакционный приоритет НИОКР", "pt": "Prioridade editorial de I&D", "tr": "Editoryal Ar-Ge önceliği", "fa": "اولویت تحقیق و توسعه از دید تحریریه"}


def load_article_editions(root, articles):
    data = json.loads((root / "content/article_locales.json").read_text(encoding="utf-8"))
    translations = data["articles"]
    for path in sorted((root / "content/article_locales.d").glob("*.json")):
        additions = json.loads(path.read_text(encoding="utf-8"))
        if translations.keys() & additions.keys():
            raise ValueError(f"Duplicate article locale record in {path.name}")
        translations.update(additions)
    if data["names"] != EDITIONS or set(data["ui"]) != set(EDITIONS):
        raise ValueError("Article UI and language editions disagree")
    for article in articles:
        slug = article["slug"]
        if slug not in translations:
            continue
        entry = translations[slug]
        if entry["source_sha256"] != article_hash(article):
            raise ValueError(f"Translation source changed: {slug}")
        media_count = bool(article.get("image")) + len(article.get("figures", []))
        for code, text in entry["versions"].items():
            if code not in EDITIONS or code in {"de", "en"}:
                raise ValueError(f"Unknown translated edition: {slug}/{code}")
            if any(not isinstance(text.get(key), str) or not text[key].strip() for key in data["keys"]):
                raise ValueError(f"Incomplete article translation: {slug}/{code}")
            alts = entry.get("image_alt", {}).get(code, [])
            if len(alts) != media_count or any(not isinstance(alt, str) or not alt.strip() for alt in alts):
                raise ValueError(f"Missing localized image caption: {slug}/{code}")
            labels = entry.get("source_labels", {}).get(code, [])
            if len(labels) != len(article["sources"]) or any(not isinstance(label, str) or not label.strip() for label in labels):
                raise ValueError(f"Missing localized source labels: {slug}/{code}")
    return data


def esc(value):
    return escape(str(value), quote=True)

def ext(url, label):
    p = urlsplit(url)
    if p.scheme != "https" or not p.hostname or p.username is not None:
        raise ValueError("Invalid source URL")
    return f'<a href="{esc(url)}" rel="noopener noreferrer" referrerpolicy="no-referrer">{esc(label)}</a>'

def render(template, data, item, lang, langs, release, directory_locales, edition_locales, videos):
    ui, keys, names = data["ui"][lang], data["keys"], data["names"]
    entry = data["articles"].get(item["slug"], {})
    fallback = lang not in {"de", "en"}
    base = "de" if lang == "de" else "en"
    prose = entry["versions"][lang] if fallback else item[lang]
    if not all(isinstance(prose.get(k), str) and prose[k].strip() for k in keys):
        raise ValueError("Incomplete article translation")
    segment = "articles/" + item["slug"]
    here, other = route(lang, segment), "en" if lang == "de" else "de"
    labels = entry["source_labels"][lang] if fallback else [source[lang] for source in item["sources"]]
    switches = []
    for code, name in names.items():
        current = ' aria-current="page"' if code == lang else ""
        direction = ' dir="rtl"' if code in RTL else ' dir="ltr"'
        switches.append(f'<a href="{route(code, segment)}" lang="{code}" hreflang="{code}"{direction}{current}>{esc(name)}</a>' if code in langs else f'<span lang="{code}"{direction} aria-disabled="true">{esc(name)}</span>')
    note = f'<p class="translation-note">{esc(ui[10])}</p>' if len(langs)<len(names) else ""
    nav = f'<nav class="article-languages" aria-label="{esc(ui[9])}">{"".join(switches)}</nav>{note}'
    alts = "\n".join(f'<link rel="alternate" hreflang="{code}" href="{DOMAIN}{route(code, segment)}">' for code in langs) + f'\n<link rel="alternate" hreflang="x-default" href="{DOMAIN}{route("de", segment)}">'
    prim = [(s,i) for i,s in enumerate(item["sources"]) if s["kind"] not in {"linkedin","secondary","image","drawing","video"}][:2]
    first = "".join(f'<bdi>{ext(s["url"], labels[i])}</bdi>' for s,i in prim)
    image_note = f'<p class="image-note">{esc(ui[8])}</p>' if not item.get("image") else ""
    related = f'<p>{ext(entry["related_visual_url"],ui[23])}</p>' if entry.get("related_visual_url") else ""
    panel = f'<aside class="source-highlight"><h2>{esc(ui[7])}</h2><div class="source-actions">{first}</div>{image_note}{related}<p class="source-more"><a href="#original-sources">{esc(ui[7])} ↓</a></p></aside>'
    facts = ""
    for i,k in enumerate(("published_at","source_date","event_date","discovered_at")):
        if item.get(k):
            prop = ' itemprop="datePublished"' if k=="published_at" else ""
            facts += f'<div><dt>{esc(ui[17+i])}</dt><dd><time datetime="{esc(item[k])}"{prop}>{esc(item[k])}</time></dd></div>'
    for k,h in data["date_extras"].get(lang,{}).items():
        if k in item:
            value = f'<time datetime="{esc(item[k])}">{esc(item[k])}</time>' if item.get(k) else esc(ui[22])
            facts += f'<div><dt>{esc(h)}</dt><dd>{value}</dd></div>'
    if item.get("model"):
        facts += f'<div><dt>{esc(ui[21])}</dt><dd><bdi>{esc(item["model"])}</bdi></dd></div>'
    if item.get("patent"):
        facts += f'<div><dt>Patent</dt><dd>{esc(item["patent"])}</dd></div>'
    if "rd_priority" in item:
        facts += f'<div><dt>{esc(PRIORITY_LABELS[lang])}</dt><dd><bdi>{item["rd_priority"]}/100</bdi></dd></div>'
    media = ([item["image"]] if item.get("image") else []) + item.get("figures",[])
    images = ""
    for i,im in enumerate(media):
        alt = im.get(lang) if not fallback else entry.get("image_alt",{}).get(lang,[])[i]
        if not alt:
            raise ValueError("Missing localized image caption")
        load = ' loading="lazy"' if i else ""
        rights = " · " + ext(im["rights_url"], RIGHTS_LABELS[lang]) if im.get("rights_url") else ""
        images += f'<figure class="evidence-image"><img src="/{esc(im["path"])}" alt="{esc(alt)}"{load}><figcaption>{esc(alt)} · <bdi>{ext(im["source_url"],im["credit"])}</bdi>{rights}</figcaption></figure>'
    sections = "".join(f'<section><h2>{esc(ui[i])}</h2><p>{esc(prose[k])}</p></section>' for i,k in enumerate(keys[2:9]))
    social = f'<meta property="article:published_time" content="{esc(item["published_at"])}">' if release else ""
    if release and item.get("image"):
        social += f'\n<meta property="og:image" content="{DOMAIN}/{esc(item["image"]["path"])}">'
    native_navigation = directory_locales[lang]["ui"] if fallback else None
    navigation = ([(section, native_navigation[section]) for section in DIRECTORY_SECTIONS]
                  if native_navigation else data["header_nav"][base])
    links = "".join(f'<a href="{route(lang, segment)}">{esc(label)}</a>' for segment, label in navigation)
    nav_label = native_navigation["main_nav"] if native_navigation else (
        "Hauptnavigation" if lang == "de" else "Main navigation")
    skip = edition_locales[lang]["skip"] if fallback else (
        "Zum Inhalt springen" if lang == "de" else "Skip to content")
    suffix = " (EN)" if fallback else ""
    legal_base = "de" if fallback else base
    legal_suffix = " (DE)" if fallback else ""
    vals = {"LANG":lang,"DIR":"rtl" if lang in RTL else "ltr","ROBOTS":"index,follow" if release else "noindex,nofollow","TITLE":esc(prose["title"]),"SUMMARY":esc(prose["summary"]),"ROUTE":here,"ALTERNATES":alts,"SOCIAL":social,"HOME":route(lang),"OTHER":route(other,segment),"OTHER_LANG":other,"OTHER_NAME":other.upper(),"HOME_LABEL":esc(ui[14]),"HEADER_NAV":links,"NAV_LABEL":esc(nav_label),"SKIP":esc(skip),"ABOUT_ROUTE":route(base,"editorial"),"ABOUT":esc(ui[11])+suffix,"LANG_NAV":nav,"MATURITY":esc(prose["maturity"]),"ORG":esc(item["organization"]),"CREDIT":esc(ui[12]),"AI":esc(ui[13]),"PANEL":panel,"FACTS":facts,"IMAGES":images,"SECTIONS":sections,"SOURCE_TITLE":esc(ui[7]),"SOURCES":"".join(f'<li><bdi>{ext(s["url"],label)}</bdi></li>' for s,label in zip(item["sources"],labels,strict=True)),"LEGAL_ROUTE":route(legal_base,"impressum"),"PRIVACY_ROUTE":route(legal_base,"privacy"),"LEGAL":esc(ui[15])+legal_suffix,"PRIVACY":esc(ui[16])+legal_suffix}
    vals.update(POLICY=esc(article_policy(videos)), VIDEOS=render_videos(videos, lang),
                VIDEO_SCRIPT='<script src="/assets/article-video.js" defer></script>'
                if any(video["mode"] == "embed" for video in videos) else "")
    if item.get("historical_archive"):
        vals["MATURITY"] = esc(ARCHIVE_LABELS[lang]) + " · " + vals["MATURITY"]
    return re.sub(r'\[\[([A-Z_]+)\]\]',lambda m:vals[m.group(1)],template)

def enhance_articles(root, destination, articles, release, data, directory_locales):
    template = (root / "templates/article.html").read_text(encoding="utf-8")
    edition_locales = json.loads((root / "research/locale_editions.json").read_text(encoding="utf-8"))
    video_reviews = load_video_reviews(root)
    new_routes = set()
    for item in articles:
        if not item.get("sources"):
            continue
        slug = item["slug"]
        entry = data["articles"].get(slug)
        videos = video_reviews.get(slug, {}).get("videos", [])
        versions = entry["versions"] if entry else {}
        langs = [l for l in data["names"] if l in {"de","en"} or l in versions]
        for lang in langs:
            here = route(lang,"articles/"+slug)
            target = destination / here.strip("/") / "index.html"
            target.parent.mkdir(parents=True,exist_ok=True)
            target.write_text(render(template, data, item, lang, langs, release, directory_locales, edition_locales, videos),
                              encoding="utf-8")
            new_routes.add(here)
    profiles = json.loads((root / "content/about_editorial.json").read_text(encoding="utf-8"))
    for lang, profile in profiles.items():
        page = destination / route(lang, "editorial").strip("/") / "index.html"
        html = page.read_text(encoding="utf-8")
        title = "Über mich – Amir Mobasheraghdam" if lang == "de" else "About me – Amir Mobasheraghdam"
        html = re.sub(r'<article class="article">[\s\S]*?</article>', lambda _: profile, html, count=1)
        html = re.sub(r'<title>[^<]*</title>', lambda _: f'<title>{esc(title)} · musterteil.de</title>', html, count=1)
        for key in ('name="description"', 'property="og:title"', 'property="og:description"'):
            html = re.sub(r'(<meta ' + key + r' content=")[^"]*"', lambda m: m.group(1) + esc(title) + '"', html, count=1)
        page.write_text(html, encoding="utf-8")
        home = destination / route(lang).strip("/") / "index.html"
        html = home.read_text(encoding="utf-8")
        label = "Über mich" if lang == "de" else "About me"
        profile_link = f'<p class="about-link"><a href="{route(lang,"editorial")}">{label}</a></p>'
        html = html.replace('<main id="main" class="wrap">', '<main id="main" class="wrap">' + profile_link, 1)
        home.write_text(html, encoding="utf-8")
    return new_routes
