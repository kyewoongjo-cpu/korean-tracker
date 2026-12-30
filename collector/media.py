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


def naver_news(query, n=25):
    """한국 뉴스. 네이버 키가 있으면 네이버(NAVER API HUB 우선, 없으면 옛 개발자센터 키), 없으면 None."""
    hub_id, hub_key = os.environ.get("NCP_APIGW_API_KEY_ID"), os.environ.get("NCP_APIGW_API_KEY")
    cid, sec = os.environ.get("NAVER_CLIENT_ID"), os.environ.get("NAVER_CLIENT_SECRET")
    if hub_id and hub_key:  # 신규 가입자용 NAVER API HUB (응답 형식은 실제 호출로 확인 필요)
        j = http_json("https://naverapihub.apigw.ntruss.com/search/v1/news", {"query": query, "display": min(100, n)},
                      headers={"X-NCP-APIGW-API-KEY-ID": hub_id, "X-NCP-APIGW-API-KEY": hub_key})
    elif cid and sec:  # 2026-07-31 이전에 발급받은 기존 개발자센터 키
        j = http_json("https://openapi.naver.com/v1/search/news.json", {"query": query, "display": min(100, n), "sort": "date"},
                      headers={"X-Naver-Client-Id": cid, "X-Naver-Client-Secret": sec})
    else:
        return None
    return [{"title": clean(i.get("title")), "summary": clean(i.get("description")), "url": i.get("originallink") or i.get("link"),
             "date": i.get("pubDate"), "source": "네이버"} for i in j.get("items", [])]


def google_news(query, lang, n=20):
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


SPORT_KW = {
    "soccer": ["축구", "골", "어시스트", "도움", "선발", "출전", "교체", "이적", "임대", "감독", "프리미어리그", "라리가", "분데스리가", "세리에", "리그앙", "챔피언십", "챔스", "유로파", "MLS", "EPL", "포르투갈", "네덜란드", "벨기에", "덴마크", "튀르키예", "슈퍼리그", "스코틀랜드", "세르비아", "대표팀", "손흥민", "이강인", "김민재", "황희찬", "설영우", "배준호", "양민혁", "조규성", "FC", "유나이티드", "시티"],
    "baseball": ["야구", "MLB", "메이저리그", "마이너", "트리플A", "더블A", "싱글A", "홈런", "안타", "타점", "타율", "OPS", "투수", "타자", "선발", "등판", "삼진", "볼넷", "도루", "트레이드", "FA", "부상자", "콜업", "강등", "스프링캠프", "자이언츠", "다저스", "파드리스", "타이거즈", "브레이브스", "파이리츠", "블루제이스", "말린스", "필리스", "브루어스", "레인저스"],
    "basketball": ["농구", "NBA", "G리그", "득점", "리바운드", "어시스트", "3점", "야투", "블록", "스틸", "더블더블", "덩크", "코트", "출전", "투웨이", "10일 계약", "트레이드", "드래프트", "리믹스", "대표팀", "가드", "포워드", "센터"],
}
NOISE_NEWS = ["스키", "스노보드", "피겨", "쇼트트랙", "골프", "LPGA", "PGA", "배구", "V리그", "탁구", "배드민턴", "테니스", "당구", "바둑", "체스", "롤드컵", "LCK", "e스포츠", "스타크래프트", "주가", "코스피", "코스닥", "부동산", "아파트", "분양", "날씨", "사주", "운세", "맛집", "드라마", "예능", "영화", "아이돌", "컴백", "대선", "국회", "검찰", "경찰", "구속", "재판", "교통사고", "화재", "지진", "태풍", "날씨", "부고", "결혼식", "청약", "로또", "코인", "비트코인"]
VIDEO_NOISE = ["#shorts", "shorts", "fc24", "fc25", "fc26", "fifa", "피파", "efootball", "pes", "nba 2k", "2k25", "2k26", "mlb the show", "the show", "컴투스", "이사만루", "마구마구", "게임", "먹방", "직캠", "커버", "ai ", "노래", "뮤비", "mv", "티저", "예능", "몰카", "reaction", "리액션"]
VIDEO_PLAY_KW = ["highlight", "하이라이트", "goal", "goals", "골", "득점", "홈런", "homer", "home run", "안타", "hit", "삼진", "strikeout", "어시", "assist", "도움", "활약", "스페셜", "모음", "pts", "points", "3pt", "3-point", "dunk", "block", "save", "play", "recap", "full game", "all touches", "vs"]


