# 데이터 형식 (collector 가 만들고 앱이 읽는 파일)

모든 파일은 `web/data/` 아래. 앱은 이 파일들만 읽는다(서버 없음).

## index.json (앱 시작 시 한 번 읽음)
```
{ "updated": ISO시각, "status": {"soccer":{"ok":true,"at":..,"lastOk":..}, ...},
  "players": [ 선수요약... ], "leagues": [축구 리그 설정...], "unknownKoreanNames": ["영문이름",...],
  "liveLinks": {"리그키":"공식 중계처 URL"} }
```
### 선수요약
`id`(s=축구, b=야구, k=농구 접두어) · `sport`(soccer/baseball/basketball) · `group`(eu/us, mlb/milb, nba/gl) ·
`country`(축구 유럽은 나라 영문명) · `leagueKey` · `leagueName` · `tier`(축구) · `team` · `teamId` ·
`pos` · `number` · `age` · `height` · `photo` · `name`(한글, 없으면 영문) · `nameEn` ·
`teamRank` · `teamCount` · `teamGroup`(순위 그룹: 컨퍼런스/리그명 등, 없을 수 있음)

## players/{id}.json (선수 클릭 시 읽음)
`info`(위 요약) · `season`(이번 시즌 수치) · `career`(시즌별 목록) · `matches`(최근 경기, 최신순) ·
`news`{`kr`:[{title,summary,url,date,source}], `local`:[{title,titleKo,url,date,source}]} · `videos`:[{videoId,title,channel,date}]
- 축구 `season`: `{competitions:[대회별...], total:{...}}`, `matches[].stats`: minutes, rating, goals, assists, shots, shotsOn, passes, keyPasses, passAccuracy, tackles, interceptions, duelsWon, dribblesWon, foulsCommitted, yellow, red (**히트맵·xG는 제공 안 됨 → 화면에서 숨길 것**)
- 야구 `season`/`matches[].stats`: 타자(avg, ops, homeRuns, rbi…) 또는 투수(era, whip, inningsPitched, strikeOuts…)
- 농구 `season`: GP, MIN, PTS, REB, AST…, `matches[].stats`: MIN, PTS, REB, AST…
- 값이 없는 항목은 null 또는 키가 없음 → 화면에서 "-" 로 표시하고 **가짜 값을 만들지 말 것**

## standings/{leagueKey}.json
`{league:{...}, updated, rows:[{rank, teamId, team, played, win, draw?, lose, points?|pct?, gd?, gb?, group}]}`
- 순위는 `group`(컨퍼런스 등) 안에서의 순위일 수 있음. 야구 마이너·농구는 소스 구조가 다름.
- 앱의 "리그 전체 순위표"는 이 파일, 선수 화면의 "팀 순위"는 `teamRank / teamCount` 를 사용.
