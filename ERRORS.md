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
