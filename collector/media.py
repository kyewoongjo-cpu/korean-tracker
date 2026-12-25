"""뉴스(한국: 네이버 / 현지: Google News RSS → DeepL 번역)와 유튜브 영상 수집."""
import hashlib
import html
import os
import re
import unicodedata
import xml.etree.ElementTree as ET
from urllib.parse import quote

from .common import CACHE, DATA, age_hours, http_json, load, log, now, save
import requests

TR_CACHE = CACHE / "translations.json"


def clean(s):
    return html.unescape(re.sub(r"<[^>]+>", "", s or "")).strip()


def naver_news(query, n=8):
    """한국 뉴스. 네이버 키가 있으면 네이버(NAVER API HUB 우선, 없으면 옛 개발자센터 키), 없으면 None."""
    hub_id, hub_key = os.environ.get("NCP_APIGW_API_KEY_ID"), os.environ.get("NCP_APIGW_API_KEY")
    cid, sec = os.environ.get("NAVER_CLIENT_ID"), os.environ.get("NAVER_CLIENT_SECRET")
    if hub_id and hub_key:  # 신규 가입자용 NAVER API HUB (응답 형식은 실제 호출로 확인 필요)
        j = http_json("https://naverapihub.apigw.ntruss.com/search/v1/news", {"query": query, "display": n},
                      headers={"X-NCP-APIGW-API-KEY-ID": hub_id, "X-NCP-APIGW-API-KEY": hub_key})
    elif cid and sec:  # 2026-07-31 이전에 발급받은 기존 개발자센터 키
        j = http_json("https://openapi.naver.com/v1/search/news.json", {"query": query, "display": n, "sort": "date"},
                      headers={"X-Naver-Client-Id": cid, "X-Naver-Client-Secret": sec})
    else:
        return None
    return [{"title": clean(i.get("title")), "summary": clean(i.get("description")), "url": i.get("originallink") or i.get("link"),
             "date": i.get("pubDate"), "source": "네이버"} for i in j.get("items", [])]


def google_news(query, lang, n=8):
    import time  # noqa: PLC0415

    hl, gl, ceid = lang
    url = f"https://news.google.com/rss/search?q={quote(query)}&hl={hl}&gl={gl}&ceid={ceid}"
    hdrs = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        "Accept-Language": f"{hl},en;q=0.7",
    }
    r = None
    for i in range(3):
        r = requests.get(url, headers=hdrs, timeout=30)
        if r.status_code == 429:
            time.sleep(4 * (i + 1))
            continue
        r.raise_for_status()
        break
    else:
        r.raise_for_status()
    time.sleep(1.5)
    out = []
    for it in ET.fromstring(r.content).iter("item"):
        out.append({"title": clean(it.findtext("title")), "url": it.findtext("link"),
                    "date": it.findtext("pubDate"), "source": clean(it.findtext("source")) or "Google News"})
        if len(out) >= n:
            break
    return out


def translate(texts):
    key = os.environ.get("DEEPL_API_KEY")
    cache = load(TR_CACHE, {}) or {}
    need = [t for t in texts if hashlib.md5(t.encode()).hexdigest() not in cache]
    if need and key:
        host = "api-free.deepl.com" if key.endswith(":fx") else "api.deepl.com"
        j = http_json(f"https://{host}/v2/translate", method="POST", data={"text": need, "target_lang": "KO"},
                      headers={"Authorization": f"DeepL-Auth-Key {key}"})
        for t, tr in zip(need, j.get("translations", [])):
            cache[hashlib.md5(t.encode()).hexdigest()] = tr["text"]
        save(TR_CACHE, cache)
    return [cache.get(hashlib.md5(t.encode()).hexdigest()) for t in texts]


# 공식 채널 이름(정확히 일치할 때만 인정). 필요하면 config.json 의 "official_channels" 에 추가
OFFICIAL_CHANNELS = [
    "MLB", "MiLB", "Minor League Baseball", "NBA", "NBA G League", "FIBA", "FIBA Basketball",
    "Premier League", "LALIGA", "LALIGA EA SPORTS", "Bundesliga", "Serie A",
    "Ligue 1", "Ligue 1 McDonald's", "Major League Soccer", "MLS", "UEFA", "FIFA", "AFC",
    "Eredivisie", "Liga Portugal", "EFL", "Scottish Premiership", "Trendyol Süper Lig", "Süper Lig",
    "SPOTV", "SPOTV NOW", "쿠팡플레이 스포츠", "tvN SPORTS", "KBS 스포츠", "MBC스포츠", "SBS 스포츠", "KFA",
]


