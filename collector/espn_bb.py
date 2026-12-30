"""ESPN 공개 농구 API 백업 (API 키 없음).
stats.nba.com 이 클라우드 IP(GitHub Actions 등)에서 차단될 때 G리그 최신 경기·박스스코어·순위표를 보완."""
import datetime as dt
import re
import time

import requests

from .common import DATA, load, log, now, save

BASE = "https://site.api.espn.com/apis"
HDRS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36"}


def _get(url, params=None):
    r = requests.get(url, params=params, headers=HDRS, timeout=20)
    r.raise_for_status()
    return r.json()


def scoreboard(league="nba-development", yyyymmdd=None):
    params = {"dates": yyyymmdd} if yyyymmdd else None
    return _get(f"{BASE}/site/v2/sports/basketball/{league}/scoreboard", params=params)


def summary(event_id, league="nba-development"):
    return _get(f"{BASE}/site/v2/sports/basketball/{league}/summary", params={"event": event_id})


def _split_made_att(val):
    m = re.match(r"^\s*(\d+)\s*-\s*(\d+)\s*$", str(val or ""))
    return (int(m.group(1)), int(m.group(2))) if m else (None, None)


def _num(val, as_float=False):
    try:
        return float(val) if as_float else int(float(val))
    except (ValueError, TypeError):
        return None


def _norm_name(s):
    return re.sub(r"[^a-z0-9]", "", str(s or "").lower())


def parse_box_player(sum_json, player_name_en):
    """ESPN summary JSON 에서 특정 선수의 박스스코어를 앱 공통 형식으로 추출."""
    target = _norm_name(player_name_en)
    for tm in (sum_json.get("boxscore") or {}).get("players", []):
        for grp in tm.get("statistics") or []:
            labels = grp.get("labels") or []
            for a in grp.get("athletes") or []:
                nm = (a.get("athlete") or {}).get("displayName") or ""
                if _norm_name(nm) != target:
                    continue
                if a.get("didNotPlay"):
                    return None
                raw = dict(zip(labels, a.get("stats") or []))
                fgm, fga = _split_made_att(raw.get("FG"))
                fg3m, fg3a = _split_made_att(raw.get("3PT"))
                ftm, fta = _split_made_att(raw.get("FT"))
                return {
                    "MIN": _num(raw.get("MIN"), as_float=True),
                    "PTS": _num(raw.get("PTS")),
                    "REB": _num(raw.get("REB")),
                    "AST": _num(raw.get("AST")),
                    "STL": _num(raw.get("STL")),
                    "BLK": _num(raw.get("BLK")),
                    "TOV": _num(raw.get("TO")),
                    "FGM": fgm, "FGA": fga,
                    "FG3M": fg3m, "FG3A": fg3a,
                    "FTM": ftm, "FTA": fta,
                    "PLUS_MINUS": _num(raw.get("+/-")),
                }
    return None


def fetch_recent_matches(player_name_en, team_name, league="nba-development", comp_label="G리그", days=2, done_ids=()):
    """최근 days일 ESPN 스코어보드에서 종료된 팀 경기와 해당 선수 기록 수집."""
    team_key = _norm_name(team_name)
    today = dt.datetime.now(dt.timezone.utc).date()
    matches, new_event_ids = [], []
    done_set = set(str(x) for x in done_ids)
    for back in range(days + 1):
        day = (today - dt.timedelta(days=back)).strftime("%Y%m%d")
        try:
            sb = scoreboard(league, day)
        except Exception as e:  # noqa: BLE001
            log("ESPN 스코어보드 실패", league, day, e)
            continue
        for ev in sb.get("events") or []:
            eid = str(ev.get("id") or "")
            if not eid or eid in done_set:
                continue
            status_name = ((ev.get("status") or {}).get("type") or {}).get("name")
            if status_name != "STATUS_FINAL":
                continue
            comps = ((ev.get("competitions") or [{}])[0]).get("competitors") or []
            if len(comps) < 2:
                continue
            home = next((c for c in comps if c.get("homeAway") == "home"), comps[0])
            away = next((c for c in comps if c.get("homeAway") == "away"), comps[1])
            hn = (home.get("team") or {}).get("displayName") or ""
            an = (away.get("team") or {}).get("displayName") or ""
            if team_key not in (_norm_name(hn), _norm_name(an)):
                continue
            me = home if _norm_name(hn) == team_key else away
            try:
                sm = summary(eid, league)
                stats = parse_box_player(sm, player_name_en)
            except Exception as e:  # noqa: BLE001
                log("ESPN 박스스코어 실패", eid, e)
                continue
            if stats is None:
                new_event_ids.append(eid)
                continue
            h_sc, a_sc = _num(home.get("score")), _num(away.get("score"))
            matches.append({
                "gameId": f"espn-{eid}",
                "status": "Final",
                "date": ev.get("date"),
                "competition": comp_label,
                "home": hn,
                "away": an,
                "score": [h_sc, a_sc] if h_sc is not None and a_sc is not None else None,
                "win": bool(me.get("winner")),
                "stats": stats,
                "source": "espn",
            })
            new_event_ids.append(eid)
            time.sleep(0.3)
    return matches, new_event_ids


