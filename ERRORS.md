# 해결 못 한 오류 / 플랜 제한 기록 (ERRORS.md)

*API 키 값은 절대 적지 않습니다.*

## 1. API-Football 무료 플랜(Free) 시즌 제한 (2026-12-19)
- **오류 메시지**:
  - `API 오류(standings): {'plan': 'Free plans do not have access to this season, try from 2022 to 2024.'}`
  - `API 오류(fixtures): {'plan': 'Free plans do not have access to the Next parameter.'}`
  - `API 오류(fixtures): {'plan': 'Free plans do not have access to the Last parameter.'}`
- **원인**: API-Football 무료 플랜은 하루 100회 제한 외에도 **2022~2024 시즌 데이터만 조회 가능**하며, `next`/`last` 파라미터가 차단되어 있음.
- **시도한 방법**:
  1. `fixtures?next=1` / `last=n` 대신 `fixtures?team=X&season=Y` 1회 호출 후 코드에서 예정 1경기·최근 N경기를 선별하도록 `collector/soccer.py` 수정 (무료·유료 모두 동작, 호출 수 절약).
  2. `fetch_career`에서 과거 연도가 플랜 제한으로 막혀도 전체가 죽지 않고 해당 연도만 건너뛰도록 수정.
- **남은 제한**: 2026/27 현재 시즌 축구 데이터를 자동으로 받으려면 API-Football 유료 플랜 전환(사용자 직접 결정 필요) 또는 별도 무료 소스 검토가 필요함. (무료 플랜에서는 2024/25 시즌까지만 테스트/조회 가능.)
- **참고**: 또한 `config/config.json`에 리그가 36개 들어 있어 `standings_refresh_hours: 12` 기준으로 순위표만 하루 72회 호출됨 → 무료 플랜(100회/일)에서는 팀 스캔 여력이 매우 부족함.

## 2. GitHub Actions에서 농구(`stats.nba.com`) 미갱신 (2026-12-20)
- **증상**: GitHub Actions 실행(`c23c2fd`) 중 `basketball` 단계가 약 3분(`15:53:41` → `15:56:42` UTC, `timeout=60` 추정) 걸린 뒤 `ok: true`로 끝났지만, `web/data/players/k1631253.json`과 `web/data/standings/gl.json`·`nba.json`은 갱신되지 않고 기존 파일이 유지됨.
- **원인(추정)**: GitHub Actions(클라우드) IP에서 `stats.nba.com` 응답이 차단되거나 타임아웃됨. `collector/basketball.py`가 개별 예외를 잡고 계속 진행해 `run_all.py`에는 `ok: true`로 기록됨.
- **영향/대안**: 내 컴퓨터에서 가끔 수집해 GitHub에 올리면 이현중·NBA/G리그 순위표는 정상 갱신됨. 완전 자동화가 필요하면 API-Sports Basketball/NBA API의 G리그 지원 여부를 별도 확인해야 함.

## 3. API-Football 무료 플랜 `page<=3` 제한 및 24/25 시즌 전환 (2026-12-20)
- **증상**: `players?team=X&season=2024&page=4` 호출 시 `{'plan': 'Free plans are limited to a maximum value of 3 for the Page parameter'}` 오류 발생. 기존 코드가 `"limit"` 문자열 때문에 이를 일일 한도 초과로 오판해 팀 스캔이 중단됨.
- **조치**: `collector/soccer.py`에 `PageLimitReached` 예외 및 `_PAGE_CAP` 캐싱을 추가해 팀당 최대 3페이지(60명)까지 안전하게 스캔하고 다음 팀으로 넘어가도록 수정. `config/config.json`은 `season.soccer: 2024`, `rescan_hours`/`match_refresh_hours`/`standings_refresh_hours: 720`으로 조정(유료 전환 시 `2026`, `72`, `6`, `12`로 복구).
- **남은 제한**: 팀당 4페이지 이후(유소년·임대 포함 60명 초과분)에 있는 선수는 무료 플랜에서 스캔되지 않을 수 있음.

## 4. API-Football 계정 정지 상태 (2026-12-26)
- **상태**: 계정 정지 상태로 호출 금지 지시 → 이번 patch4 검증에서 API-Football은 **한 번도 호출하지 않음**.
- **미검증 항목**: `/transfers`(임대 판단·`type: "Loan"`), 실제 `passAccuracy` 값(성공 개수인지 `%`인지)은 기존 `s2910.json`/`s356237.json`에 패스 기록이 없어 계정 해제 후 확인 필요.
- **대체 동작**: `supplements.py`(위키데이터 + `football-data.org`)로 축구 선수 27명과 주요 8개 리그 순위표·경기 일정을 정상 보완함.

## 5. `cdn.nba.com` 일정 JSON 403 차단 (2026-12-26, 해결됨)
- **증상**: `https://cdn.nba.com/static/json/staticData/scheduleLeagueV2.json` 호출 시 `403 Forbidden`.
- **조치**: `collector/supplements.py`의 `basketball()`에서 `nba_api.stats.endpoints.scheduleleaguev2.ScheduleLeagueV2`를 우선 사용하도록 수정(`177 gameDates` 정상 응답 확인). 단, GitHub Actions(클라우드 IP)에서는 기존과 동일하게 `stats.nba.com`이 차단될 수 있음.

## 6. 위키데이터(커뮤니티 데이터) 오래된 소속팀 / 수동 확인 필요 (2026-12-26)
- **증상**: 종료일(`P582`)이 비어 있는 오래된 기록이 남아 있음.
  - 현재 유럽·미국 목록에 포함된 확인 필요 선수: `홍윤상`(1. FC Nürnberg II, 2022~), `홍현석`(KAA 헨트, 2022~), `이동경`(FC 한자 로스토크, 2022~), `이지한`(SC 프라이부르크 II, 2022~), `박예은`(WSL), `케이시 페어`(NWSL).
  - `김지수`: `football-data.org`가 Brentford FC(PL 명단)로 덮어썼으나, 위키데이터 기반 `loan: true`(카이저슬라우테른 임대) 표시가 함께 남아 있음.
- **조치**: 일본·중국·태국·카타르 등 비유럽/비미국 팀이 `eu` 그룹에 들어가던 버그와 `(축구 선수)` 괄호 표기는 코드에서 수정함. 실제와 다른 선수·이적은 `config/transfers_manual.json` 또는 `config/overrides.json`으로 보정 가능.

## 7. 마이너리그 일부 경기장 투구 좌표 없음 / 브라우저 사진칸 미검증 (2026-12-26)
- **야구**: 더블A/하이A/싱글A 일부 경기장은 Statcast 투구 좌표(`pitches`)가 없고 타구 좌표(`spray`)만 제공됨(MLB·일부 루키 리그는 둘 다 정상).
- **사진칸(`web/photos.js`)**: Node 문법 검사(`node --check`)와 `smoke_front.js` 마크업 확인은 완료했으나, 실제 휴대폰 브라우저에서 사진 추가 → 새로고침 후 유지 → 삭제 동작은 사용자가 직접 확인 필요.
- **GitHub Actions 비공개 저장소 시간**: `watch.yml`이 30분마다 실행됨(48회/일). 저장소가 비공개라면 무료 월간 한도(2,000분)에 가까워질 수 있으니 GitHub Settings → Billing에서 사용량 확인 필요.