def _fold_latin(s):
    out = []
    for ch in str(s or ""):
        if ord(ch) < 128 or "가" <= ch <= "힣":
            out.append(ch)
        else:
            d = "".join(c for c in unicodedata.normalize("NFKD", ch) if not unicodedata.combining(c))
            out.append(d)
    return "".join(out)


def _key(s):
    s = _fold_latin(s).lower()
    s = re.sub(r"\b(official|fc|cf|afc|jk|sc|ac|as|sv|vfl|tsg|de|la)\b", "", s)
    return re.sub(r"[^0-9a-z가-힣]", "", s)


def is_official(channel, team, extra_channels=()):
    k = _key(channel)
    if not k:
        return False
    names = {_key(c) for c in list(OFFICIAL_CHANNELS) + list(extra_channels)}
    return k in names or (bool(team) and k == _key(team))


def relevant(title, name_en, name_ko, team):
    """제목에 선수 이름이 있거나, 소속팀의 하이라이트여야 함."""
    t = str(title or "").lower()
    parts = [p for p in re.split(r"\s+", str(name_en or "").lower()) if p]
    if parts and all(p in t for p in parts):
        return True
    if name_ko and name_ko in str(title):
        return True
    if "highlight" not in t and "하이라이트" not in t:
        return False
    skip = {"city", "united", "angeles", "real", "club", "sporting", "athletic", "york", "saint"}
    words = [w for w in re.split(r"\W+", str(team or "").lower()) if len(w) >= 4 and w not in skip]
    return any(re.search(r"\b" + re.escape(w) + r"\b", t) for w in words)


def youtube(query, n=25):
    key = os.environ.get("YOUTUBE_API_KEY")
    if not key:
        return None
    j = http_json("https://www.googleapis.com/youtube/v3/search", {"part": "snippet", "q": query, "type": "video",
                  "videoEmbeddable": "true", "maxResults": n, "order": "relevance", "key": key})
    return [{"videoId": i["id"]["videoId"], "title": clean(i["snippet"]["title"]), "channel": i["snippet"]["channelTitle"],
             "date": i["snippet"]["publishedAt"]} for i in j.get("items", [])]


def official_only(videos, s, extra_channels=(), limit=4):
    out = [dict(v, official=True) for v in videos
           if is_official(v.get("channel"), s.get("team"), extra_channels)
           and relevant(v.get("title"), s.get("nameEn"), s.get("name") if s.get("nameKnown") else None, s.get("team"))]
    return sorted(out, key=lambda v: v.get("date") or "", reverse=True)[:limit]


def run(cfg):
    langs = cfg.get("news_lang", {})
    default = langs.get("default", ["en-US", "US", "US:en"])
    index = []
    for sp in ("soccer", "baseball", "basketball"):
        index += load(DATA / f"_summary_{sp}.json", []) or []
    for s in index:
        path = DATA / "players" / f"{s['id']}.json"
        d = load(path)
        if not d:
            continue
        if age_hours((d.get("newsUpdated"))) < cfg.get("news_refresh_hours", 6):
            continue
        prev_news = d.get("news") or {}
        kr, local = None, None
        news_ok = True
        try:
            kq = s["name"] if s.get("nameKnown") else s["nameEn"]
            kr = naver_news(kq)
            if kr is None:  # 네이버 키가 없으면 Google 뉴스(한국어판)로 대체 - 키 필요 없음
                kr = google_news(kq, ("ko", "KR", "KR:ko"))
        except Exception as e:  # noqa: BLE001
            news_ok = False
            log("한국 뉴스 실패", s["nameEn"], e)
        try:
            lang = langs.get(s.get("country"), default)
            local = google_news(f"{s['nameEn']} {s.get('team') or ''}".strip(), lang)
            tr = translate([x["title"] for x in local]) if lang[0] != "ko" else [None] * len(local)
            for x, t in zip(local, tr):
                x["titleKo"] = t
        except Exception as e:  # noqa: BLE001
            news_ok = False
            log("현지 뉴스 실패", s["nameEn"], e)
        d["news"] = {
            "kr": kr if kr is not None else prev_news.get("kr", []),
            "local": local if local is not None else prev_news.get("local", []),
        }
        try:
            stale = any("official" not in v for v in (d.get("videos") or []))  # 예전 방식 영상은 다시 받음
            if stale or age_hours(d.get("videosUpdated")) >= cfg.get("video_refresh_hours", 24):
                v = youtube(f"{s['nameEn']} {s.get('team') or ''} highlights")
                if v is not None:
                    d["videos"] = official_only(v, s, cfg.get("official_channels", []))
                    d["videosUpdated"] = now()
        except Exception as e:  # noqa: BLE001
            log("영상 실패", s["nameEn"], e)
        if news_ok:
            d["newsUpdated"] = now()
        save(path, d)
