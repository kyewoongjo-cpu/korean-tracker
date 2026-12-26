"""5차 수정 적용: python apply_patch5.py  (프로젝트 폴더에서). 여러 번 실행해도 안전.
못 찾은 부분은 '수동 필요'로 알려주니 그 부분만 뜻에 맞게 직접 고치세요."""
import pathlib

manual = []


def edit(path, old, new, mark):
    p = pathlib.Path(path)
    s = p.read_text(encoding="utf-8")
    if mark in s:
        return
    if old not in s:
        manual.append(f"{path}: {mark}")
        return
    p.write_text(s.replace(old, new, 1), encoding="utf-8")


R = "collector/run_all.py"
edit(R, "from . import baseball,", "from . import breaker, baseball,", "breaker, baseball")
edit(R, "    for name, fn in steps:\n        try:\n            fn()\n",
     "    for name, fn in steps:\n        if not breaker.allowed(name, cfg):  # 꺼두었거나 에러로 쉬는 중이면 호출하지 않음\n"
     "            status[name] = {\"ok\": True, \"skipped\": True, \"at\": now()}\n            continue\n"
     "        try:\n            fn()\n            breaker.ok(name)\n", "breaker.allowed")
edit(R, "            traceback.print_exc()\n", "            traceback.print_exc()\n            breaker.fail(name, e)\n", "breaker.fail")
edit(R, '"liveLinks":', '"repo": os.environ.get("GITHUB_REPOSITORY") or (load(DATA / "index.json", {}) or {}).get("repo") or cfg.get("repo"),\n                               "liveLinks":', '"repo":')

S = "collector/supplements.py"
edit(S, 'SPARQL = """', 'PICK = "wdt:P106 wd:%s; wdt:P27 wd:Q884;"\nSPARQL = """', "PICK =")
edit(S, "def fetch_wikidata(sport):", '''def query_players(qids):
    """지정한 선수들(국적 무관)의 소속 기록."""
    ids = " ".join(f"wd:{q}" for q in qids if re.fullmatch(r"Q\\d+", q))
    if not ids:
        return []
    q = SPARQL.replace("?p wdt:P106 wd:%s; wdt:P27 wd:Q884; wdt:P569 ?birth;", "VALUES ?p { " + ids + " } ?p wdt:P106 wd:Q937857; wdt:P569 ?birth;")
    res = http_json("https://query.wikidata.org/sparql", {"query": q, "format": "json"},
                    headers={"User-Agent": "korean-tracker/1.0 (personal project)", "Accept": "application/sparql-results+json"})
    return parse_wikidata(res)


def fetch_wikidata(sport):''', "def query_players")
edit(S, '    for p in players:\n        cur = p["cur"]\n        if cur["country"] == "South Korea" or cur["start"] < cutoff:\n',
     '    for p in players:\n        cur = p["cur"]\n        if not p.get("wanted") and (cur["country"] == "South Korea" or cur["start"] < cutoff):\n', 'p.get("wanted") and')
edit(S, "        elif can_add(country):\n            career =", '        elif p.get("wanted") or can_add(country, f"w{p[\'qid\']}"):\n            career =', 'p.get("wanted") or can_add')
edit(S, '        elif can_add(p["country"]):', '        elif can_add(p["country"], f"f{p[\'id\']}"):', "can_add(p[\"country\"], f")
edit(S, '''    can_add = lambda country: window_open("soccer", country) or not board.rows  # noqa: E731
    apply_wikidata(board, fetch_wikidata("soccer"), can_add)
    apply_footballdata(board, fetch_footballdata(), can_add)
    board.save()
''', '''    # 처음 한 번은 기간과 상관없이 채우고, 한 번 추가된 선수는 다시 사라지지 않게 기억함
    memo = load(CACHE / "extra_players.json", {}) or {}
    seen = set(memo.get("ids", []))
    can_add = lambda country, pid: not memo.get("done") or pid in seen or window_open("soccer", country)  # noqa: E731
    wiki = fetch_wikidata("soccer")
    apply_wikidata(board, wiki, can_add)
    apply_footballdata(board, fetch_footballdata(), can_add)
    wanted = [r["qid"] for r in (load(ROOT / "config" / "watchlist.json", {}) or {}).get("soccer", [])]
    if wanted:
        try:
            apply_wikidata(board, [dict(p, wanted=True) for p in query_players(wanted)], can_add)
        except Exception as e:  # noqa: BLE001
            log("추가 선수 조회 실패", e)
    board.save()
    ids = seen | {r["id"] for r in board.rows if r["id"][0] in "wf"}
    save(CACHE / "extra_players.json", {"ids": sorted(ids), "done": bool(memo.get("done") or wiki)})
''', "extra_players.json")
edit(S, "from .common import CACHE, DATA,", "from .common import ROOT, CACHE, DATA,", "ROOT, CACHE")

B = "collector/baseball.py"
edit(B, "        ids = set(only)\n", '        ids = set(only) | set(OVERRIDES.get("include_ids", {}).get("baseball", []))\n', 'set(only) | set(OVERRIDES')
edit(B, 'kor = [p for p in people if is_korean(p.get("birthCountry"))]',
     'wanted = set(OVERRIDES.get("include_ids", {}).get("baseball", []))\n    kor = [p for p in people if is_korean(p.get("birthCountry")) or p["id"] in wanted]', 'p["id"] in wanted')

H = "web/index.html"
s = pathlib.Path(H).read_text(encoding="utf-8")
if "favorites.js" not in s:
    i = s.find('<script src="./app.js')
    j = s.find("</script>", i) + len("</script>")
    if i < 0:
        manual.append("web/index.html: favorites.js 를 app.js 다음에 추가")
    else:
        pathlib.Path(H).write_text(s[:j] + '\n<script src="./favorites.js?v=5"></script>' + s[j:], encoding="utf-8")

print("수동 필요:" if manual else "모두 적용됐어요", *manual, sep="\n  ")
