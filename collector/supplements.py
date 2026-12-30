"""보완 데이터 소스. 하나가 실패해도 지난번 저장본(cache)을 써서 화면이 비지 않게 함.
 1) 위키데이터(키 없음): 전 세계 한국 선수의 현재 소속팀·이적 (커뮤니티 데이터라 확인 필요)
 2) football-data.org(FOOTBALL_DATA_KEY): 유럽 주요 리그의 이번 시즌 명단·순위·일정
 3) NBA 일정(cdn.nba.com, 키 없음): 예정 경기"""
import datetime as dt
import os
import re
import time

from .calendar_rules import window_open
from .common import CACHE, DATA, ROOT, http_json, is_korean, ko_name, load, log, norm, now, save

OCC = {"soccer": "Q937857", "baseball": "Q10871364", "basketball": "Q3665646"}
FD = "https://api.football-data.org/v4"
FD_COMPS = {"PL": ("Premier League", "England"), "ELC": ("Championship", "England"), "PD": ("La Liga", "Spain"),
            "BL1": ("Bundesliga", "Germany"), "SA": ("Serie A", "Italy"), "FL1": ("Ligue 1", "France"),
            "DED": ("Eredivisie", "Netherlands"), "PPL": ("Primeira Liga", "Portugal")}
NBA_SCHEDULE = "https://cdn.nba.com/static/json/staticData/scheduleLeagueV2.json"

PICK = "wdt:P106 wd:%s; wdt:P27 wd:Q884;"
SPARQL = """SELECT ?p ?pKo ?pEn ?birth ?height ?posEn ?img ?club ?clubKo ?clubEn ?leagueEn ?countryEn ?start ?end ?howEn WHERE {
 ?p wdt:P106 wd:%s; wdt:P27 wd:Q884; wdt:P569 ?birth; p:P54 ?st. FILTER(YEAR(?birth) >= 1983)
 FILTER NOT EXISTS { ?p wdt:P21 wd:Q6581072 }
 ?st ps:P54 ?club; pq:P580 ?start. OPTIONAL { ?st pq:P582 ?end }
 OPTIONAL { ?st pq:P1642 ?how . ?how rdfs:label ?howEn FILTER(lang(?howEn)="en") }
 ?club wdt:P17 ?c . ?c rdfs:label ?countryEn FILTER(lang(?countryEn)="en")
 OPTIONAL { ?club wdt:P118 ?l . ?l rdfs:label ?leagueEn FILTER(lang(?leagueEn)="en") }
 OPTIONAL { ?p wdt:P2048 ?height }
 OPTIONAL { ?p wdt:P413 ?pos . ?pos rdfs:label ?posEn FILTER(lang(?posEn)="en") }
 OPTIONAL { ?p wdt:P18 ?img }
 OPTIONAL { ?p rdfs:label ?pKo FILTER(lang(?pKo)="ko") } OPTIONAL { ?p rdfs:label ?pEn FILTER(lang(?pEn)="en") }
 OPTIONAL { ?club rdfs:label ?clubKo FILTER(lang(?clubKo)="ko") } OPTIONAL { ?club rdfs:label ?clubEn FILTER(lang(?clubEn)="en") }
 FILTER NOT EXISTS { ?p wdt:P570 ?dead } }"""


WOMEN_RE = re.compile(r"\bwomen'?s?\b|\bw\.?f\.?c\.?\b|\bnwsl\b|\bwsl\b|\bladies\b|\bwk\s*league\b|\bf[eé]min|\bdamen\b|여자", re.I)


def _norm_height_cm(val):
    if val is None or val == "":
        return None
    try:
        h = float(val)
    except (ValueError, TypeError):
        return None
    if h <= 0:
        return None
    if h < 3.0:
        return round(h * 100)
    if 100 <= h <= 250:
        return round(h)
    return None


def _calc_age(birth_iso, today=None):
    if not birth_iso:
        return None
    try:
        bd = dt.date.fromisoformat(str(birth_iso)[:10])
        td = today or dt.date.today()
        return td.year - bd.year - ((td.month, td.day) < (bd.month, bd.day))
    except ValueError:
        return None


def _commons_thumb(url):
    if not url:
        return None
    u = str(url).replace("http://commons.wikimedia.org/", "https://commons.wikimedia.org/")
    if "commons.wikimedia.org/wiki/Special:FilePath/" in u and "width=" not in u:
        u += ("&" if "?" in u else "?") + "width=320"
    return u