def filter_kr_news(items, s, limit=25):
    """한국 뉴스 중 선수 이름이 실제로 포함되고 해당 종목과 관련된 기사만 남김."""
    sp = s.get("sport")
    name_ko = (s.get("name") or "").strip() if s.get("nameKnown") else ""
    name_en = (s.get("nameEn") or "").strip()
    team = (s.get("team") or "").strip()
    kws = SPORT_KW.get(sp, [])
    # 다른 종목/비관련 키워드(해당 선수 종목 키워드에 포함된 것은 제외)
    my_set = {k.lower() for k in kws}
    bad = [w for w in NOISE_NEWS if w.lower() not in my_set]
    title_hits, body_hits = [], []
    for it in items or []:
        title = str(it.get("title") or "")
        summary = str(it.get("summary") or "")
        blob = (title + " " + summary).lower()
        t_low = title.lower()
        in_title = (bool(name_ko) and name_ko in title) or (bool(name_en) and name_en.lower() in t_low)
        in_sum = (bool(name_ko) and name_ko in summary) or (bool(name_en) and name_en.lower() in summary.lower())
        if not in_title and not in_sum:
            continue
        has_sport = any(k.lower() in blob for k in kws) or (bool(team) and len(team) >= 2 and team.lower() in blob)
        has_bad_title = any(w.lower() in t_low for w in bad)
        if has_bad_title and not any(k.lower() in t_low for k in kws):
            continue
        if in_title:
            title_hits.append(it)
        elif has_sport:
            body_hits.append(it)
    # 제목에 선수 이름이 직접 들어간 기사를 우선 사용 (충분하면 무관 기사 혼입 방지)
    picked = title_hits if len(title_hits) >= 3 else (title_hits + body_hits)
    return picked[:limit]


def official_only(videos, s, extra_channels=(), limit=8):
    """공식 채널 영상 우선 + 정확도가 검증된 일반 하이라이트 영상도 포함."""
    off, extra = [], []
    name_en = s.get("nameEn")
    name_ko = s.get("name") if s.get("nameKnown") else None
    team = s.get("team")
    for v in videos or []:
        title = str(v.get("title") or "")
        t_low = title.lower()
        if any(w in t_low for w in VIDEO_NOISE):
            continue
        if not relevant(title, name_en, name_ko, team):
            continue
        is_off = is_official(v.get("channel"), team, extra_channels)
        if is_off:
            off.append(dict(v, official=True))
        else:
            # 비공식 채널은 제목에 선수 이름 + 경기/하이라이트 키워드가 함께 있어야 인정
            has_name = (bool(name_ko) and name_ko in title) or (bool(name_en) and all(p in t_low for p in re.split(r"\s+", name_en.lower()) if p))
            has_play = any(k in t_low for k in VIDEO_PLAY_KW)
            if has_name and has_play:
                extra.append(dict(v, official=False))
    off.sort(key=lambda v: v.get("date") or "", reverse=True)
    extra.sort(key=lambda v: v.get("date") or "", reverse=True)
    return (off + extra)[:limit]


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
            raw_kr = naver_news(kq, n=40)
            if raw_kr is None:  # 네이버 키가 없으면 Google 뉴스(한국어판)로 대체 - 키 필요 없음
                raw_kr = google_news(kq, ("ko", "KR", "KR:ko"), n=25)
            kr = filter_kr_news(raw_kr, s, limit=25)
        except Exception as e:  # noqa: BLE001
            news_ok = False
            log("한국 뉴스 실패", s["nameEn"], e)
        try:
            lang = langs.get(s.get("country"), default)
            local = google_news(f"{s['nameEn']} {s.get('team') or ''}".strip(), lang, n=20)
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
                v = youtube(f"{s['nameEn']} {s.get('team') or ''} highlights", n=25)
                if v is not None:
                    d["videos"] = official_only(v, s, cfg.get("official_channels", []), limit=8)
                    d["videosUpdated"] = now()
        except Exception as e:  # noqa: BLE001
            log("영상 실패", s["nameEn"], e)
        if news_ok:
            d["newsUpdated"] = now()
        save(path, d)
