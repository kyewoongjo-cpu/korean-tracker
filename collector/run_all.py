"""전체 실행: 축구 → 야구 → 농구 → 뉴스/영상 → 색인(index.json). 한 부분이 실패해도 나머지는 계속."""
import datetime as dt
import os
import traceback

from .common import CACHE, DATA, OVERRIDES, ROOT, Budget, load, log, now, save
from . import baseball, basketball, breaker, calendar_rules, media, soccer, supplements, transfers


def standings_list():
    out = []
    for f in sorted((DATA / "standings").glob("*.json")):
        d = load(f, {}) or {}
        lg = d.get("league") or {}
        key = lg.get("key") or f.stem
        if not d.get("rows"):
            continue
        sport = "baseball" if key.startswith(("mlb", "milb")) else "basketball" if key in ("nba", "gl") else "soccer"
        out.append({"key": key, "name": lg.get("name") or key, "country": lg.get("country"), "sport": sport})
    return out


def build_index(cfg, status):
    players = []
    for sp in ("soccer", "baseball", "basketball"):
        players += load(DATA / f"_summary_{sp}.json", []) or []
    excl = set(OVERRIDES.get("exclude", []))
    players = [p for p in players if p["id"] not in excl]
    st_cache = {}
    for p in players:
        rows = st_cache.setdefault(p["leagueKey"], (load(DATA / "standings" / f"{p['leagueKey']}.json", {}) or {}).get("rows", []))
        me = next((r for r in rows if r.get("teamId") == p.get("teamId")), None)
        if me:
            same = [r for r in rows if r.get("group") == me.get("group")]
            p["teamRank"], p["teamCount"], p["teamGroup"] = me.get("rank"), len(same), me.get("group")
    unknown = [p["nameEn"] for p in players if not p.get("nameKnown")]
    save(DATA / "index.json", {"updated": now(), "status": status, "players": players,
                               "leagues": cfg.get("soccer_leagues", []), "unknownKoreanNames": unknown,
                               "repo": os.environ.get("GITHUB_REPOSITORY") or (load(DATA / "index.json", {}) or {}).get("repo") or cfg.get("repo"),
                               "liveLinks": cfg.get("live_links", {}),
                               "standingsList": standings_list(),
                               "transfers": (load(DATA / "transfers.json", {}) or {}).get("events", []),
                               "notices": calendar_rules.windows().get("notices", {})})
    log(f"색인 완료: 선수 {len(players)}명, 한글 이름 없는 선수 {len(unknown)}명")


def main():
    cfg = load(ROOT / "config" / "config.json")
    today = dt.date.today().isoformat()
    usage = load(CACHE / "usage.json", {}) or {}
    if usage.get("date") != today:
        usage = {"date": today, "soccer": 0}
    daily = int(os.environ.get("API_FOOTBALL_DAILY_BUDGET") or cfg["soccer_daily_budget"])
    budget = Budget(max(0, daily - usage["soccer"]))
    status = {}
    steps = (("soccer", lambda: soccer.run(cfg, budget)), ("baseball", lambda: baseball.run(cfg)),
             ("basketball", lambda: basketball.run(cfg)), ("extra", lambda: supplements.run(cfg)),
             ("transfers", lambda: (supplements.fetch_wikidata("baseball"), supplements.fetch_wikidata("basketball"), transfers.run())),
             ("media", lambda: media.run(cfg)))
    for name, fn in steps:
        if not breaker.allowed(name, cfg):  # 꺼두었거나 에러로 쉬는 중이면 호출하지 않음
            old = (load(DATA / "index.json", {}) or {}).get("status", {}).get(name, {})
            status[name] = {"ok": True, "skipped": True, "at": now(),
                            "lastOk": old.get("at") if old.get("ok") and not old.get("skipped") else old.get("lastOk")}
            continue
        try:
            fn()
            breaker.ok(name)
            status[name] = {"ok": True, "at": now()}
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            breaker.fail(name, e)
            old = (load(DATA / "index.json", {}) or {}).get("status", {}).get(name, {})
            status[name] = {"ok": False, "error": str(e)[:300], "at": now(), "lastOk": old.get("at") if old.get("ok") else old.get("lastOk")}
    usage["soccer"] += budget.used
    save(CACHE / "usage.json", usage)
    build_index(cfg, status)
    failed = [k for k, v in status.items() if not v["ok"]]
    if failed:
        log("실패한 단계:", failed)


if __name__ == "__main__":
    main()