def name_key(n):
    """'Lee Kang-in' 과 'Kang-in Lee' 를 같은 이름으로. 한글 이름도 유지."""
    keep = lambda s: re.sub(r"[^a-z0-9가-힣]", "", str(s or "").lower())  # noqa: E731
    parts = [keep(x) for x in re.split(r"\s+", str(n or "")) if keep(x)]
    return "".join(sorted(parts))


def parse_wikidata(res, today=None):
    """선수별로 현재 팀(가장 최근 시작, 종료 없음)과 직전 팀, 상세정보(나이·신장·포지션·사진)를 뽑음."""
    td = today or dt.date.today()
    today_s = td.isoformat()
    people = {}
    for b in res.get("results", {}).get("bindings", []):
        g = lambda k: (b.get(k) or {}).get("value")  # noqa: E731
        club = g("clubEn") or g("clubKo")
        lg = g("leagueEn") or ""
        if not club or re.search(r"national|under-\d|국가대표", club, re.I):
            continue
        if WOMEN_RE.search(club) or WOMEN_RE.search(lg):
            continue
        p = people.setdefault(g("p"), {
            "qid": str(g("p")).rsplit("/", 1)[-1], "ko": g("pKo"), "en": g("pEn"),
            "birth": (g("birth") or "")[:10] or None,
            "age": _calc_age(g("birth"), td),
            "height": _norm_height_cm(g("height")),
            "pos": g("posEn"),
            "photo": _commons_thumb(g("img")),
            "stints": {},
        })
        if not p.get("height") and g("height"):
            p["height"] = _norm_height_cm(g("height"))
        if not p.get("pos") and g("posEn"):
            p["pos"] = g("posEn")
        if not p.get("photo") and g("img"):
            p["photo"] = _commons_thumb(g("img"))
        if not p.get("age") and g("birth"):
            p["age"] = _calc_age(g("birth"), td)
        key = (club, g("start"))
        p["stints"].setdefault(key, {"team": g("clubKo") or club, "teamEn": club, "league": g("leagueEn"),
                                     "country": g("countryEn"), "start": (g("start") or "")[:10],
                                     "end": (g("end") or "")[:10], "loan": "loan" in str(g("howEn") or "").lower()})
    out = []
    for p in people.values():
        if p.get("ko"):
            p["ko"] = re.sub(r"\s*\([^)]*\)\s*$", "", p["ko"]).strip()
        st = sorted(p.pop("stints").values(), key=lambda s: s["start"])
        live = [s for s in st if (not s["end"] or s["end"] > today_s) and s["start"] <= today_s]
        if not live:
            continue
        cur = live[-1]
        if WOMEN_RE.search(cur.get("teamEn") or "") or WOMEN_RE.search(cur.get("league") or ""):
            continue
        prev = [s for s in st if s["start"] < cur["start"] and s["teamEn"] != cur["teamEn"]]
        p.update({"cur": cur, "prev": prev[-1] if prev else None, "history": st})
        out.append(p)
    return out


def query_players(qids):
    """지정한 선수들(국적 무관)의 소속 기록·상세정보(나이/신장/포지션/사진)."""
    ids = " ".join(f"wd:{q}" for q in qids if re.fullmatch(r"Q\d+", q))
    if not ids:
        return []
    q = SPARQL.replace("?p wdt:P106 wd:%s; wdt:P27 wd:Q884; wdt:P569 ?birth;", "VALUES ?p { " + ids + " } ?p wdt:P106 wd:Q937857; wdt:P569 ?birth;")
    res = http_json("https://query.wikidata.org/sparql", {"query": q, "format": "json"},
                    headers={"User-Agent": "korean-tracker/1.0 (personal project)", "Accept": "application/sparql-results+json"})
    return parse_wikidata(res)


def fetch_wikidata(sport):
    path = CACHE / f"wikidata_{sport}.json"
    cached = load(path)
    if cached and (dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(cached["at"])).total_seconds() < 20 * 3600:
        return cached["players"]
    try:
        res = http_json("https://query.wikidata.org/sparql", {"query": SPARQL % OCC[sport], "format": "json"},
                        headers={"User-Agent": "korean-tracker/1.0 (personal project)", "Accept": "application/sparql-results+json"})
        players = parse_wikidata(res)
        save(path, {"at": now(), "players": players})
        return players
    except Exception as e:  # noqa: BLE001
        log("위키데이터 실패", sport, e)
        return (cached or {}).get("players", [])


