"""축구: API-Football(api-sports.io) v3 수집기.
- 순위표로 팀 목록을 얻고, 팀별 선수(/players)에서 국적이 한국인 선수만 추출.
- 하루 호출 예산 안에서 '가장 오래 안 본 팀부터' 순환 스캔.
"""
import os
import re
import time

from .calendar_rules import window_open
from .common import (CACHE, DATA, Budget, age_hours, is_korean, ko_name, load, log, now, save, http_json)

BASE = "https://v3.football.api-sports.io"
POS = {"Goalkeeper": "GK", "Defender": "DF", "Midfielder": "MF", "Attacker": "FW"}
FIN = {"FT", "AET", "PEN"}


class BudgetExhausted(Exception):
    pass


class PageLimitReached(Exception):
    pass


class AccountSuspended(RuntimeError):
    """계정 정지 상태: 더 호출하지 않고 바로 멈춤."""


_PAGE_CAP = None


def api(path, params, budget, _retry=True):
    key = os.environ.get("API_FOOTBALL_KEY")
    if not key:
        raise RuntimeError("API_FOOTBALL_KEY 가 설정되지 않았어요")
    if not budget.use():
        raise BudgetExhausted()
    # 무료 요금제는 분당 10회 제한 → 기본 6.5초 간격. 유료(Pro)는 .env 에서 API_FOOTBALL_MIN_INTERVAL=0.3 처럼 줄여도 됨
    time.sleep(float(os.environ.get("API_FOOTBALL_MIN_INTERVAL") or "6.5"))
    j = http_json(f"{BASE}/{path}", params=params, headers={"x-apisports-key": key})
    err = j.get("errors")
    if err:  # 정상이면 [] 또는 {}
        es = str(err).lower()
        if "suspended" in es:
            raise AccountSuspended(f"API 오류({path}): {err}")
        if "ratelimit" in es and _retry:
            log("분당 속도 제한 감지 → 62초 대기 후 재시도:", path, err)
            time.sleep(62)
            return api(path, params, budget, _retry=False)
        if "page parameter" in es or "maximum value" in es:
            raise PageLimitReached(str(err))
        if any(w in es for w in ("ratelimit", "requests", "limit")):
            log("API 호출 한도 중단:", path, err)
            raise BudgetExhausted()
        raise RuntimeError(f"API 오류({path}): {err}")
    return j


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def i(x):
    try:
        return int(x)
    except (TypeError, ValueError):
        return 0


def fetch_standings(lg, season, budget):
    j = api("standings", {"league": lg["id"], "season": season}, budget)
    resp = j.get("response") or []
    rows = []
    groups = resp[0]["league"].get("standings", []) if resp else []
    for grp in groups:
        for t in grp:
            a = t.get("all") or {}
            rows.append({"rank": t.get("rank"), "teamId": t["team"]["id"], "team": t["team"]["name"],
                         "played": a.get("played"), "win": a.get("win"), "draw": a.get("draw"),
                         "lose": a.get("lose"), "points": t.get("points"), "gd": t.get("goalsDiff"),
                         "group": t.get("group")})
    return rows


def scan_team(team_id, season, budget):
    global _PAGE_CAP
    out, page = [], 1
    while True:
        try:
            j = api("players", {"team": team_id, "season": season, "page": page}, budget)
        except PageLimitReached as e:
            _PAGE_CAP = max(1, page - 1)
            log(f"플랜 페이지 제한 감지(최대 {_PAGE_CAP}페이지까지 조회):", e)
            break
        for e in j.get("response", []):
            if is_korean((e.get("player") or {}).get("nationality")):
                out.append(e)
        total = i((j.get("paging") or {}).get("total")) or 1
        if _PAGE_CAP:
            total = min(total, _PAGE_CAP)
        if page >= total:
            break
        page += 1
    return out


