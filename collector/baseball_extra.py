"""야구 추가 데이터: 선수 사진, 예정 경기, 콜업/강등 기록, 경기별 타구·투구 위치 (모두 MLB Stats API, 키 없음)."""
import datetime as dt

from .common import CACHE, load, log, save

FEED = "https://statsapi.mlb.com/api/v1.1/game/{}/feed/live"
_FEED_SESSION = None


def headshot(pid):
    return ("https://img.mlbstatic.com/mlb-photos/image/upload/d_people:generic:headshot:67:current.png/"
            f"w_213,q_auto:best/v1/people/{pid}/headshot/67/current")


def _get_url(url):
    global _FEED_SESSION  # noqa: PLW0603
    if _FEED_SESSION is None:
        import requests  # noqa: PLC0415
        _FEED_SESSION = requests.Session()
    r = _FEED_SESSION.get(url, timeout=40)
    r.raise_for_status()
    return r.json()


def upcoming(j, team_id, sport_id, level, days=14, limit=5):
    today = dt.date.today()
    res = j("schedule", {"sportId": sport_id, "teamId": team_id, "startDate": today.isoformat(),
                         "endDate": (today + dt.timedelta(days=days)).isoformat()})
    out = []
    for day in res.get("dates", []):
        for g in day.get("games", []):
            if (g.get("status") or {}).get("abstractGameState") == "Final":
                continue
            t = g.get("teams") or {}
            out.append({"date": g.get("gameDate"), "competition": level, "upcoming": True, "status": "NS",
                        "home": ((t.get("home") or {}).get("team") or {}).get("name"),
                        "away": ((t.get("away") or {}).get("team") or {}).get("name"), "gamePk": g.get("gamePk")})
    return out[:limit]


def moves(j, pid, season, limit=20):
    """콜업(Recalled)/마이너행(Optioned) 등 이동 기록."""
    res = j("transactions", {"playerId": pid, "startDate": f"{season - 1}-01-01", "endDate": f"{season}-12-31"})
    out = [{"date": t.get("date") or t.get("effectiveDate"), "type": t.get("typeDesc"), "desc": t.get("description")}
           for t in res.get("transactions", [])]
    return sorted(out, key=lambda x: x["date"] or "", reverse=True)[:limit]


def parse_feed(feed, pid, pitcher):
    """경기 상세(feed/live)에서 이 선수의 타구 좌표(spray)와 투구 위치(pitches)를 뽑음."""
    spray, pitches, tops, bots = [], [], [], []
    plays = (((feed.get("liveData") or {}).get("plays") or {}).get("allPlays")) or []
    for p in plays:
        who = ((p.get("matchup") or {}).get("pitcher" if pitcher else "batter") or {}).get("id")
        if who != pid:
            continue
        event = (p.get("result") or {}).get("event")
        for ev in p.get("playEvents") or []:
            hit = (ev.get("hitData") or {})
            c = hit.get("coordinates") or {}
            if c.get("coordX") is not None and c.get("coordY") is not None:
                spray.append({"x": round(c["coordX"], 1), "y": round(c["coordY"], 1), "e": event,
                              "ev": hit.get("launchSpeed"), "la": hit.get("launchAngle"), "d": hit.get("totalDistance")})
            if not ev.get("isPitch"):
                continue
            pd = ev.get("pitchData") or {}
            co = pd.get("coordinates") or {}
            if co.get("pX") is None or co.get("pZ") is None:
                continue
            det = ev.get("details") or {}
            code = ((det.get("call") or {}).get("code") or det.get("code") or "")[:1]
            if code == "W":
                code = "S"
            pitches.append({"x": round(co["pX"], 2), "z": round(co["pZ"], 2), "c": code,
                            "t": (det.get("type") or {}).get("code"), "s": pd.get("startSpeed")})
            if pd.get("strikeZoneTop"):
                tops.append(pd["strikeZoneTop"])
                bots.append(pd.get("strikeZoneBottom") or 1.5)
    zone = {"top": round(sum(tops) / len(tops), 2), "bot": round(sum(bots) / len(bots), 2)} if tops else None
    return {"spray": spray, "pitches": pitches, "zone": zone}


def game_charts(pid, game_pk, pitcher, fetch=None):
    """끝난 경기는 값이 안 바뀌므로 파일에 저장해두고 다시 받지 않음."""
    path = CACHE / "mlb_games" / f"{game_pk}_{pid}.json"
    c = load(path)
    if c is not None:
        return c
    try:
        out = parse_feed((fetch or _get_url)(FEED.format(game_pk)), pid, pitcher)
    except Exception as e:  # noqa: BLE001
        log("경기 위치 데이터 실패", game_pk, e)
        return None
    save(path, out)
    return out


def merge_charts(matches):
    """최근 경기들의 좌표를 합쳐 '최근 N경기' 그림용 데이터를 만듦."""
    spray, pitches, zone, n = [], [], None, 0
    for m in matches:
        ch = m.get("charts")
        if not ch:
            continue
        n += 1
        spray += ch.get("spray") or []
        pitches += ch.get("pitches") or []
        zone = zone or ch.get("zone")
    return {"spray": spray, "pitches": pitches[-600:], "zone": zone, "games": n}