def fix_country(country, league):
    if country == "United Kingdom":
        return "Scotland" if "scot" in str(league or "").lower() else "England"
    return {"United States of America": "USA", "United States": "USA", "Kingdom of the Netherlands": "Netherlands",
            "Czech Republic": "Czech Republic", "Czechia": "Czech Republic", "Turkey": "Turkey", "Türkiye": "Turkey"}.get(country, country)


EU_US = {
    "England", "Scotland", "Wales", "Northern Ireland", "Ireland", "Spain", "Germany", "France", "Italy",
    "Netherlands", "Portugal", "Belgium", "Austria", "Switzerland", "Denmark", "Norway", "Sweden", "Finland",
    "Turkey", "Greece", "Czech Republic", "Croatia", "Poland", "Serbia", "Hungary", "Slovenia", "Slovakia",
    "Romania", "Bulgaria", "Ukraine", "Russia", "Israel", "Cyprus", "USA", "Canada",
}


class Board:
    """기존 선수 요약에 보완 데이터를 덧입히는 도구."""

    def __init__(self, sport):
        self.sport = sport
        self.path = DATA / f"_summary_{sport}.json"
        self.rows = load(self.path, []) or []

    def find(self, en, ko=None):
        k = name_key(en)
        for r in self.rows:
            if (ko and r.get("name") == ko) or (k and name_key(r.get("nameEn")) == k):
                return r
        return None

    def add(self, row, career=None):
        self.rows.append(row)
        save(DATA / "players" / f"{row['id']}.json", {"info": row, "season": {}, "career": career or [], "matches": []})

    def patch_file(self, row, matches=None, career=None):
        path = DATA / "players" / f"{row['id']}.json"
        d = load(path, {}) or {}
        d["info"] = row
        if career and not (d.get("career") or []):
            d["career"] = career
        if matches is not None:
            old = [m for m in d.get("matches", []) if not m.get("upcoming")]
            seen = {str(m.get("date"))[:10] for m in old}
            new = [m for m in matches if m.get("upcoming") or str(m.get("date"))[:10] not in seen]
            d["matches"] = sorted(new + old, key=lambda m: str(m.get("date")), reverse=True)
        save(path, d)

    def save(self):
        save(self.path, self.rows)


POS_KO = {
    "goalkeeper": "GK", "defender": "DF", "centre-back": "CB", "center-back": "CB",
    "left-back": "LB", "right-back": "RB", "full-back": "FB", "wing-back": "WB",
    "midfielder": "MF", "defensive midfielder": "DM", "central midfielder": "CM",
    "attacking midfielder": "AM", "winger": "WG", "left winger": "LW", "right winger": "RW",
    "forward": "FW", "striker": "ST", "centre-forward": "ST", "association football player": None,
}


def _norm_pos(pos):
    if not pos:
        return None
    low = str(pos).strip().lower()
    return POS_KO.get(low, pos) if low in POS_KO else pos


def _club_key(s):
    s = re.sub(r"\b(fc|cf|afc|sc|ac|as|sv|vfl|tsg|jk|de|la|club|clube|fsv)\b", "", str(s or "").lower())
    return name_key(s)


def apply_wikidata(board, players, can_add):
    """축구: 현재 소속팀·상세정보(나이/신장/포지션/사진)·커리어를 채우고, 새 선수는 이적시장 기간에만 추가 (남성·유럽/미국만)."""
    cutoff = str(dt.date.today().year - 4)
    for p in players:
        cur = p["cur"]
        if WOMEN_RE.search(cur.get("teamEn") or "") or WOMEN_RE.search(cur.get("league") or ""):
            continue
        if not p.get("wanted") and (cur["country"] == "South Korea" or cur["start"] < cutoff):
            continue
        en = p.get("en") or p.get("ko")
        country = fix_country(cur["country"], cur.get("league"))
        if not p.get("wanted") and country not in EU_US:
            continue
        row = board.find(en, p.get("ko"))
        ko = p.get("ko") or ko_name(en)
        career = [{"season": s["start"][:4], "team": s["team"], "competition": s.get("league")} for s in reversed(p["history"])]
        details = {}
        if p.get("age"):
            details["age"] = p["age"]
        if p.get("height"):
            details["height"] = p["height"]
        if _norm_pos(p.get("pos")):
            details["pos"] = _norm_pos(p.get("pos"))
        if p.get("photo"):
            details["photo"] = p["photo"]
        info = {"team": cur["team"], "leagueName": cur.get("league") or "리그 정보 없음", "country": country,
                "group": "us" if country == "USA" else "eu", "source": "위키데이터(확인 필요)",
                "loan": {"status": "out", "to": cur["team"], "parent": (p.get("prev") or {}).get("team")} if cur["loan"] else None}
        if row:
            dirty = False
            for k, v in details.items():
                if not row.get(k) and v:
                    row[k] = v
                    dirty = True
            if _club_key(row.get("team")) != _club_key(cur["teamEn"]):
                row.setdefault("statsTeam", row.get("team"))
                row.update(info, leagueKey=None, teamId=None)
                row.pop("teamRank", None)
                dirty = True
            if dirty or career:
                board.patch_file(row, career=career)
        elif p.get("wanted") or can_add(country, f"w{p['qid']}"):
            new_row = dict(info, **details, id=f"w{p['qid']}", sport="soccer", leagueKey=None, teamId=None,
                           name=ko or en, nameEn=en, nameKnown=bool(ko), seen=now())
            board.add(new_row, career)


