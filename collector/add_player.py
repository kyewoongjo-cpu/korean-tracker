"""원하는 선수 추가(외국인 가능). 사용: python -m collector.add_player soccer "Lionel Messi" """
import json
import os
import sys

from . import supplements
from .common import ROOT, http_json, load, log, save

OVR = ROOT / "config" / "overrides.json"
WATCH = ROOT / "config" / "watchlist.json"


def find_soccer(name):
    """위키데이터에서 축구 선수를 이름으로 찾음."""
    head = {"User-Agent": "korean-tracker/1.0 (personal project)"}
    lang = "ko" if any("가" <= c <= "힣" for c in name) else "en"
    hits = http_json("https://www.wikidata.org/w/api.php", {"action": "wbsearchentities", "search": name, "language": lang,
                     "type": "item", "limit": 10, "format": "json"}, headers=head).get("search", [])
    ids = [h["id"] for h in hits]
    if not ids:
        return None
    found = supplements.query_players(ids)
    found.sort(key=lambda p: ids.index(p["qid"]))  # 검색 순위가 높은 사람
    return found[0] if found else None


def find_baseball(name):
    people = http_json("https://statsapi.mlb.com/api/v1/people/search", {"names": name}).get("people", [])
    people.sort(key=lambda p: not p.get("active"))
    return (people[0]["id"], people[0].get("fullName")) if people else None


def find_basketball(name):
    from nba_api.stats.static import players  # noqa: PLC0415

    res = players.find_players_by_full_name(name)
    res.sort(key=lambda p: not p.get("is_active"))
    return (res[0]["id"], res[0]["full_name"]) if res else None


def add(sport, name):
    name = " ".join(str(name).split())[:60]
    if not name:
        raise SystemExit("이름을 입력하세요")
    if sport == "soccer":
        p = find_soccer(name)
        if not p:
            raise SystemExit(f"찾지 못했어요: {name} (영문 전체 이름으로 다시 해보세요)")
        w = load(WATCH, {}) or {}
        rows = [r for r in w.get("soccer", []) if r["qid"] != p["qid"]]
        w["soccer"] = rows + [{"qid": p["qid"], "name": p.get("ko") or p.get("en") or name}]
        save(WATCH, w)
        return w["soccer"][-1]["name"], p["qid"]
    found = (find_baseball if sport == "baseball" else find_basketball)(name)
    if not found:
        raise SystemExit(f"찾지 못했어요: {name}")
    o = load(OVR, {}) or {}
    ids = o.setdefault("include_ids", {}).setdefault(sport, [])
    if found[0] not in ids:
        ids.append(found[0])
    OVR.write_text(json.dumps(o, ensure_ascii=False, indent=1), encoding="utf-8")
    return found[1], found[0]


if __name__ == "__main__":
    sport = os.environ.get("ADD_SPORT") or (sys.argv[1] if len(sys.argv) > 1 else "")
    name = os.environ.get("ADD_NAME") or (sys.argv[2] if len(sys.argv) > 2 else "")
    if sport not in ("soccer", "baseball", "basketball"):
        raise SystemExit("종목은 soccer / baseball / basketball")
    log("추가:", *add(sport, name))
    log("이제 python -m collector.run_all 을 실행하면 앱에 나타나요")
