"""농구: nba_api(비공식 stats.nba.com 래퍼). NBA(00) + G리그(20).
주의: 이 파일은 nba_api 를 실제로 호출해 검증하지 못한 상태로 작성됨. 함수/인자 이름은 첫 실행에서 확인·수정 필요.
또 stats.nba.com 은 GitHub 같은 클라우드 IP 를 막는 경우가 있음(그때는 collector/basketball.py 의 FALLBACK 참고).
"""
from .calendar_rules import window_open
from .common import CACHE, DATA, OVERRIDES, is_korean, ko_name, load, log, now, save

LEAGUES = {"00": ("nba", "NBA"), "20": ("gl", "G리그")}
LOOKUPS_PER_RUN = 250  # 국적 조회는 선수 1명당 1회 호출 → 한 번에 너무 많이 하지 않게 나눠서


def _fetch_career(pid, lid):
    """PlayerCareerStats 에서 정규/쇼케이스 시즌별 기록 추출."""
    from nba_api.stats.endpoints import playercareerstats  # noqa: PLC0415

    out = []
    try:
        car = playercareerstats.PlayerCareerStats(
            player_id=pid, league_id_nullable=lid, timeout=60
        ).get_normalized_dict()
        for key, label in (("SeasonTotalsRegularSeason", "정규"), ("SeasonTotalsShowcaseSeason", "쇼케이스")):
            for r in car.get(key) or []:
                gp = r.get("GP") or 0
                out.append({
                    "season": f"{r.get('SEASON_ID') or ''}" + (f" ({label})" if lid == "20" else ""),
                    "team": r.get("TEAM_ABBREVIATION"),
                    "stage": label if lid == "20" else "정규",
                    "games": gp,
                    "minutes": round(r["MIN"] / gp, 1) if gp and r.get("MIN") is not None else None,
                    "pts": round(r["PTS"] / gp, 1) if gp and r.get("PTS") is not None else None,
                    "reb": round(r["REB"] / gp, 1) if gp and r.get("REB") is not None else None,
                    "ast": round(r["AST"] / gp, 1) if gp and r.get("AST") is not None else None,
                    "fgm": r.get("FGM"), "fga": r.get("FGA"), "fgPct": r.get("FG_PCT"),
                    "fg3m": r.get("FG3M"), "fg3a": r.get("FG3A"), "fg3Pct": r.get("FG3_PCT"),
                    "ftm": r.get("FTM"), "fta": r.get("FTA"), "ftPct": r.get("FT_PCT"),
                })
    except Exception as e:  # noqa: BLE001
        log("커리어 실패", pid, e)
    return sorted(out, key=lambda x: (x["season"][:7], 0 if x.get("stage") == "정규" else 1), reverse=True)