def fd_get(path, params=None):
    time.sleep(6.5)  # 무료: 분당 10회
    return http_json(f"{FD}/{path}", params=params, headers={"X-Auth-Token": os.environ["FOOTBALL_DATA_KEY"]})


def fd_matches(res):
    out = []
    for m in res.get("matches", []):
        ft = (m.get("score") or {}).get("fullTime") or {}
        done = m.get("status") == "FINISHED"
        row = {"date": m.get("utcDate"), "competition": (m.get("competition") or {}).get("name"),
               "home": (m.get("homeTeam") or {}).get("name"), "away": (m.get("awayTeam") or {}).get("name"),
               "score": [ft.get("home"), ft.get("away")], "status": "FT" if done else "NS"}
        if not done:
            row["upcoming"] = True
        if done or m.get("status") in ("SCHEDULED", "TIMED", "IN_PLAY", "PAUSED"):
            out.append(row)
    return out


def fetch_footballdata(max_age_hours=5.5):
    path = CACHE / "footballdata.json"
    cached = load(path, {}) or {}
    if not os.environ.get("FOOTBALL_DATA_KEY"):
        return cached.get("players", [])
    if cached.get("at") and (dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(cached["at"])).total_seconds() < max_age_hours * 3600:
        return cached.get("players", [])
    found = []
    try:
        for code, (lname, country) in FD_COMPS.items():
            teams = fd_get(f"competitions/{code}/teams").get("teams", [])
            mine = [(t, p) for t in teams for p in t.get("squad", []) if is_korean(p.get("nationality"))]
            table = fd_get(f"competitions/{code}/standings").get("standings", [])
            rows = [{"rank": r.get("position"), "teamId": f"fd{r['team']['id']}", "team": r["team"]["name"],
                     "played": r.get("playedGames"), "win": r.get("won"), "draw": r.get("draw"), "lose": r.get("lost"),
                     "points": r.get("points"), "gd": r.get("goalDifference")}
                    for s in table if s.get("type") == "TOTAL" for r in s.get("table", [])]
            if rows:
                save(DATA / "standings" / f"fd-{code}.json", {"league": {"key": f"fd-{code}", "name": lname, "country": country}, "updated": now(), "rows": rows})
            for t, p in mine:
                today = dt.date.today()
                res = fd_get(f"teams/{t['id']}/matches", {"dateFrom": (today - dt.timedelta(days=90)).isoformat(),
                                                           "dateTo": (today + dt.timedelta(days=60)).isoformat()})
                found.append({"id": p["id"], "en": p.get("name"), "pos": p.get("position"), "team": t.get("name"),
                              "teamId": f"fd{t['id']}", "code": code, "league": lname, "country": country,
                              "matches": fd_matches(res)})
        save(path, {"at": now(), "players": found})
        return found
    except Exception as e:  # noqa: BLE001
        log("football-data 실패", e)
        return cached.get("players", [])


def apply_footballdata(board, players, can_add):
    for p in players:
        info = {"team": p["team"], "teamId": p["teamId"], "leagueKey": f"fd-{p['code']}", "leagueName": p["league"],
                "country": p["country"], "group": "eu", "source": "football-data.org"}
        row = board.find(p["en"], ko_name(p["en"]))
        if row:
            if name_key(row.get("team")) != name_key(p["team"]):
                row.setdefault("statsTeam", row.get("team"))
            row.update(info)
            board.patch_file(row, p["matches"])
        elif can_add(p["country"], f"f{p['id']}"):
            row = dict(info, id=f"f{p['id']}", sport="soccer", name=ko_name(p["en"]) or p["en"], nameEn=p["en"],
                       nameKnown=bool(ko_name(p["en"])), pos=p.get("pos"), seen=now())
            board.add(row)
            board.patch_file(row, p["matches"])


