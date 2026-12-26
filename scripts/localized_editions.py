"""The public edition, its routes and the shared content-security policy."""

DOMAIN = "https://musterteil.de"
CURATOR = "Amir Mobasheraghdam"
EDITIONS = {
    "de": "Deutsch", "en": "English", "zh-Hans": "简体中文", "ja": "日本語",
    "ko": "한국어", "fr": "Français", "it": "Italiano", "es": "Español",
    "ru": "Русский", "pt": "Português", "tr": "Türkçe", "fa": "فارسی",
}
OG_LOCALES = {
    "de": "de_DE", "en": "en_GB", "zh-Hans": "zh_CN", "ja": "ja_JP", "ko": "ko_KR", "fr": "fr_FR",
    "it": "it_IT", "es": "es_ES", "ru": "ru_RU", "pt": "pt_PT", "tr": "tr_TR", "fa": "fa_IR",
}
FULL_EDITIONS = ("de", "en")
# The site is published in English. Translations stay in content/ and can be added here again.
DEFAULT_EDITION = "en"
PUBLIC_EDITIONS = ("en",)
RTL = {"fa"}
SECTIONS = ("daily", "topics", "manufacturers", "countries", "archive", "art-engineering")
CSP = (
    "default-src 'none'; style-src 'self'; img-src 'self'; font-src 'self'; "
    "script-src 'none'; connect-src 'none'; frame-src 'none'; object-src 'none'; "
    "worker-src 'none'; base-uri 'none'; form-action 'none'"
)
SCRIPT_CSP = CSP.replace("script-src 'none'", "script-src 'self'")


def direction(language):
    return "rtl" if language in RTL else "ltr"


def edition_path(language, segment=""):
    base = "/" if language == DEFAULT_EDITION else f"/{language}/"
    return base + (f"{segment.strip('/')}/" if segment else "")


def alternates(segment, languages):
    if len(languages) < 2:
        return ""
    links = [f'<link rel="alternate" hreflang="{code}" href="{DOMAIN}{edition_path(code, segment)}">'
             for code in languages]
    links.append(f'<link rel="alternate" hreflang="x-default" href="{DOMAIN}{edition_path(DEFAULT_EDITION, segment)}">')
    return "\n".join(links)
