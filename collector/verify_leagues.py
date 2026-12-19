"""config.json 의 축구 리그 ID가 맞는지 확인(처음 한 번). 리그당 1회 호출."""
import os
from .common import ROOT, Budget, load
from .soccer import api

cfg = load(ROOT / "config" / "config.json")
b = Budget(500)
for lg in cfg["soccer_leagues"]:
    try:
        r = api("leagues", {"id": lg["id"]}, b)["response"]
        if not r:
            print("✗ 없음:", lg["key"], lg["id"])
            continue
        x = r[0]
        seasons = [s["year"] for s in x["seasons"]]
        ok = x["country"]["name"].lower().replace("-", " ") == lg["country"].lower() or lg["region"] == "us"
        print("✓" if ok else "?", lg["key"], lg["id"], "→", x["league"]["name"], "/", x["country"]["name"], "/ 최신시즌", max(seasons))
    except Exception as e:  # noqa: BLE001
        print("✗ 오류:", lg["key"], e)
