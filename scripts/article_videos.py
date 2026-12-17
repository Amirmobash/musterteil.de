"""Validate original video evidence and render consent-gated article players."""

import json
import re
from datetime import date
from html import escape
from urllib.parse import parse_qs, urlencode, urlsplit

from localized_editions import CSP


PLAYER_ORIGINS = {"youtube": "https://www.youtube-nocookie.com", "vimeo": "https://player.vimeo.com",
                  "linkedin": "https://www.linkedin.com"}
PROVIDER_NAMES = {"youtube": "YouTube", "vimeo": "Vimeo", "linkedin": "LinkedIn"}
EXTERNAL_REASONS = {"prohibited", "permission_unverified", "unsupported", "playback_unverified"}
CAPTION_CODE = re.compile(r"[a-z]{2,3}(?:-[A-Za-z0-9]{2,8})*")
LABELS = {
    "de": ("Technisches Video", "Player von {provider} laden", "Player entfernen", "Beim Laden erhält {provider} Verbindungsdaten wie die IP-Adresse und kann Daten auf deinem Gerät lesen oder speichern.", "Datenschutz für Videos", "Originalvideo extern öffnen"),
    "en": ("Technical video", "Load {provider} player", "Remove player", "Loading the player sends connection data such as your IP address to {provider}. The provider may read or store data on your device.", "Video privacy", "Open original video externally"),
    "zh-Hans": ("技术视频", "加载 {provider} 播放器", "移除播放器", "加载播放器会向 {provider} 发送 IP 地址等连接数据。服务商可能在您的设备上读取或存储数据。", "视频隐私", "在原网站打开视频"),
    "ja": ("技術動画", "{provider} のプレーヤーを読み込む", "プレーヤーを削除", "読み込み時に IP アドレスなどの接続情報が {provider} に送信されます。提供元は端末上のデータを読み取り、保存する場合があります。", "動画のプライバシー", "提供元で元の動画を開く"),
    "ko": ("기술 영상", "{provider} 플레이어 불러오기", "플레이어 제거", "플레이어를 불러오면 IP 주소 같은 연결 정보가 {provider}에 전송됩니다. 제공자가 기기에서 데이터를 읽거나 저장할 수 있습니다.", "동영상 개인정보 안내", "제공자 사이트에서 원본 영상 열기"),
    "fr": ("Vidéo technique", "Charger le lecteur {provider}", "Retirer le lecteur", "Le chargement transmet à {provider} des données de connexion comme votre adresse IP. Le fournisseur peut lire ou stocker des données sur votre appareil.", "Confidentialité des vidéos", "Ouvrir la vidéo sur le site d’origine"),
    "it": ("Video tecnico", "Carica il lettore {provider}", "Rimuovi il lettore", "Il caricamento invia a {provider} dati di connessione come l’indirizzo IP. Il fornitore può leggere o memorizzare dati sul tuo dispositivo.", "Privacy dei video", "Apri il video sul sito originale"),
    "es": ("Vídeo técnico", "Cargar el reproductor de {provider}", "Quitar el reproductor", "La carga envía a {provider} datos de conexión como tu dirección IP. El proveedor puede leer o guardar datos en tu dispositivo.", "Privacidad del vídeo", "Abrir el vídeo en el sitio original"),
    "ru": ("Техническое видео", "Загрузить плеер {provider}", "Убрать плеер", "При загрузке {provider} получает данные подключения, например IP-адрес. Провайдер может считывать или сохранять данные на вашем устройстве.", "Конфиденциальность видео", "Открыть видео на сайте источника"),
    "pt": ("Vídeo técnico", "Carregar o leitor do {provider}", "Remover o leitor", "O carregamento envia ao {provider} dados de ligação, como o seu endereço IP. O fornecedor pode ler ou guardar dados no seu dispositivo.", "Privacidade dos vídeos", "Abrir o vídeo no site original"),
    "tr": ("Teknik video", "{provider} oynatıcısını yükle", "Oynatıcıyı kaldır", "Yükleme sırasında IP adresiniz gibi bağlantı verileri {provider} ile paylaşılır. Sağlayıcı cihazınızda veri okuyabilir veya saklayabilir.", "Video gizliliği", "Videoyu özgün sitesinde aç"),
    "fa": ("ویدئوی فنی", "بارگیری پخش‌کنندهٔ {provider}", "برداشتن پخش‌کننده", "با بارگیری پخش‌کننده، داده‌های اتصال مانند نشانی IP به {provider} ارسال می‌شود. ارائه‌دهنده ممکن است داده‌هایی را در دستگاه شما بخواند یا ذخیره کند.", "حریم خصوصی ویدئو", "بازکردن ویدئو در منبع اصلی"),
}


def secure_url(value):
    if not isinstance(value, str) or not value or any(char.isspace() for char in value):
        return False
    target = urlsplit(value)
    return target.scheme == "https" and bool(target.hostname) and target.username is None and not target.port


def video_id(video):
    path = urlsplit(video["source_url"])
    if video["provider"] == "youtube" and path.netloc == "www.youtube.com" and path.path == "/watch" and not path.fragment:
        identifier = parse_qs(path.query).get("v", [""])[0]
        if re.fullmatch(r"[A-Za-z0-9_-]{11}", identifier) and path.query == f"v={identifier}":
            return identifier
    if video["provider"] == "vimeo" and path.netloc == "vimeo.com" and not path.query and not path.fragment:
        if re.fullmatch(r"/[1-9][0-9]{5,11}", path.path):
            return path.path[1:]
    if video["provider"] == "linkedin" and path.netloc == "www.linkedin.com" and not path.query and not path.fragment:
        embed_id = video.get("embed_id", "")
        if (re.fullmatch(r"/posts/[A-Za-z0-9_-]+-activity-[0-9]+-[A-Za-z0-9_-]+/?", path.path)
                and re.fullmatch(r"[1-9][0-9]{15,21}", embed_id)):
            return embed_id
    raise ValueError(f"Expected a canonical {video['provider']} video URL")


