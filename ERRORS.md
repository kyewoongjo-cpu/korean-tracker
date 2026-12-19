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