def agg(stats):
    rows, tot = [], dict(games=0, minutes=0, goals=0, assists=0, shots=0, shotsOn=0, passes=0,
                         keyPasses=0, tackles=0, interceptions=0, dribblesWon=0, fouls=0, yellow=0, red=0)
    rsum = rw = 0
    for s in stats:
        g, go, sh = s.get("games") or {}, s.get("goals") or {}, s.get("shots") or {}
        pa, ta, dr = s.get("passes") or {}, s.get("tackles") or {}, s.get("dribbles") or {}
        fo, ca = s.get("fouls") or {}, s.get("cards") or {}
        r = {"competition": (s.get("league") or {}).get("name"), "team": (s.get("team") or {}).get("name"),
             "games": i(g.get("appearences")), "minutes": i(g.get("minutes")), "rating": num(g.get("rating")),
             "goals": i(go.get("total")), "assists": i(go.get("assists")), "shots": i(sh.get("total")),
             "shotsOn": i(sh.get("on")), "passes": i(pa.get("total")), "keyPasses": i(pa.get("key")),
             "tackles": i(ta.get("total")), "interceptions": i(ta.get("interceptions")),
             "dribblesWon": i(dr.get("success")), "fouls": i(fo.get("committed")),
             "yellow": i(ca.get("yellow")), "red": i(ca.get("red"))}
        rows.append(r)
        for k in tot:
            tot[k] += r.get(k, 0)
        if r["rating"] and r["games"]:
            rsum += r["rating"] * r["games"]
            rw += r["games"]
    tot["rating"] = round(rsum / rw, 2) if rw else None
    return rows, tot


def make_record(e, lg, team_name, team_id):
    p, stats = e["player"], e.get("statistics") or []
    mine = [s for s in stats if (s.get("team") or {}).get("id") == team_id] or stats
    comps, total = agg(mine)
    first = (mine[0].get("games") if mine else None) or {}
    en = f"{p.get('firstname') or ''} {p.get('lastname') or ''}".strip() or p.get("name")
    h = re.sub(r"\D", "", str(p.get("height") or ""))
    pid = f"s{p['id']}"
    ko = ko_name(en, f"{p.get('lastname') or ''} {p.get('firstname') or ''}", p.get("name"), pid=pid)
    summary = {"id": pid, "sport": "soccer", "group": lg["region"], "country": lg["country"],
               "leagueKey": lg["key"], "leagueName": lg["name"], "tier": lg["tier"], "team": team_name,
               "teamId": team_id, "pos": POS.get(first.get("position"), first.get("position")),
               "number": first.get("number"), "age": p.get("age"), "height": int(h) if h else None,
               "photo": p.get("photo"), "name": ko or en, "nameEn": en, "nameKnown": bool(ko),
               "seen": now()}
    return summary, {"competitions": comps, "total": total}


def stat_row(s):
    g, sh, go = s.get("games") or {}, s.get("shots") or {}, s.get("goals") or {}
    pa, ta, du = s.get("passes") or {}, s.get("tackles") or {}, s.get("duels") or {}
    dr, fo, ca = s.get("dribbles") or {}, s.get("fouls") or {}, s.get("cards") or {}
    return {"minutes": i(g.get("minutes")), "rating": num(g.get("rating")), "position": g.get("position"),
            "goals": i(go.get("total")), "assists": i(go.get("assists")), "shots": i(sh.get("total")),
            "shotsOn": i(sh.get("on")), "passes": i(pa.get("total")), "keyPasses": i(pa.get("key")),
            "passAccuracy": pa.get("accuracy"), "tackles": i(ta.get("total")),
            "interceptions": i(ta.get("interceptions")), "duelsWon": i(du.get("won")),
            "dribblesWon": i(dr.get("success")), "foulsCommitted": i(fo.get("committed")),
            "yellow": i(ca.get("yellow")), "red": i(ca.get("red"))}


def fixture_stats(fid, budget):
    path = CACHE / "fx" / f"{fid}.json"
    c = load(path)
    if c is not None:
        return c
    j = api("fixtures/players", {"fixture": fid}, budget)
    out = {}
    for tb in j.get("response", []):
        for pl in tb.get("players", []):
            st = (pl.get("statistics") or [{}])[0]
            out[str(pl["player"]["id"])] = stat_row(st)
    save(path, out)
    return out


def fetch_matches(team_id, season, pid, budget, n=8):
    out = []
    all_fx = api("fixtures", {"team": team_id, "season": season}, budget).get("response", [])
    upcoming = sorted([f for f in all_fx if f["fixture"]["status"]["short"] not in FIN],
                      key=lambda f: f["fixture"]["date"])[:8]
    finished = sorted([f for f in all_fx if f["fixture"]["status"]["short"] in FIN],
                      key=lambda f: f["fixture"]["date"], reverse=True)[:n]
    for f in upcoming + finished:
        row = {"date": f["fixture"]["date"], "competition": f["league"]["name"],
               "home": f["teams"]["home"]["name"], "away": f["teams"]["away"]["name"],
               "score": [f["goals"]["home"], f["goals"]["away"]], "status": f["fixture"]["status"]["short"]}
        if row["status"] not in FIN:
            row["upcoming"] = True
        if row["status"] in FIN:
            row["stats"] = fixture_stats(f["fixture"]["id"], budget).get(pid[1:])
        out.append(row)
    return sorted(out, key=lambda r: r["date"], reverse=True)