def run(cfg):
    from nba_api.stats.endpoints import (  # noqa: PLC0415
        commonplayerinfo,
        leaguedashplayerstats,
        leaguestandingsv3,
        playergamelogs,
    )
    import time

    season = cfg["season"]["basketball"]
    countries = load(CACHE / "nba_countries.json", {}) or {}
    summaries = []
    any_ok = False
    include = set(str(x) for x in OVERRIDES.get("include_ids", {}).get("basketball", []))
    for lid, (gkey, gname) in LEAGUES.items():
        stype = "Regular Season"
        rows = None
        rows_by_type = {}
        for cand_type in (("Regular Season", "Showcase") if lid == "20" else ("Regular Season",)):
            try:
                all_rows = leaguedashplayerstats.LeagueDashPlayerStats(
                    season=season, league_id_nullable=lid, season_type_all_star=cand_type,
                    per_mode_detailed="PerGame", timeout=60
                ).get_normalized_dict()["LeagueDashPlayerStats"]
                if all_rows:
                    rows_by_type[cand_type] = all_rows
                    if rows is None:
                        stype = cand_type
                        rows = all_rows
                    any_ok = True
            except Exception as e:  # noqa: BLE001
                log("농구 선수 목록 실패", gname, cand_type, e)
        if rows is None:
            continue
        # country_nullable='South Korea' 로 한국 선수만 1회 호출로 선별
        kor_ids = set()
        try:
            kr_rows = leaguedashplayerstats.LeagueDashPlayerStats(
                season=season, league_id_nullable=lid, season_type_all_star=stype,
                country_nullable="South Korea", per_mode_detailed="PerGame", timeout=60
            ).get_normalized_dict()["LeagueDashPlayerStats"]
            kor_ids = {str(x["PLAYER_ID"]) for x in kr_rows}
        except Exception as e:  # noqa: BLE001
            log("농구 한국 필터 실패", gname, e)
        target_ids = kor_ids | include
        known = {x["id"][1:] for x in (load(DATA / "_summary_basketball.json", []) or []) if x["id"].startswith("k")}
        if known and not window_open("basketball"):
            target_ids = known | include
        for r in rows:
            pid = str(r["PLAYER_ID"])
            if pid not in target_ids:
                continue
            if pid not in countries:
                try:
                    info = commonplayerinfo.CommonPlayerInfo(
                        player_id=pid, league_id_nullable=lid, timeout=60
                    ).get_normalized_dict()["CommonPlayerInfo"][0]
                    countries[pid] = {"country": info.get("COUNTRY"), "pos": info.get("POSITION"),
                                      "height": info.get("HEIGHT"), "number": info.get("JERSEY"),
                                      "teamFull": f"{info.get('TEAM_CITY', '')} {info.get('TEAM_NAME', '')}".strip()}
                    time.sleep(0.5)
                except Exception as e:  # noqa: BLE001
                    log("선수 정보 실패", pid, e)
                    countries[pid] = {"country": "South Korea" if pid in kor_ids else None}
            c = countries[pid]
            if not is_korean(c.get("country")) and pid not in include:
                continue
            en = r["PLAYER_NAME"]
            sid = f"k{pid}"
            tname = c.get("teamFull") or r.get("TEAM_ABBREVIATION")
            summary = {"id": sid, "sport": "basketball", "group": gkey, "country": "USA", "leagueKey": gkey,
                       "leagueName": f"{gname} (쇼케이스)" if stype == "Showcase" else gname,
                       "team": tname, "teamId": r.get("TEAM_ID"),
                       "pos": c.get("pos"), "number": c.get("number"), "height": c.get("height"), "age": r.get("AGE"),
                       "photo": (f"https://cdn.nba.com/headshots/nba/latest/1040x760/{pid}.png" if gkey == "nba"
                                 else f"https://ak-static.cms.nba.com/wp-content/uploads/headshots/gleague/1040x760/{pid}.png"),
                       "name": ko_name(en, pid=sid) or en, "nameEn": en, "nameKnown": bool(ko_name(en, pid=sid)),
                       "seen": now()}
            stat_keys = ("GP", "MIN", "PTS", "REB", "AST", "STL", "BLK", "TOV", "FG_PCT", "FG3_PCT", "FT_PCT")
            stat = {k: r.get(k) for k in stat_keys}
            season_by_type = {}
            for mt, mt_rows in rows_by_type.items():
                found_r = next((x for x in mt_rows if str(x["PLAYER_ID"]) == pid), None)
                if found_r:
                    lbl = f"{season} (쇼케이스)" if mt == "Showcase" else (f"{season} (정규)" if lid == "20" else season)
                    season_by_type[lbl] = {k: found_r.get(k) for k in stat_keys}
            match_types = ("Regular Season", "Showcase") if lid == "20" else ("Regular Season",)
            matches, seen_games = [], set()
            for mt in match_types:
                comp = f"{gname} (쇼케이스)" if mt == "Showcase" else gname
                try:
                    gl = playergamelogs.PlayerGameLogs(
                        player_id_nullable=pid, season_nullable=season, league_id_nullable=lid,
                        season_type_nullable=mt, timeout=60
                    ).get_normalized_dict()["PlayerGameLogs"]
                    gl.sort(key=lambda x: x.get("GAME_DATE") or "", reverse=True)
                    for g in gl[:15]:
                        gid = g.get("GAME_ID")
                        if gid and gid in seen_games:
                            continue
                        if gid:
                            seen_games.add(gid)
                        matches.append({"gameId": gid, "status": "Final", "date": g.get("GAME_DATE"), "competition": comp, "matchup": g.get("MATCHUP"),
                                        "win": g.get("WL") == "W", "stats": {k: g.get(k) for k in
                                        ("MIN", "PTS", "REB", "AST", "STL", "BLK", "TOV", "FGM", "FGA", "FG3M", "FG3A", "PLUS_MINUS")}})
                except Exception as e:  # noqa: BLE001
                    log("경기 기록 실패", en, mt, e)
            matches.sort(key=lambda x: str(x.get("date") or ""), reverse=True)
            career = _fetch_career(pid, lid)
            # 시즌별 성공/시도 개수(FGM/FGA, FG3M/FG3A, FTM/FTA)를 커리어(Totals)에서 채움
            for c_row in career:
                lbl = c_row["season"]
                if lbl in season_by_type:
                    for src_k, dst_k in (("fgm", "FGM"), ("fga", "FGA"), ("fg3m", "FG3M"), ("fg3a", "FG3A"), ("ftm", "FTM"), ("fta", "FTA")):
                        if c_row.get(src_k) is not None:
                            season_by_type[lbl][dst_k] = c_row[src_k]
                cur_lbl = f"{season} (쇼케이스)" if stype == "Showcase" else (f"{season} (정규)" if lid == "20" else season)
                if lbl == cur_lbl:
                    for src_k, dst_k in (("fgm", "FGM"), ("fga", "FGA"), ("fg3m", "FG3M"), ("fg3a", "FG3A"), ("ftm", "FTM"), ("fta", "FTA")):
                        if c_row.get(src_k) is not None:
                            stat[dst_k] = c_row[src_k]
            charts, by_game, charts_by_type = {}, {}, {}
            for mt in match_types:
                try:  # 슛 위치(샷차트). G리그는 정규+쇼케이스 각각 저장 후 합침
                    from nba_api.stats.endpoints import shotchartdetail  # noqa: PLC0415
                    sc = shotchartdetail.ShotChartDetail(
                        team_id=0, player_id=pid, season_nullable=season, season_type_all_star=mt,
                        context_measure_simple="FGA", league_id=lid, timeout=60
                    ).get_normalized_dict()["Shot_Chart_Detail"]
                    mt_shots = []
                    for x in sc:
                        shot = {"x": x.get("LOC_X"), "y": x.get("LOC_Y"), "m": bool(x.get("SHOT_MADE_FLAG")),
                                "t": 3 if str(x.get("SHOT_TYPE", "")).startswith("3") else 2, "g": x.get("GAME_ID")}
                        gid = shot.pop("g")
                        by_game.setdefault(gid, []).append(shot)
                        mt_shots.append(shot)
                    if mt_shots:
                        lbl = f"{season} (쇼케이스)" if mt == "Showcase" else (f"{season} (정규)" if lid == "20" else season)
                        charts_by_type[lbl] = {"shots": mt_shots}
                except Exception as e:  # noqa: BLE001
                    log("샷차트 실패", en, mt, e)
            if by_game:
                charts = {"shots": [s for lst in by_game.values() for s in lst]}
                for m in matches:
                    if m.get("gameId") in by_game:
                        m["charts"] = {"shots": by_game[m["gameId"]]}
            old = load(DATA / "players" / f"{sid}.json", {}) or {}
            # 이미 받아둔 예정 경기(supplements)는 지우지 않고 유지
            prev_up = [m for m in (old.get("matches") or []) if m.get("upcoming")]
            # G리그 종료 경기에 기존에 받아둔 점수·홈/어웨이 보존 및 없는 경우 ESPN 으로 채움
            if gkey == "gl":
                from . import espn_bb  # noqa: PLC0415
                prev_by_day = {str(m.get("date") or "")[:10]: m for m in (old.get("matches") or []) if not m.get("upcoming") and m.get("score")}
                for m in matches:
                    pm = prev_by_day.get(str(m.get("date") or "")[:10])
                    if pm:
                        m["score"], m["home"], m["away"] = pm["score"], pm.get("home"), pm.get("away")
                        if pm.get("home") and pm.get("away"):
                            m.pop("matchup", None)
                        m["date"] = pm.get("date") or m["date"]
                espn_bb.backfill_scores(matches, tname)
            all_matches = sorted(prev_up + matches, key=lambda x: str(x.get("date") or ""), reverse=True)
            save(DATA / "players" / f"{sid}.json", {"info": summary, "season": stat, "seasonByType": season_by_type,
                                                    "career": career or old.get("career", []),
                                                    "matches": all_matches, "charts": charts or old.get("charts", {}),
                                                    "chartsByType": charts_by_type or old.get("chartsByType", {}),
                                                    "news": old.get("news"), "videos": old.get("videos"),
                                                    "videosUpdated": old.get("videosUpdated"), "newsUpdated": old.get("newsUpdated")})
            summaries.append(summary)
            log("농구 한국 선수:", en, summary["leagueName"])
        try:  # 순위 (V3: NBA·G리그 모두 지원)
            st = leaguestandingsv3.LeagueStandingsV3(
                season=season, league_id=lid, season_type=stype, timeout=60
            ).get_normalized_dict()["Standings"]
            save(DATA / "standings" / f"{gkey}.json", {"league": {"key": gkey, "name": gname, "seasonType": stype}, "updated": now(), "rows": [
                {"rank": s.get("PlayoffRank"), "teamId": s["TeamID"], "team": f"{s.get('TeamCity', '')} {s.get('TeamName', '')}".strip(),
                 "played": (s.get("WINS") or 0) + (s.get("LOSSES") or 0), "win": s.get("WINS"), "lose": s.get("LOSSES"),
                 "pct": s.get("WinPCT"), "gb": s.get("ConferenceGamesBack"),
                 "group": "G리그 전체" if (gkey == "gl" and stype == "Showcase") else s.get("Conference"),
                 "division": s.get("Division")} for s in st]})
        except Exception as e:  # noqa: BLE001
            log("농구 순위 실패", gname, e)
    save(CACHE / "nba_countries.json", countries)
    if any_ok:
        save(DATA / "_summary_basketball.json", summaries)
    else:
        # 클라우드 IP 차단 등으로 stats.nba.com 실패 시 ESPN G리그 공개 API 백업 시도
        from . import espn_bb  # noqa: PLC0415
        log("stats.nba.com 응답 없음 → ESPN G리그 백업 시도")
        changed, _ = espn_bb.sync_gl(days=7, update_standings=True)
        if not changed:
            raise RuntimeError("stats.nba.com·ESPN 모두 응답 없음 (클라우드 IP 차단 또는 일시 장애)")