def fetch_standings(league="nba-development", gkey="gl", gname="G리그"):
    """ESPN 순위표 수집 (기존 teamId 보존)."""
    old = load(DATA / "standings" / f"{gkey}.json", {}) or {}
    id_by_name = {_norm_name(r.get("team")): r.get("teamId") for r in (old.get("rows") or [])}
    st = _get(f"{BASE}/v2/sports/basketball/{league}/standings")
    rows = []
    for ch in st.get("children") or []:
        conf = ch.get("name") or ""
        group = "East" if "east" in conf.lower() else "West" if "west" in conf.lower() else conf
        for ent in (ch.get("standings") or {}).get("entries") or []:
            tname = (ent.get("team") or {}).get("displayName") or ""
            sm = {x.get("name"): x.get("value") for x in (ent.get("stats") or [])}
            w, l = _num(sm.get("wins")) or 0, _num(sm.get("losses")) or 0
            tid = id_by_name.get(_norm_name(tname)) or f"espn-{((ent.get('team') or {}).get('id'))}"
            rows.append({
                "rank": _num(sm.get("playoffSeed")),
                "teamId": tid,
                "team": tname,
                "played": w + l,
                "win": w,
                "lose": l,
                "pct": round(float(sm.get("winPercent")), 3) if sm.get("winPercent") is not None else None,
                "gb": sm.get("gamesBehind"),
                "group": group,
            })
    if rows:
        save(DATA / "standings" / f"{gkey}.json", {
            "league": {"key": gkey, "name": gname, "seasonType": "Regular Season", "source": "espn"},
            "updated": now(),
            "rows": rows,
        })
    return rows


def merge_matches(existing, new_matches):
    """같은 날짜의 종료 경기는 중복 없이 합치고(기존에 charts 가 있으면 보존), 최신순 정렬."""
    by_day = {}
    out = []
    for m in existing or []:
        if m.get("upcoming"):
            out.append(m)
            continue
        day = str(m.get("date") or "")[:10]
        if day:
            by_day[day] = m
        else:
            out.append(m)
    for m in new_matches or []:
        day = str(m.get("date") or "")[:10]
        prev = by_day.get(day)
        if prev:
            # 기존에 샷차트·세부 기록이 있다면 유지하고 score/stats 없는 경우만 보강
            if not prev.get("score") and m.get("score"):
                prev["score"] = m["score"]
            if not prev.get("stats") and m.get("stats"):
                prev["stats"] = m["stats"]
            if not prev.get("home") and m.get("home"):
                prev["home"], prev["away"] = m["home"], m["away"]
            if "T" in str(m.get("date") or "") and str(prev.get("date") or "").endswith("T00:00:00"):
                prev["date"] = m["date"]
        else:
            by_day[day] = m
    done = list(by_day.values())
    all_m = out + done
    # 예정 경기가 이미 종료 경기로 들어왔다면 예정 목록에서 제거
    done_days = set(by_day.keys())
    all_m = [m for m in all_m if not (m.get("upcoming") and str(m.get("date") or "")[:10] in done_days)]
    all_m.sort(key=lambda x: str(x.get("date") or ""), reverse=True)
    return all_m


def backfill_scores(matches, team_name, league="nba-development"):
    """score 가 없는 종료 경기들에 ESPN 스코어보드에서 실제 점수·홈/어웨이·시각을 채움."""
    team_key = _norm_name(team_name)
    updated = 0
    for m in matches or []:
        if m.get("upcoming") or (m.get("score") and m["score"][0] is not None and m["score"][1] is not None):
            continue
        ymd = str(m.get("date") or "")[:10].replace("-", "")
        if len(ymd) != 8:
            continue
        try:
            sb = scoreboard(league, ymd)
        except Exception as e:  # noqa: BLE001
            log("ESPN 점수 보충 실패", ymd, e)
            continue
        for ev in sb.get("events") or []:
            if ((ev.get("status") or {}).get("type") or {}).get("name") != "STATUS_FINAL":
                continue
            comps = ((ev.get("competitions") or [{}])[0]).get("competitors") or []
            if len(comps) < 2:
                continue
            home = next((c for c in comps if c.get("homeAway") == "home"), comps[0])
            away = next((c for c in comps if c.get("homeAway") == "away"), comps[1])
            hn = (home.get("team") or {}).get("displayName") or ""
            an = (away.get("team") or {}).get("displayName") or ""
            if team_key not in (_norm_name(hn), _norm_name(an)):
                continue
            h_sc, a_sc = _num(home.get("score")), _num(away.get("score"))
            if h_sc is None or a_sc is None:
                continue
            m["home"], m["away"] = hn, an
            m.pop("matchup", None)
            m["score"] = [h_sc, a_sc]
            me = home if _norm_name(hn) == team_key else away
            m["win"] = bool(me.get("winner"))
            if ev.get("date"):
                m["date"] = ev["date"]
            updated += 1
            time.sleep(0.15)
            break
    return updated


def sync_gl(days=2, done_ids=(), update_standings=True):
    """저장된 G리그 한국 선수들의 최신 종료 경기를 ESPN 으로 보완."""
    players = load(DATA / "_summary_basketball.json", []) or []
    gl_players = [p for p in players if p.get("leagueKey") == "gl"]
    changed = False
    new_done = list(done_ids)
    for p in gl_players:
        path = DATA / "players" / f"{p['id']}.json"
        d = load(path)
        if not d:
            continue
        new_m, seen_ev = fetch_recent_matches(p.get("nameEn"), p.get("team"), days=days, done_ids=new_done)
        if seen_ev:
            new_done = (new_done + seen_ev)[-300:]
        if new_m:
            d["matches"] = merge_matches(d.get("matches"), new_m)
            save(path, d)
            log("ESPN G리그 경기 반영:", p.get("name"), len(new_m), "경기")
            changed = True
    if update_standings and gl_players:
        try:
            fetch_standings()
            changed = True
        except Exception as e:  # noqa: BLE001
            log("ESPN G리그 순위 실패", e)
    return changed, new_done