def validate_video(video):
    for key in ("title", "creator", "source_url", "provider", "mode"):
        if not isinstance(video.get(key), str) or not video[key].strip():
            raise ValueError(f"Missing video {key}")
    if not secure_url(video["source_url"]):
        raise ValueError("Video source must use a verified public HTTPS URL")
    if video["provider"] in PLAYER_ORIGINS:
        video_id(video)
    elif video["provider"] != "original":
        raise ValueError("Unsupported video provider")
    captions = video.get("captions", [])
    if not isinstance(captions, list) or not all(isinstance(code, str) and CAPTION_CODE.fullmatch(code) for code in captions):
        raise ValueError("Expected verified caption languages")
    if video["mode"] == "embed":
        if (video["provider"] not in PLAYER_ORIGINS or not secure_url(video.get("permission_url"))
                or video.get("permission") not in {"provider_embed_enabled", "publisher_embed"}):
            raise ValueError("Embedded video requires a supported provider and explicit embedding evidence")
        if video["provider"] == "linkedin" and video["permission_url"] != player_url(video, "en"):
            raise ValueError("LinkedIn permission evidence must identify the exact public native video embed")
        if video["permission"] == "provider_embed_enabled" and video["provider"] in {"youtube", "vimeo"}:
            evidence = urlsplit(video["permission_url"])
            expected = ("www.youtube.com", "/oembed") if video["provider"] == "youtube" else ("vimeo.com", "/api/oembed.json")
            if (evidence.netloc, evidence.path) != expected or parse_qs(evidence.query).get("url") != [video["source_url"]]:
                raise ValueError("Provider embedding evidence must identify this exact original video")
    elif video["mode"] != "external" or video.get("reason") not in EXTERNAL_REASONS:
        raise ValueError("External video requires a documented reason")


def load_video_reviews(root):
    path = root / "content/article_videos.json"
    reviews = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    for slug, review in reviews.items():
        try:
            checked_on = review["checked_on"]
            if date.fromisoformat(checked_on).isoformat() != checked_on or date.fromisoformat(checked_on) > date.today():
                raise ValueError("Invalid video review date")
            videos = review["videos"]
            if not isinstance(videos, list) or (not videos and review.get("result") not in {"unavailable", "awaiting_authorization"}):
                raise ValueError("Record an outcome when no video can be shown")
            seen = set()
            for video in videos:
                validate_video(video)
                url = video["source_url"]
                if url in seen:
                    raise ValueError("Duplicate video on the same article")
                seen.add(url)
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"Video review for {slug}: {exc}") from exc
    return reviews


def article_policy(videos):
    origins = {PLAYER_ORIGINS[video["provider"]] for video in videos if video["mode"] == "embed"}
    if not origins:
        return CSP
    return CSP.replace("script-src 'none'", "script-src 'self'").replace("frame-src 'none'", "frame-src " + " ".join(sorted(origins)))


def player_url(video, language):
    identifier = video_id(video)
    origin = PLAYER_ORIGINS[video["provider"]]
    if video["provider"] == "linkedin":
        return f"{origin}/embed/feed/update/urn:li:ugcPost:{identifier}"
    params = {"autoplay": "0"}
    captions = video.get("captions", [])
    caption = language if language in captions else next(iter(captions), None)
    if video["provider"] == "youtube":
        path = f"/embed/{identifier}"
        params.update(playsinline="1", hl=language)
        if caption:
            params.update(cc_load_policy="1", cc_lang_pref=caption.split("-", 1)[0])
    else:
        path = f"/video/{identifier}"
        params["dnt"] = "1"
        if caption:
            params["texttrack"] = caption
    return origin + path + "?" + urlencode(params)


def render_videos(videos, language):
    heading, load, remove, disclosure, privacy, external = LABELS[language]
    privacy_path = "/en/privacy/" if language == "en" else "/privacy/"
    items = []
    for index, video in enumerate(videos, start=1):
        title, creator = escape(video["title"]), escape(video["creator"])
        source = escape(video["source_url"], quote=True)
        link = f'<a href="{source}" rel="noopener noreferrer" referrerpolicy="no-referrer">{external}</a>'
        controls = ""
        if video["mode"] == "embed":
            provider = PROVIDER_NAMES[video["provider"]]
            url = escape(player_url(video, language), quote=True)
            control = escape(load.format(provider=provider), quote=True)
            controls = (f'<p id="video-consent-{index}">{disclosure.format(provider=provider)} '
                        f'<a href="{privacy_path}#external-video">{privacy}</a></p>'
                        f'<button type="button" class="video-toggle" hidden aria-controls="video-player-{index}" '
                        f'aria-describedby="video-consent-{index}" aria-expanded="false" data-player="{url}" '
                        f'data-title="{title}" data-load="{control}" data-remove="{escape(remove, quote=True)}">{control}</button>'
                        f'<div id="video-player-{index}" class="video-player video-player--{video["provider"]}" hidden></div>')
        items.append(f'<div class="technical-video"><h3><bdi>{title}</bdi></h3><p><bdi>{creator}</bdi></p>{controls}<p>{link}</p></div>')
    return f'<section class="technical-videos"><h2>{heading}</h2>{"".join(items)}</section>' if items else ""