def nba_upcoming(schedule, team_id, now_iso=None, limit=None, competition="NBA"):
    now_iso = now_iso or dt.datetime.now(dt.timezone.utc).isoformat()
    out = []
    for day in (schedule.get("leagueSchedule") or {}).get("gameDates", []):
        for g in day.get("games", []):
            h, a = g.get("homeTeam") or {}, g.get("awayTeam") or {}
            when = g.get("gameDateTimeUTC")
            if team_id in (h.get("teamId"), a.get("teamId")) and when and when > now_iso[:19]:
                nm = lambda t: f"{t.get('teamCity', '')} {t.get('teamName', '')}".strip()  # noqa: E731
                out.append({"date": when, "competition": competition, "home": nm(h), "away": nm(a), "upcoming": True, "status": "NS"})
    out.sort(key=lambda x: x["date"])
    return out[:limit] if limit is not None else out


def soccer(cfg):
    board = Board("soccer")
    # 여자 선수 제외 (기존 저장 목록에서도 제거)
    board.rows = [r for r in board.rows if not (WOMEN_RE.search(r.get("team") or "") or WOMEN_RE.search(r.get("leagueName") or ""))]
    # 처음 한 번은 기간과 상관없이 채우고, 한 번 추가된 선수는 다시 사라지지 않게 기억함
    memo = load(CACHE / "extra_players.json", {}) or {}
    seen = set(memo.get("ids", []))
    can_add = lambda country, pid: not memo.get("done") or pid in seen or window_open("soccer", country)  # noqa: E731
    wiki = fetch_wikidata("soccer")
    apply_wikidata(board, wiki, can_add)
    apply_footballdata(board, fetch_footballdata(), can_add)
    wanted = [r["qid"] for r in (load(ROOT / "config" / "watchlist.json", {}) or {}).get("soccer", [])]
    if wanted:
        try:
            apply_wikidata(board, [dict(p, wanted=True) for p in query_players(wanted)], can_add)
        except Exception as e:  # noqa: BLE001
            log("추가 선수 조회 실패", e)
    # 혹시 남아 있는 여자 선수 최종 제외
    board.rows = [r for r in board.rows if not (WOMEN_RE.search(r.get("team") or "") or WOMEN_RE.search(r.get("leagueName") or ""))]
    board.save()
    ids = {r["id"] for r in board.rows if r["id"][0] in "wf"}
    save(CACHE / "extra_players.json", {"ids": sorted(ids), "done": bool(memo.get("done") or wiki)})


def basketball(cfg=None):
    board = Board("basketball")
    season = ((cfg or load(ROOT / "config" / "config.json", {}) or {}).get("season") or {}).get("basketball")
    for lkey, lid, label in (("nba", "00", "NBA"), ("gl", "20", "G리그")):
        mine = [r for r in board.rows if r.get("leagueKey") == lkey and r.get("teamId")]
        if not mine:
            continue
        sched = None
        try:
            from nba_api.stats.endpoints import scheduleleaguev2  # noqa: PLC0415
            kw = {"league_id": lid, "timeout": 40}
            if season:
                kw["season"] = season
            sched = scheduleleaguev2.ScheduleLeagueV2(**kw).get_dict()
        except Exception as e:  # noqa: BLE001
            log(f"{label} 일정 실패", e)
            if lkey == "nba":
                sched = http_json(NBA_SCHEDULE, headers={"User-Agent": "Mozilla/5.0", "Referer": "https://www.nba.com/"})
        if not sched:
            continue
        for r in mine:
            board.patch_file(r, nba_upcoming(sched, r["teamId"], competition=label))


def run(cfg):
    errors = []
    for name, fn in (("soccer", lambda: soccer(cfg)), ("nba_schedule", lambda: basketball(cfg))):
        try:
            fn()
        except Exception as e:  # noqa: BLE001
            log("보완 데이터 실패", name, e)
            errors.append(f"{name}: {e}")
    if len(errors) == 2:
        raise RuntimeError("; ".join(errors))
