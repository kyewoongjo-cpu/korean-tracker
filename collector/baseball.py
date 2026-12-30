"""야구: MLB Stats API(statsapi.mlb.com, 키 없음). MLB + 마이너 전체 로스터에서 출생국가가 한국인 선수를 찾음."""
import requests

from . import baseball_extra as extra
from .calendar_rules import window_open
from .common import CACHE, DATA, OVERRIDES, is_korean, ko_name, load, log, now, save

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
    div_names = {}
    try:
        for d in j("divisions").get("divisions", []):
            div_names[d["id"]] = d.get("name") or d.get("nameShort")
    except Exception:  # noqa: BLE001
        pass
    div_ko = {
        "American League East": "아메리칸 동부", "American League Central": "아메리칸 중부", "American League West": "아메리칸 서부",
        "National League East": "내셔널 동부", "National League Central": "내셔널 중부", "National League West": "내셔널 서부",
    }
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
                did = (rec.get("division") or {}).get("id")
                dname = div_names.get(did) or (rec.get("division") or {}).get("name")
                dlabel = div_ko.get(dname, dname) if dname else lname
                for tr in rec.get("teamRecords", []):
                    lrk = tr.get("leagueRank") or tr.get("divisionRank") or "0"
                    drk = tr.get("divisionRank")
                    rows.append({"rank": int(lrk), "leagueRank": int(lrk),
                                 "divisionRank": int(drk) if drk and str(drk).isdigit() else drk,
                                 "teamId": tr["team"]["id"], "team": tr["team"]["name"],
                                 "played": tr.get("gamesPlayed"), "win": tr.get("wins"),
                                 "lose": tr.get("losses"), "pct": tr.get("winningPercentage"),
                                 "gb": tr.get("gamesBack"), "group": lname, "division": dlabel})
        if rows:
            key = "mlb" if sid == 1 else f"milb-{sid}"
            save(DATA / "standings" / f"{key}.json", {"league": {"key": key, "name": SPORTS.get(sid, str(sid))},
                                                      "updated": now(), "rows": rows})


LEVEL_RANK = {sid: idx for idx, sid in enumerate(SPORTS)}


def _fetch_career_all(pid, grp, pitcher, season):
    """MLB + 마이너 모든 레벨(1, 11~14, 16) yearByYear 수집 및 중복 제거."""
    raw = []
    seen_keys = set()
    for lv in SPORTS:
        try:
            r = j(f"people/{pid}/stats", {"stats": "yearByYear", "group": grp, "sportId": lv})
        except Exception as e:  # noqa: BLE001
            log("커리어 레벨 실패", pid, lv, e)
            continue
        for s in splits(r, "yearByYear"):
            sp_id = (s.get("sport") or {}).get("id") or lv
            team_name = (s.get("team") or {}).get("name")
            key = (s.get("season"), sp_id, team_name)
            if key in seen_keys:
                continue
            seen_keys.add(key)
            raw.append((sp_id, s))
    # 같은 (시즌, 레벨)에 팀별 기록이 있으면 팀 없는 합계(TOT) 줄은 중복이므로 제외
    has_team = {(s.get("season"), sp_id) for sp_id, s in raw if (s.get("team") or {}).get("name")}
    cleaned = [(sp_id, s) for sp_id, s in raw if (s.get("team") or {}).get("name") or (s.get("season"), sp_id) not in has_team]
    cleaned.sort(key=lambda x: (-int(str(x[1].get("season") or 0)[:4] or 0), LEVEL_RANK.get(x[0], 99)))
    career = [{"season": s.get("season"), "team": (s.get("team") or {}).get("name"),
               "level": SPORTS.get(sp_id, (s.get("sport") or {}).get("abbreviation")),
               **pick(s.get("stat", {}), pitcher)} for sp_id, s in cleaned]
    season_levels = {sp_id for sp_id, s in cleaned if s.get("season") == str(season) and sp_id in SPORTS}
    return career, season_levels


def fill_game_scores(matches):
    """gamePk 로 MLB Stats API /schedule 을 묶음 조회해 종료 경기 score [홈, 원정] 을 채움."""
    pks = sorted({m["gamePk"] for m in matches or [] if not m.get("upcoming") and m.get("gamePk") and not m.get("score")})
    if not pks:
        return 0
    scores = {}
    for k in range(0, len(pks), 100):
        chunk = pks[k:k + 100]
        try:
            res = j("schedule", {"gamePks": ",".join(str(x) for x in chunk)})
        except Exception as e:  # noqa: BLE001
            log("야구 점수 일괄 조회 실패", e)
            continue
        for day in res.get("dates", []):
            for g in day.get("games", []):
                ts = g.get("teams") or {}
                hs = (ts.get("home") or {}).get("score")
                as_ = (ts.get("away") or {}).get("score")
                if hs is not None and as_ is not None:
                    scores[g["gamePk"]] = (hs, as_, (ts.get("home") or {}).get("team", {}).get("name"),
                                           (ts.get("away") or {}).get("team", {}).get("name"))
    filled = 0
    for m in matches or []:
        sc = scores.get(m.get("gamePk"))
        if sc and not m.get("score"):
            m["score"] = [sc[0], sc[1]]
            if sc[2] and sc[3]:
                m["home"], m["away"] = sc[2], sc[3]
            filled += 1
    return filled


