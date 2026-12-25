"""네트워크 없이 도는 테스트: 가짜 API 응답으로 수집 → 저장 → 색인까지 흐름을 확인한다.
실행: python tests/test_offline.py   (프로젝트 폴더에서)"""
import shutil, sys, tempfile, pathlib, json

src = pathlib.Path(__file__).resolve().parent.parent
tmp = pathlib.Path(tempfile.mkdtemp()) / "proj"
shutil.copytree(src, tmp, ignore=shutil.ignore_patterns("cache", "web", "__pycache__", ".git"))
(tmp / "cache").mkdir(); (tmp / "web" / "data").mkdir(parents=True)
sys.path.insert(0, str(tmp))

from collector import common, soccer, baseball, run_all  # noqa: E402

# 1) 국적 판별
for n, want in [("South Korea", True), ("South-Korea", True), ("Korea Republic", True), ("대한민국", True),
                ("North Korea", False), ("Japan", False), (None, False)]:
    assert common.is_korean(n) == want, n
print("✓ 국적 판별")

# 2) 축구 (가짜 API)
def fake_api(path, params, budget):
    if not budget.use():
        raise soccer.BudgetExhausted()
    if path == "standings":
        return {"response": [{"league": {"standings": [[
            {"rank": 1, "team": {"id": 9, "name": "Real Madrid"}, "points": 30, "goalsDiff": 20, "all": {"played": 12, "win": 10, "draw": 0, "lose": 2}},
            {"rank": 3, "team": {"id": 530, "name": "Atletico Madrid"}, "points": 25, "goalsDiff": 10, "all": {"played": 12, "win": 8, "draw": 1, "lose": 3}}]]}}]}
    if path == "players" and "team" in params:
        if params["team"] != 530:
            return {"response": [], "paging": {"current": 1, "total": 1}}
        mk = lambda pid, nat, f, l: {"player": {"id": pid, "firstname": f, "lastname": l, "name": f[0] + ". " + l, "age": 25, "height": "173 cm", "nationality": nat, "photo": "x"},
              "statistics": [{"team": {"id": 530, "name": "Atletico Madrid"}, "league": {"name": "La Liga"}, "games": {"appearences": 15, "minutes": 909, "rating": "7.06", "position": "Midfielder", "number": 7}, "goals": {"total": 2, "assists": 1}, "shots": {"total": 10, "on": 5}, "passes": {"total": 400, "key": 12}, "tackles": {"total": 9, "interceptions": 4}, "dribbles": {"success": 11}, "fouls": {"committed": 8}, "cards": {"yellow": 1, "red": 0}}]}
        return {"response": [mk(1, "South Korea", "Kang-in", "Lee"), mk(2, "Spain", "Juan", "Perez")], "paging": {"current": 1, "total": 1}}
    if path == "players":  # 커리어
        return {"response": [{"statistics": [{"team": {"name": "PSG"}, "league": {"name": "Ligue 1"}, "games": {"appearences": 36, "minutes": 2086, "rating": "7.15"}, "goals": {"total": 5, "assists": 5}}]}]}
    if path == "fixtures":
        st = "NS" if "next" in params else "FT"
        return {"response": [{"fixture": {"id": 77 if st == "FT" else 78, "date": "2026-11-09T20:00:00+00:00", "status": {"short": st}}, "league": {"name": "La Liga"},
                              "teams": {"home": {"name": "Atletico Madrid"}, "away": {"name": "Barcelona"}}, "goals": {"home": 1, "away": 2}}]}
    if path == "fixtures/players":
        return {"response": [{"players": [{"player": {"id": 1}, "statistics": [{"games": {"minutes": 60, "rating": "6.9"}, "shots": {"total": 1, "on": 1}, "passes": {"total": 19, "key": 1, "accuracy": "17"}, "goals": {}, "tackles": {}, "duels": {}, "dribbles": {}, "fouls": {}, "cards": {}}]}]}]}
    if path == "transfers":
        return {"response": []}
    raise AssertionError(path)

soccer.api = fake_api
cfg = common.load(tmp / "config" / "config.json")
cfg["soccer_leagues"] = [l for l in cfg["soccer_leagues"] if l["key"] == "la"]
soccer.run(cfg, common.Budget(200))
d = common.load(tmp / "web" / "data" / "players" / "s1.json")
assert d["info"]["name"] == "이강인" and d["info"]["team"] == "Atletico Madrid", d["info"]
assert d["matches"] and any(m.get("stats") for m in d["matches"]) and d["career"], d
assert common.load(tmp / "web" / "data" / "players" / "s2.json") is None
print("✓ 축구 수집·저장 (한국 선수만, 경기/커리어 포함)")

# 3) 야구 (가짜 API)
def fake_j(path, params=None):
    if path == "teams":
        return {"teams": [{"id": 137, "name": "San Francisco Giants", "sport": {"id": 1}, "league": {"id": 104, "name": "National League"}}]}
    if path.endswith("/roster"):
        return {"roster": [{"person": {"id": 808982}}, {"person": {"id": 1}}]}
    if path == "people":
        return {"people": [{"id": 808982, "fullName": "Jung Hoo Lee", "firstName": "Jung Hoo", "lastName": "Lee", "birthCountry": "South Korea", "currentAge": 28,
                            "primaryPosition": {"abbreviation": "RF", "name": "Outfielder", "type": "Outfielder"}, "currentTeam": {"id": 137, "name": "San Francisco Giants"}},
                           {"id": 1, "fullName": "John Doe", "birthCountry": "USA"}]}
    if path == "standings":
        return {"records": [{"teamRecords": [{"team": {"id": 137, "name": "San Francisco Giants"}, "leagueRank": "7", "divisionRank": "3", "wins": 80, "losses": 82, "winningPercentage": ".494", "gamesPlayed": 162}]}]}
    if path.endswith("/stats"):
        if params.get("stats") == "yearByYear":
            return {"stats": [{"type": {"displayName": "yearByYear"}, "splits": [{"season": "2025", "team": {"name": "SF"}, "sport": {"id": 1}, "stat": {"avg": ".270", "homeRuns": 8}}]}]}
        return {"stats": [{"type": {"displayName": "season"}, "splits": [{"stat": {"avg": ".281", "homeRuns": 9}}]},
                          {"type": {"displayName": "gameLog"}, "splits": [{"date": "2026-09-01", "isHome": True, "isWin": True, "team": {"name": "SF"}, "opponent": {"name": "LAD"}, "stat": {"hits": 2}}]}]}
    raise AssertionError(path)

baseball.j = fake_j
baseball.run(cfg)
d = common.load(tmp / "web" / "data" / "players" / "b808982.json")
assert d["info"]["name"] == "이정후" and d["career"] and d["matches"] and d["season"]["avg"] == ".281", d
assert common.load(tmp / "web" / "data" / "players" / "b1.json") is None
print("✓ 야구 수집·저장 (출생국가 한국인만)")

# 4) 색인 + 팀 순위
run_all.build_index(cfg, {"soccer": {"ok": True}})
idx = common.load(tmp / "web" / "data" / "index.json")
s = next(p for p in idx["players"] if p["id"] == "s1")
assert s["teamRank"] == 3 and s["teamCount"] == 2, s
b = next(p for p in idx["players"] if p["id"] == "b808982")
assert b["teamRank"] == 7, b
print("✓ 색인 + 팀 순위 연결:", len(idx["players"]), "명")
print("모든 오프라인 테스트 통과")