def fetch_career(player_api_id, season, budget, years=4):
    out = []
    for y in range(season - 1, season - 1 - years, -1):
        try:
            j = api("players", {"id": player_api_id, "season": y}, budget)
        except (BudgetExhausted, AccountSuspended):
            raise
        except RuntimeError as e:
            log("커리어 연도 건너뜀", player_api_id, y, e)
            continue
        for e in j.get("response", []):
            for s in e.get("statistics", []):
                g, go = s.get("games") or {}, s.get("goals") or {}
                out.append({"season": f"{str(y)[2:]}/{str(y + 1)[2:]}", "team": (s.get("team") or {}).get("name"),
                            "competition": (s.get("league") or {}).get("name"), "games": i(g.get("appearences")),
                            "minutes": i(g.get("minutes")), "rating": num(g.get("rating")),
                            "goals": i(go.get("total")), "assists": i(go.get("assists")),
                            "national": is_national((s.get("team") or {}).get("name"))})
    return out


def is_national(team):
    t = str(team or "")
    return bool(re.match(r"^(south korea|korea republic|korea)( u\d\d)?$", t, re.I))


def resolve_team(transfers, cutoff):
    """이적 기록에서 기준일 현재 소속팀과 임대 여부를 판단."""
    past = sorted([t for t in transfers if t.get("date") and t["date"] <= cutoff], key=lambda t: t["date"], reverse=True)
    if not past:
        return None
    t = past[0]
    kind = str(t.get("type") or "").lower()
    team_in = (t.get("teams") or {}).get("in") or {}
    team_out = (t.get("teams") or {}).get("out") or {}
    on_loan = "loan" in kind and not any(w in kind for w in ("back", "return", "end"))
    loan = {"status": "out", "parent": team_out.get("name"), "to": team_in.get("name"), "since": t["date"]} if on_loan else None
    return {"team": team_in, "loan": loan}


def apply_transfers(rec, season, cfg):
    """임대·이적을 선수 요약에 반영. 데이터 시즌보다 미래의 이적은 섞지 않음."""
    if not rec.get("transfers"):
        return
    cutoff = min(now()[:10], f"{season + 1}-06-30")
    res = resolve_team(rec["transfers"], cutoff)
    if not res or not res["team"].get("id"):
        return
    s = rec["summary"]
    s["loan"] = res["loan"]
    if res["team"]["id"] == s.get("teamId"):
        return
    s["team"], s["teamId"] = res["team"].get("name"), res["team"]["id"]
    for lg in cfg["soccer_leagues"]:
        st = load(DATA / "standings" / f"{lg['key']}.json", {}) or {}
        if any(r.get("teamId") == s["teamId"] for r in st.get("rows", [])):
            s.update({"leagueKey": lg["key"], "leagueName": lg["name"], "country": lg["country"],
                      "group": lg["region"], "tier": lg["tier"]})
            return
    s["leagueKey"], s["leagueName"] = None, "리그 정보 없음"


def refresh_player(pid, rec, season, budget, cfg):
    """경기(6시간마다)와 커리어(주 1회)를 갱신. 처음 발견된 선수도 바로 채움."""
    if age_hours(rec.get("transfersUpdated")) >= 24 * 7:  # 임대·이적 확인(주 1회, 1번 호출)
        try:
            res = api("transfers", {"player": int(pid[1:])}, budget).get("response", [])
            rec["transfers"] = (res[0].get("transfers") if res else []) or []
            rec["transfersUpdated"] = now()
        except (BudgetExhausted, AccountSuspended):
            raise
        except RuntimeError as e:
            log("이적 기록 실패", pid, e)
    apply_transfers(rec, season, cfg)
    tid = rec["summary"]["teamId"]
    if age_hours(rec.get("matchesUpdated")) >= cfg.get("match_refresh_hours", 6):
        rec["matches"] = fetch_matches(tid, season, pid, budget)
        rec["matchesUpdated"] = now()
    if budget.left > 30 and age_hours(rec.get("careerUpdated")) >= 24 * 7:
        rec["career"] = fetch_career(int(pid[1:]), season, budget)
        rec["careerUpdated"] = now()


