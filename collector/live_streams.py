"""지금 경기 중인 선수 팀의 '공식 채널' 유튜브 생중계를 찾아 web/data/live.json 에 저장.
유튜브 검색 한도(하루 100회)를 아끼려고 경기 중일 때만, 한 번에 최대 2번 검색."""
import datetime as dt
import os

from . import media
from .common import DATA, ROOT, http_json, load, log, now, save

HOURS = {"soccer": 2.25, "baseball": 3.5, "basketball": 2.75}


def in_progress(players, loader, at=None):
    at = at or dt.datetime.now(dt.timezone.utc)
    out = []
    for p in players:
        for m in loader(p["id"]).get("matches", []):
            if not m.get("upcoming") or "T" not in str(m.get("date")):
                continue
            try:
                t = dt.datetime.fromisoformat(str(m["date"]).replace("Z", "+00:00"))
            except ValueError:
                continue
            t = t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)
            if t <= at <= t + dt.timedelta(hours=HOURS.get(p["sport"], 3)):
                out.append(p)
                break
    return out


def pick(items, team, extra=()):
    for i in items:
        sn = i.get("snippet") or {}
        vid = (i.get("id") or {}).get("videoId")
        if vid and sn.get("liveBroadcastContent") == "live" and media.is_official(sn.get("channelTitle"), team, extra):
            return {"videoId": vid, "title": media.clean(sn.get("title")), "channel": sn.get("channelTitle")}
    return None


def main():
    cfg = load(ROOT / "config" / "config.json", {}) or {}
    players = (load(DATA / "index.json", {}) or {}).get("players", [])
    live = in_progress(players, lambda pid: load(DATA / "players" / f"{pid}.json", {}) or {})
    videos, key = {}, os.environ.get("YOUTUBE_API_KEY")
    by_team = {}
    for p in live:
        by_team.setdefault(p.get("team"), []).append(p["id"])
    for team, ids in list(by_team.items())[:2]:
        if not key or not team:
            break
        try:
            res = http_json("https://www.googleapis.com/youtube/v3/search", {"part": "snippet", "type": "video", "eventType": "live",
                            "videoEmbeddable": "true", "maxResults": 15, "q": f"{team} live", "key": key})
            v = pick(res.get("items", []), team, cfg.get("official_channels", []))
            if v:
                videos.update({pid: v for pid in ids})
        except Exception as e:  # noqa: BLE001
            log("생중계 검색 실패", team, type(e).__name__)
    old = load(DATA / "live.json", {}) or {}
    if videos != old.get("videos", {}):
        save(DATA / "live.json", {"at": now(), "videos": videos})


if __name__ == "__main__":
    main()
