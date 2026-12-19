"""뉴스(한국: 네이버 / 현지: Google News RSS → DeepL 번역)와 유튜브 영상 수집."""
import hashlib
import html
import os
import re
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


def youtube(query, n=4):
    key = os.environ.get("YOUTUBE_API_KEY")
    if not key:
        return None
    j = http_json("https://www.googleapis.com/youtube/v3/search", {"part": "snippet", "q": query, "type": "video",
                  "maxResults": n, "order": "date", "key": key})
    return [{"videoId": i["id"]["videoId"], "title": clean(i["snippet"]["title"]), "channel": i["snippet"]["channelTitle"],
             "date": i["snippet"]["publishedAt"]} for i in j.get("items", [])]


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
            if age_hours(d.get("videosUpdated")) >= cfg.get("video_refresh_hours", 12):
                v = youtube(f"{s['nameEn']} highlights")
                if v is not None:
                    d["videos"], d["videosUpdated"] = v, now()
        except Exception as e:  # noqa: BLE001
            log("영상 실패", s["nameEn"], e)
        if news_ok:
            d["newsUpdated"] = now()
        save(path, d)
