"""이번에 고친 기능의 오프라인 테스트. 프로젝트 폴더에서: python tests/test_patch.py"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from collector import baseball_extra as x, media, soccer, watch  # noqa: E402

feed = {"liveData": {"plays": {"allPlays": [
    {"matchup": {"batter": {"id": 7}, "pitcher": {"id": 9}}, "result": {"event": "Home Run"}, "playEvents": [
        {"isPitch": True, "details": {"call": {"code": "X"}}, "pitchData": {"coordinates": {"pX": 0.1, "pZ": 2.4}, "strikeZoneTop": 3.4, "strikeZoneBottom": 1.6},
         "hitData": {"coordinates": {"coordX": 150.0, "coordY": 60.0}, "launchSpeed": 101}}]},
    {"matchup": {"batter": {"id": 8}, "pitcher": {"id": 9}}, "result": {"event": "Single"}, "playEvents": []}]}}}
out = x.parse_feed(feed, 7, False)
assert len(out["spray"]) == 1 and out["spray"][0]["e"] == "Home Run" and len(out["pitches"]) == 1 and out["zone"]["top"] == 3.4
assert len(x.parse_feed(feed, 9, True)["spray"]) == 1
print("✓ 야구 타구·투구 좌표 추출")

s = {"team": "Tottenham", "nameEn": "Heung-Min Son", "name": "손흥민", "nameKnown": True}
vids = [{"videoId": "a", "channel": "Tottenham Hotspur", "title": "Heung-Min Son goals", "date": "2025-01-01"},
        {"videoId": "b", "channel": "NBA Fan Clips", "title": "Heung-Min Son", "date": "2025-01-02"},
        {"videoId": "c", "channel": "Premier League", "title": "Tottenham v Arsenal Highlights", "date": "2025-01-03"},
        {"videoId": "d", "channel": "Premier League", "title": "Liverpool v Chelsea Highlights", "date": "2025-01-04"}]
got = [v["videoId"] for v in media.official_only(vids, dict(s, team="Tottenham Hotspur"))]
assert got == ["c", "a"], got
print("✓ 공식 채널 영상만 통과 (팬 채널·무관한 경기 제외)")

tr = [{"date": "2022-09-01", "type": "€ 5M", "teams": {"in": {"id": 1, "name": "Forest"}, "out": {"id": 2, "name": "Bordeaux"}}},
      {"date": "2024-08-30", "type": "Loan", "teams": {"in": {"id": 3, "name": "Alanyaspor"}, "out": {"id": 1, "name": "Forest"}}},
      {"date": "2027-01-01", "type": "Loan", "teams": {"in": {"id": 4, "name": "Future"}, "out": {"id": 1, "name": "Forest"}}}]
r = soccer.resolve_team(tr, "2025-06-30")
assert r["team"]["name"] == "Alanyaspor" and r["loan"]["parent"] == "Forest", r
assert soccer.resolve_team(tr[:1], "2025-06-30")["loan"] is None
assert soccer.is_national("South Korea") and soccer.is_national("South Korea U23") and not soccer.is_national("Tottenham")
print("✓ 임대 판단 (데이터 시즌 이후의 이적은 섞지 않음) / 국가대표 구분")

players = [{"id": "b808975", "sport": "baseball", "teamId": 119}, {"id": "s1", "sport": "soccer", "teamId": 119}]
sched = {"dates": [{"games": [{"gamePk": 1, "status": {"abstractGameState": "Final"}, "teams": {"home": {"team": {"id": 119}}, "away": {"team": {"id": 5}}}},
                             {"gamePk": 2, "status": {"abstractGameState": "Live"}, "teams": {"home": {"team": {"id": 119}}, "away": {"team": {"id": 5}}}}]}]}
assert watch.finished_baseball(sched, players, set()) == ({808975}, [1])
assert watch.finished_baseball(sched, players, {1}) == (set(), [])
print("✓ 끝난 경기만 골라서 갱신 (이미 처리한 경기는 건너뜀)")
print("모두 통과")
