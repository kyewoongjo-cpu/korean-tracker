"""야구: MLB Stats API(statsapi.mlb.com, 키 없음). MLB + 마이너 전체 로스터에서 출생국가가 한국인 선수를 찾음."""
import requests

from .common import DATA, OVERRIDES, is_korean, ko_name, load, log, now, save

BASE = "https://statsapi.mlb.com/api/v1"
SPORTS = {1: "MLB", 11: "트리플A", 12: "더블A", 13: "하이A", 14: "싱글A", 16: "루키"}
_SESSION = requests.Session()


def j(path, params=None):
    import time  # noqa: PLC0415

    last = None
    for i in range(3):
        try:
            r = _SESSION.get(f"{BASE}/{path}", params=params, timeout=30)
            if r.status_code == 429:
                time.sleep(3 * (i + 1))
                continue
            r.raise_for_status()
            return r.json()
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(1.0 * (i + 1))
    raise RuntimeError(f"요청 실패: {BASE}/{path} ({last})")


def splits(resp, kind):
    for s in resp.get("stats", []):
        if (s.get("type") or {}).get("displayName") == kind:
            return s.get("splits", [])
    return []


H_KEYS = ["gamesPlayed", "atBats", "hits", "homeRuns", "rbi", "runs", "baseOnBalls", "strikeOuts",
          "stolenBases", "avg", "obp", "slg", "ops"]
P_KEYS = ["gamesPlayed", "inningsPitched", "era", "whip", "strikeOuts", "baseOnBalls", "hits", "earnedRuns",
          "wins", "losses", "saves", "holds"]


def pick(stat, pitcher):
    return {k: stat.get(k) for k in (P_KEYS if pitcher else H_KEYS) if k in stat}


def standings(season, teams):
    by_sport = {}
    for t in teams:
        by_sport.setdefault(t["sport"]["id"], {})[t["league"]["id"]] = t["league"].get("name")
    for sid, leagues in by_sport.items():
        rows = []
        for lid, lname in leagues.items():
            try:
                res = j("standings", {"leagueId": lid, "season": season})
            except Exception as e:  # noqa: BLE001
                log("순위 실패", sid, lid, e)
                continue
            for rec in res.get("records", []):
                for tr in rec.get("teamRecords", []):
                    rk = tr.get("leagueRank") or tr.get("divisionRank") or "0"
                    rows.append({"rank": int(rk), "divisionRank": tr.get("divisionRank"), "teamId": tr["team"]["id"],
                                 "team": tr["team"]["name"], "played": tr.get("gamesPlayed"), "win": tr.get("wins"),
                                 "lose": tr.get("losses"), "pct": tr.get("winningPercentage"),
                                 "gb": tr.get("gamesBack"), "group": lname})
        if rows:
            key = "mlb" if sid == 1 else f"milb-{sid}"
            save(DATA / "standings" / f"{key}.json", {"league": {"key": key, "name": SPORTS.get(sid, str(sid))},
                                                      "updated": now(), "rows": rows})


def run(cfg):
    season = cfg["season"]["baseball"]
    sport_ids = ",".join(str(s) for s in SPORTS)
    teams = j("teams", {"sportIds": sport_ids, "season": season}).get("teams", [])
    team_by_id = {t["id"]: t for t in teams}
    ids = set(OVERRIDES.get("include_ids", {}).get("baseball", []))
    for idx_t, t in enumerate(teams, 1):
        for rt in ("fullRoster", "active"):
            try:
                for r in j(f"teams/{t['id']}/roster", {"rosterType": rt}).get("roster", []):
                    ids.add(r["person"]["id"])
                break
            except Exception:  # noqa: BLE001
                continue
        if idx_t % 50 == 0 or idx_t == len(teams):
            log(f"야구 로스터 스캔 {idx_t}/{len(teams)}팀 (누적 {len(ids)}명)")
    ids = sorted(ids)
    people = []
    for k in range(0, len(ids), 200):
        chunk = ids[k:k + 200]
        people += j("people", {"personIds": ",".join(str(x) for x in chunk), "hydrate": "currentTeam"}).get("people", [])
    kor = [p for p in people if is_korean(p.get("birthCountry"))]
    log(f"야구: 로스터 {len(ids)}명 중 한국 출생 {len(kor)}명")
    summaries = []
    for p in kor:
        pid = f"b{p['id']}"
        ct = (p.get("currentTeam") or {})
        team = team_by_id.get(ct.get("id"), {})
        sid = (team.get("sport") or {}).get("id", 1)
        pos = (p.get("primaryPosition") or {})
        pitcher = pos.get("type") == "Pitcher" or pos.get("abbreviation") == "P"
        grp = "pitching" if pitcher else "hitting"
        try:
            cur = j(f"people/{p['id']}/stats", {"stats": "season,gameLog", "group": grp, "season": season, "sportId": sid})
            yby = j(f"people/{p['id']}/stats", {"stats": "yearByYear", "group": grp})
        except Exception as e:  # noqa: BLE001
            log("선수 기록 실패", p.get("fullName"), e)
            cur, yby = {}, {}
        season_split = (splits(cur, "season") or [{}])[0].get("stat", {})
        career = [{"season": s.get("season"), "team": (s.get("team") or {}).get("name"),
                   "level": SPORTS.get((s.get("sport") or {}).get("id"), (s.get("sport") or {}).get("abbreviation")),
                   **pick(s.get("stat", {}), pitcher)} for s in splits(yby, "yearByYear")]
        matches = []
        for s in sorted(splits(cur, "gameLog"), key=lambda x: x.get("date", ""), reverse=True)[:10]:
            mine, opp = (s.get("team") or {}).get("name"), (s.get("opponent") or {}).get("name")
            home = s.get("isHome")
            matches.append({"date": s.get("date"), "competition": SPORTS.get(sid), "home": mine if home else opp,
                            "away": opp if home else mine, "win": s.get("isWin"), "stats": pick(s.get("stat", {}), pitcher)})
        league_key = "mlb" if sid == 1 else f"milb-{sid}"
        en = p.get("fullName")
        summary = {"id": pid, "sport": "baseball", "group": "mlb" if sid == 1 else "milb", "country": "USA",
                   "leagueKey": league_key, "leagueName": SPORTS.get(sid), "team": ct.get("name"),
                   "teamId": ct.get("id"), "parent": team.get("parentOrgName"), "pos": pos.get("abbreviation"),
                   "positionName": pos.get("name"), "number": p.get("primaryNumber"), "age": p.get("currentAge"),
                   "height": p.get("height"), "bats": (p.get("batSide") or {}).get("code"),
                   "throws": (p.get("pitchHand") or {}).get("code"), "photo": None,
                   "name": ko_name(en, f"{p.get('lastName')} {p.get('firstName')}", pid=pid) or en,
                   "nameEn": en, "nameKnown": bool(ko_name(en, pid=pid)), "seen": now()}
        summaries.append(summary)
        from .common import load  # 뉴스/영상 보존
        old = load(DATA / "players" / f"{pid}.json", {}) or {}
        save(DATA / "players" / f"{pid}.json", {"info": summary, "season": pick(season_split, pitcher),
                                                "career": career, "matches": matches,
                                                "news": old.get("news"), "videos": old.get("videos")})
    standings(season, teams)
    save(DATA / "_summary_baseball.json", summaries)