def run(cfg, only=None):
    """only: 선수 번호(int) 집합을 주면 전체 로스터 스캔 없이 그 선수들만 갱신(경기 직후용)."""
    season = cfg["season"]["baseball"]
    if not only and not window_open("baseball"):  # 트레이드 마감~시즌 종료: 기존 선수만 갱신
        only = {int(x["id"][1:]) for x in (load(DATA / "_summary_baseball.json", []) or [])} or None
    sport_ids = ",".join(str(s) for s in SPORTS)
    teams = j("teams", {"sportIds": sport_ids, "season": season}).get("teams", [])
    team_by_id = {t["id"]: t for t in teams}
    ids = set(OVERRIDES.get("include_ids", {}).get("baseball", []))
    if only:
        ids = set(only) | set(OVERRIDES.get("include_ids", {}).get("baseball", []))
    for idx_t, t in enumerate([] if only else teams, 1):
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
    wanted = set(OVERRIDES.get("include_ids", {}).get("baseball", []))
    kor = [p for p in people if is_korean(p.get("birthCountry")) or p["id"] in wanted]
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
        except Exception as e:  # noqa: BLE001
            log("선수 기록 실패", p.get("fullName"), e)
            cur = {}
        season_split = (splits(cur, "season") or [{}])[0].get("stat", {})
        career, yby_levels = _fetch_career_all(p["id"], grp, pitcher, season)
        # 올 시즌에 뛴 모든 레벨(메이저·마이너)의 경기를 합침
        levels = {sid} | yby_levels
        logs = [(sid, x) for x in splits(cur, "gameLog")]
        for lv in sorted(v for v in levels if v in SPORTS and v != sid):
            try:
                other = j(f"people/{p['id']}/stats", {"stats": "gameLog", "group": grp, "season": season, "sportId": lv})
                logs += [(lv, x) for x in splits(other, "gameLog")]
            except Exception as e:  # noqa: BLE001
                log("경기 기록 실패", p.get("fullName"), lv, e)
        matches, new_feeds = [], 0
        for lv, s in sorted(logs, key=lambda x: x[1].get("date", ""), reverse=True):
            mine, opp = (s.get("team") or {}).get("name"), (s.get("opponent") or {}).get("name")
            home = s.get("isHome")
            pk = (s.get("game") or {}).get("gamePk")
            row = {"date": s.get("date"), "competition": SPORTS.get(lv), "home": mine if home else opp,
                   "away": opp if home else mine, "win": s.get("isWin"), "status": "Final", "gamePk": pk,
                   "stats": pick(s.get("stat", {}), pitcher)}
            cached = pk and (CACHE / "mlb_games" / f"{pk}_{p['id']}.json").exists()
            if pk and (cached or new_feeds < 40):  # 처음 받는 경기는 한 번 실행에 선수당 40개까지(다음 실행에서 이어서)
                new_feeds += 0 if cached else 1
                charts = extra.game_charts(p["id"], pk, pitcher)
                if charts:
                    row["charts"] = charts
            matches.append(row)
        fill_game_scores(matches)
        try:
            if ct.get("id"):
                matches = extra.upcoming(j, ct["id"], sid, SPORTS.get(sid)) + matches
        except Exception as e:  # noqa: BLE001
            log("예정 경기 실패", p.get("fullName"), e)
        try:
            move_list = extra.moves(j, p["id"], season)
        except Exception as e:  # noqa: BLE001
            log("이동 기록 실패", p.get("fullName"), e)
            move_list = []
        league_key = "mlb" if sid == 1 else f"milb-{sid}"
        en = p.get("fullName")
        summary = {"id": pid, "sport": "baseball", "group": "mlb" if sid == 1 else "milb", "country": "USA",
                   "leagueKey": league_key, "leagueName": SPORTS.get(sid), "team": ct.get("name"),
                   "teamId": ct.get("id"), "parent": team.get("parentOrgName"), "pos": pos.get("abbreviation"),
                   "positionName": pos.get("name"), "number": p.get("primaryNumber"), "age": p.get("currentAge"),
                   "height": p.get("height"), "bats": (p.get("batSide") or {}).get("code"),
                   "throws": (p.get("pitchHand") or {}).get("code"), "photo": extra.headshot(p["id"]),
                   "name": ko_name(en, f"{p.get('lastName')} {p.get('firstName')}", pid=pid) or en,
                   "nameEn": en, "nameKnown": bool(ko_name(en, pid=pid)), "seen": now()}
        summaries.append(summary)
        old = load(DATA / "players" / f"{pid}.json", {}) or {}
        save(DATA / "players" / f"{pid}.json", {"info": summary, "season": pick(season_split, pitcher),
                                                "career": career, "matches": matches,
                                                "moves": move_list, "charts": extra.merge_charts(matches),
                                                "videosUpdated": old.get("videosUpdated"), "newsUpdated": old.get("newsUpdated"),
                                                "news": old.get("news"), "videos": old.get("videos")})
    standings(season, teams)
    if only:  # 일부만 갱신했으면 나머지 선수는 그대로 둠
        done = {x["id"] for x in summaries}
        summaries += [x for x in (load(DATA / "_summary_baseball.json", []) or []) if x["id"] not in done]
    save(DATA / "_summary_baseball.json", summaries)
