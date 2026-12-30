"""이적시장·기간 규칙·보완 소스·경기 후 갱신 테스트. python tests/test_patch2.py"""
import datetime as dt, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from collector import calendar_rules as c, supplements as s, transfers as t, watch  # noqa: E402

D = dt.date
assert c.window_open("soccer", "England", D(2027, 1, 15)) and not c.window_open("soccer", "England", D(2026, 12, 24))
assert c.window_open("soccer", "USA", D(2027, 3, 1)) and not c.window_open("soccer", "USA", D(2027, 1, 1))
assert c.window_open("baseball", day=D(2026, 12, 24)) and not c.window_open("baseball", day=D(2027, 9, 1))
assert c.window_open("basketball", day=D(2027, 3, 1)) and not c.window_open("basketball", day=D(2027, 5, 1))
print("✓ 목록 갱신 기간")

v = lambda x: {"value": x}  # noqa: E731
def row(club, country, start, end=None, how=None):
    b = {"p": v("http://www.wikidata.org/entity/Q1"), "pKo": v("이강인"), "pEn": v("Lee Kang-in"), "clubEn": v(club),
         "countryEn": v(country), "leagueEn": v(club + " League"), "start": v(start + "T00:00:00Z")}
    if end: b["end"] = v(end + "T00:00:00Z")
    if how: b["howEn"] = v(how)
    return b
res = {"results": {"bindings": [row("Paris Saint-Germain", "France", "2023-07-01", "2026-07-01"),
                                row("Atlético Madrid", "Spain", "2026-07-01"),
                                row("South Korea national football team", "South Korea", "2019-01-01")]}}
p = s.parse_wikidata(res, D(2026, 12, 24))
assert p[0]["cur"]["teamEn"] == "Atlético Madrid" and p[0]["prev"]["teamEn"] == "Paris Saint-Germain"
ev = t.from_wikidata("soccer", p, "2026-04-01")
assert ev[0]["from"]["country"] == "France" and ev[0]["to"]["country"] == "Spain" and not ev[0]["loan"]
assert s.name_key("Lee Kang-in") == s.name_key("Kang-In Lee")
print("✓ 위키데이터 해석 → 이전팀/이적팀")

state = {}
a = {"id": "b1", "sport": "baseball", "name": "김혜성", "team": "Dodgers", "leagueName": "MLB"}
assert t.detect([a], state, "2026-12-01") == []
assert t.detect([dict(a, team="Comets", parent="Dodgers")], state, "2026-12-02") == []
moved = t.detect([dict(a, team="Padres")], state, "2026-12-03")
assert moved and moved[0]["to"]["team"] == "Padres"
assert len(t.merge([moved, moved], "2026-01-01")) == 1
assert s.name_key("황희찬") == "황희찬" and s.name_key("황희찬") != s.name_key("홍석주")
k1 = {"date": "2026-09-01", "sport": "soccer", "name": "황희찬", "id": "k1631253"}
k2 = {"date": "2026-09-02", "sport": "soccer", "name": "홍석주"}
k3 = {"date": "2026-09-03", "sport": "baseball", "name": "고우석", "id": "k1631253"}
assert len(t.merge([[k1, k2]], "2026-01-01")) == 2
sample_players = [{"id": "s1", "sport": "soccer", "name": "황희찬", "nameEn": "Hwang Hee-chan"},
                  {"id": "k1631253", "sport": "basketball", "name": "이현중", "nameEn": "Hyunjung Lee"}]
resolved = t.resolve_ids([dict(k1), dict(k2), dict(k3)], sample_players)
assert resolved[0]["id"] == "s1" and resolved[1]["id"] is None and resolved[2]["id"] is None
print("✓ 이적 감지 (마이너 왕복은 제외, 중복 제거, 한글 이름 ID 매칭 검증)")

files = {"s1": {"matches": [{"date": "2026-12-24T10:00:00Z", "upcoming": True}]}}
at = dt.datetime(2026, 12, 24, 13, 0, tzinfo=dt.timezone.utc)
pl = [{"id": "s1", "sport": "soccer"}]
assert len(watch.due_games(pl, set(), at, files.get)) == 1
assert watch.due_games(pl, set(), at - dt.timedelta(hours=2), files.get) == []
print("✓ 예정 경기가 끝날 시간이 지나면 갱신")

sch = {"leagueSchedule": {"gameDates": [{"games": [{"gameDateTimeUTC": "2027-01-01T00:00:00Z", "homeTeam": {"teamId": 5, "teamName": "A"}, "awayTeam": {"teamId": 6, "teamName": "B"}}]}]}}
assert len(s.nba_upcoming(sch, 5, "2026-12-24T00:00:00")) == 1
print("✓ NBA 예정 경기\n모두 통과")
