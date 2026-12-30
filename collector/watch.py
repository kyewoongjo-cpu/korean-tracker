"""경기가 끝난 직후 빠른 갱신(30분마다 실행).
야구: MLB 일정 1번 조회 → 새로 끝난 경기가 있는 팀의 선수만 갱신.
농구: NBA 실시간 점수판 → 끝난 경기가 있으면 농구만 갱신(G리그는 점수판에 없어 하루 4번 전체 갱신으로 처리).
축구: 무료 데이터로는 이번 시즌 경기를 알 수 없어서 제외(전체 갱신 때 처리)."""
import datetime as dt
import traceback

from . import baseball, basketball, espn_bb, media, run_all, supplements, transfers
from .common import CACHE, DATA, ROOT, load, log, now, save


def finished_baseball(sched, players, done):
    """새로 끝난 경기와 관련된 선수 번호, 처리한 경기 번호."""
    by_team = {}
    for p in players:
        if p.get("sport") == "baseball":
            by_team.setdefault(p.get("teamId"), set()).add(int(p["id"][1:]))
    ids, games = set(), []
    for day in sched.get("dates", []):
        for g in day.get("games", []):
            if (g.get("status") or {}).get("abstractGameState") != "Final" or g.get("gamePk") in done:
                continue
            hit = set()
            for side in ("home", "away"):
                hit |= by_team.get((((g.get("teams") or {}).get(side) or {}).get("team") or {}).get("id"), set())
            if hit:
                ids |= hit
                games.append(g["gamePk"])
    return ids, games


HOURS = {"soccer": 2.0, "baseball": 3.0, "basketball": 2.0}  # 경기 시작 후 끝났다고 볼 시간


def due_games(players, done, at=None, loader=None):
    """저장해둔 예정 경기 중 끝났을 시간이 지난 것 (종목, 선수번호, 경기키)."""
    at = at or dt.datetime.now(dt.timezone.utc)
    loader = loader or (lambda pid: load(DATA / "players" / f"{pid}.json", {}) or {})
    out = []
    for p in players:
        for m in loader(p["id"]).get("matches", []):
            if not m.get("upcoming") or not m.get("date"):
                continue
            try:
                start = dt.datetime.fromisoformat(str(m["date"]).replace("Z", "+00:00"))
            except ValueError:
                continue
            if start.tzinfo is None:
                start = start.replace(tzinfo=dt.timezone.utc)
            key = f"{p['id']}|{m['date']}"
            if key not in done and dt.timedelta(hours=HOURS.get(p["sport"], 3)) <= at - start < dt.timedelta(days=3):
                out.append((p["sport"], p["id"], key))
    return out


def main():
    cfg = load(ROOT / "config" / "config.json")
    idx = load(DATA / "index.json", {}) or {}
    players = idx.get("players", [])
    state = load(CACHE / "watch.json", {}) or {}
    done_mlb, done_nba = state.get("mlb", []), state.get("nba", [])
    done_espn_gl = state.get("espn_gl", [])
    changed = False
    seen = state.get("due", [])
    due = due_games(players, set(seen))
    sports = {d[0] for d in due}
    try:
        if "soccer" in sports:
            supplements.soccer(cfg)
        if "basketball" in sports:
            basketball.run(cfg)
            supplements.basketball(cfg)
        if "baseball" in sports:
            baseball.run(cfg, only={int(d[1][1:]) for d in due if d[0] == "baseball" and d[1].startswith("b")})
        if due:
            seen = (seen + [d[2] for d in due])[-500:]
            changed = True
    except Exception:  # noqa: BLE001
        traceback.print_exc()
    try:
        today = dt.datetime.now(dt.timezone.utc).date()
        sched = baseball.j("schedule", {"sportId": ",".join(str(s) for s in baseball.SPORTS),
                                        "startDate": (today - dt.timedelta(days=1)).isoformat(), "endDate": today.isoformat()})
        ids, games = finished_baseball(sched, players, set(done_mlb))
        if ids:
            log("끝난 야구 경기", len(games), "→ 선수", len(ids), "명 갱신")
            baseball.run(cfg, only=ids)
            done_mlb = (done_mlb + games)[-500:]
            changed = True
    except Exception:  # noqa: BLE001
        traceback.print_exc()
    try:
        teams = {p.get("teamId") for p in players if p.get("sport") == "basketball" and p.get("leagueKey") == "nba"}
        if teams:
            from nba_api.live.nba.endpoints import scoreboard  # noqa: PLC0415
            games = scoreboard.ScoreBoard().get_dict()["scoreboard"]["games"]
            new = [g["gameId"] for g in games if g.get("gameStatus") == 3 and g["gameId"] not in done_nba
                   and {g["homeTeam"]["teamId"], g["awayTeam"]["teamId"]} & teams]
            if new:
                basketball.run(cfg)
                done_nba = (done_nba + new)[-200:]
                changed = True
    except Exception:  # noqa: BLE001
        traceback.print_exc()
    try:  # G리그: stats.nba.com 이 막히는 GitHub Actions 에서도 작동하는 ESPN 백업
        gl_changed, done_espn_gl = espn_bb.sync_gl(days=2, done_ids=done_espn_gl, update_standings=False)
        if gl_changed:
            changed = True
    except Exception:  # noqa: BLE001
        traceback.print_exc()
    if changed:
        try:
            media.run(cfg)
        except Exception:  # noqa: BLE001
            traceback.print_exc()
        transfers.run()
        run_all.build_index(cfg, idx.get("status", {}))
        save(CACHE / "watch.json", {"mlb": done_mlb, "nba": done_nba, "espn_gl": done_espn_gl, "due": seen, "at": now()})
    else:
        log("새로 끝난 경기 없음")


if __name__ == "__main__":
    main()
