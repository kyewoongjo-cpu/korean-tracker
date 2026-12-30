"""이적시장 현황(web/data/transfers.json) 만들기.
자료: 직접 입력(config/transfers_manual.json) > 위키데이터 > 앱이 감지한 소속팀 변화."""
import datetime as dt

from .common import CACHE, DATA, ROOT, load, now, save
from .supplements import fix_country, name_key

SPORTS = ("soccer", "baseball", "basketball")


def place(team, league=None, country=None):
    return {"team": team, "league": league, "country": country}


def detect(players, state, today):
    """지난 실행과 팀이 달라진 선수. 메이저↔마이너(같은 구단)는 이적이 아님."""
    events = []
    for p in players:
        org = p.get("parent") or p.get("team")
        src = p.get("source") or "official"
        prev = state.get(p["id"])
        if prev and prev.get("src") == src and org and prev.get("org") and name_key(org) != name_key(prev["org"]):
            events.append({"date": today, "sport": p["sport"], "id": p["id"], "name": p.get("name"),
                           "from": place(prev.get("team"), prev.get("league"), prev.get("country")),
                           "to": place(p.get("team"), p.get("leagueName"), p.get("country")),
                           "loan": bool(p.get("loan")), "source": "앱 감지"})
        state[p["id"]] = {"org": org, "team": p.get("team"), "league": p.get("leagueName"),
                          "country": p.get("country"), "src": src}
    return events


def from_wikidata(sport, people, since):
    out = []
    for p in people:
        cur, prev = p.get("cur"), p.get("prev")
        if not cur or not prev or cur["start"] < since:
            continue
        out.append({"date": cur["start"], "sport": sport, "name": p.get("ko") or p.get("en"), "nameEn": p.get("en"),
                    "from": place(prev["team"], prev.get("league"), fix_country(prev.get("country"), prev.get("league"))),
                    "to": place(cur["team"], cur.get("league"), fix_country(cur.get("country"), cur.get("league"))),
                    "loan": bool(cur.get("loan")), "source": "위키데이터"})
    return out


def merge(groups, since):
    """앞 그룹이 우선. 같은 선수의 같은 달 이적은 하나만."""
    seen, out = set(), []
    for events in groups:
        for e in events:
            if not e.get("date") or e["date"] < since:
                continue
            nk = name_key(e.get("nameEn") or e.get("name")) or name_key(e.get("name"))
            key = (e.get("sport"), nk, e["date"][:7])
            if key in seen:
                continue
            seen.add(key)
            out.append(e)
    return sorted(out, key=lambda e: e["date"], reverse=True)[:150]


def resolve_ids(events, players):
    """이적 이벤트의 id 를 종목·이름(한글/영문) 기준으로 검증·연결."""
    by_id = {p["id"]: p for p in players if p.get("id")}
    ids = {}
    for p in players:
        sp = p.get("sport")
        for raw in (p.get("name"), p.get("nameEn")):
            k = name_key(raw)
            if k:
                ids.setdefault((sp, k), p["id"])
    for e in events:
        sp = e.get("sport")
        cur = by_id.get(e.get("id"))
        ek = {k for k in (name_key(e.get("name")), name_key(e.get("nameEn"))) if k}
        pk = {k for k in (name_key(cur.get("name")), name_key(cur.get("nameEn"))) if k} if cur else set()
        if not (cur and cur.get("sport") == sp and (ek & pk)):
            e["id"] = next((ids[(sp, k)] for k in (name_key(e.get("name")), name_key(e.get("nameEn"))) if k and (sp, k) in ids), None)
    return events


def run(today=None):
    today = today or dt.date.today()
    since = (today - dt.timedelta(days=240)).isoformat()
    players = [p for s in SPORTS for p in (load(DATA / f"_summary_{s}.json", []) or [])]
    state = load(CACHE / "roster_state.json", {}) or {}
    detected = detect(players, state, today.isoformat())
    save(CACHE / "roster_state.json", state)
    manual = (load(ROOT / "config" / "transfers_manual.json", {}) or {}).get("events", [])
    wiki = [e for s in SPORTS for e in from_wikidata(s, (load(CACHE / f"wikidata_{s}.json", {}) or {}).get("players", []), since)]
    old = (load(DATA / "transfers.json", {}) or {}).get("events", [])
    events = resolve_ids(merge([manual, wiki, detected, old], since), players)
    save(DATA / "transfers.json", {"updated": now(), "events": events})
    return events