def write_outputs(known):
    # API-Football 결과만 쓸 때 보완 소스(위키데이터 w*, football-data.org f*) 선수가 사라지지 않게 유지
    prev_summary = load(DATA / "_summary_soccer.json", []) or []
    extras = [r for r in prev_summary if r.get("id") and r["id"] not in known]
    save(DATA / "_summary_soccer.json", [r["summary"] for r in known.values()] + extras)
    for pid, r in known.items():
        path = DATA / "players" / f"{pid}.json"
        old = load(path, {}) or {}
        save(path, {"info": r["summary"], "season": r.get("season"), "career": r.get("career", []),
                    "matches": r.get("matches", []), "news": old.get("news"), "videos": old.get("videos"),
                    "videosUpdated": old.get("videosUpdated"), "newsUpdated": old.get("newsUpdated")})


DISABLED_FILE = CACHE / "soccer_disabled.json"


def run(cfg, budget):
    season = cfg["season"]["soccer"]
    known = load(DATA / "_soccer_known.json", {}) or {}
    scan = load(CACHE / "soccer_scan.json", {}) or {}
    teams = {}
    did_work = False
    suspended = False
    try:
        for lg in cfg["soccer_leagues"]:
            sp = DATA / "standings" / f"{lg['key']}.json"
            old = load(sp)
            if old and old.get("rows") and age_hours(old.get("updated")) < cfg.get("standings_refresh_hours", 12):
                rows = old["rows"]
            else:
                try:
                    rows = fetch_standings(lg, season, budget)
                    save(sp, {"league": lg, "updated": now(), "rows": rows})
                    did_work = True
                except (BudgetExhausted, AccountSuspended):
                    raise
                except Exception as e:  # noqa: BLE001
                    log("순위 실패", lg["key"], e)
                    rows = (old or {}).get("rows", [])
            for r in rows:
                teams[r["teamId"]] = (lg, r["team"])
        # 1) 이미 찾은 선수: 경기/커리어 갱신
        for pid, rec in known.items():
            before = (rec.get("transfersUpdated"), rec.get("matchesUpdated"), rec.get("careerUpdated"))
            refresh_player(pid, rec, season, budget, cfg)
            after = (rec.get("transfersUpdated"), rec.get("matchesUpdated"), rec.get("careerUpdated"))
            if after != before:
                did_work = True
            save(DATA / "_soccer_known.json", known)
        # 2) 로스터 스캔: 오래된 팀부터, 같은 조건이면 1부 리그(tier=1)부터
        order = sorted(teams, key=lambda t: (scan.get(str(t), ""), teams[t][0]["tier"]))
        for tid in order:
            if age_hours(scan.get(str(tid))) < cfg.get("rescan_hours", 72):
                continue
            lg, tname = teams[tid]
            if known and not window_open("soccer", lg["country"]):
                continue  # 이적시장이 닫혀 있으면 로스터를 새로 훑지 않음(기존 선수 기록은 위에서 갱신)
            found = scan_team(tid, season, budget)
            did_work = True
            ids = set()
            for e in found:
                summary, seasonstats = make_record(e, lg, tname, tid)
                summary["seasonYear"] = f"{str(season)[2:]}/{str(season + 1)[2:]}"
                ids.add(summary["id"])
                prev = known.get(summary["id"], {})
                prev.update({"summary": summary, "season": seasonstats, "scanTeamId": tid})
                known[summary["id"]] = prev
                log("한국 선수 발견:", summary["name"], "-", tname)
                refresh_player(summary["id"], known[summary["id"]], season, budget, cfg)
            for pid in [p for p, r in known.items() if r.get("scanTeamId", r["summary"]["teamId"]) == tid and p not in ids]:
                del known[pid]
            scan[str(tid)] = now()
            save(CACHE / "soccer_scan.json", scan)
            save(DATA / "_soccer_known.json", known)
    except AccountSuspended as e:
        suspended = True
        save(DISABLED_FILE, {"suspended": True, "at": now(), "reason": str(e)[:200]})
        log("API-Football 계정 정지 감지 → 이후 자동 호출 중단:", e)
        raise
    except BudgetExhausted:
        log("오늘 호출 예산을 다 써서 멈춤 - 다음 실행에서 이어서 진행")
    finally:
        if did_work and not suspended:
            for rec in known.values():
                apply_transfers(rec, season, cfg)
            save(DATA / "_soccer_known.json", known)
            write_outputs(known)
