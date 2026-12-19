# 진행 상황 (PROGRESS.md)

마지막 업데이트: 2026-12-20

- [x] **T1** 환경 점검: Python 3.12.9 설치 완료(`winget` 구버전이라 python.org 공식 설치 파일 사용), `requests`·`nba_api` 설치, `tests/test_offline.py` 통과
- [x] **T2** 키 확인 (값 출력 없이 상태만 확인): `API_FOOTBALL_KEY` 채워짐, `YOUTUBE_API_KEY` 채워짐, 네이버/DeepL 비어있음(Google 뉴스 한국어판 + 현지 원문 제목 사용)
- [x] **T3** 축구 리그 ID 검증 완료: 전체 리그 목록 1회 호출로 `config.json` 36개 ID 전부 정상 확인 (모두 2026 시즌 활성, 오류 0개). 이탈리아 3부(Serie C)는 138/942/943 3개 조, 스페인 3부(Primera RFEF)는 435/436 2개 조 확인(무료 플랜 한도상 기본 36개 유지)
- [x] **T4** 축구 수집 테스트 완료(무료 플랜 제한 확인): API-Football 무료 플랜은 2022~2024 시즌만 조회 가능하고 `next`/`last` 파라미터 차단됨(`ERRORS.md` 기록). `collector/soccer.py`를 시즌 전체 경기 1회 조회·로컬 선별, 커리어 연도별 예외 처리, 분당 `rateLimit` 62초 재시도로 개선. 2024 시즌에서 `Kim Min-Jae`(`Korea Republic`, `id=2897`) 정상 판별·상세 데이터 확인.
- [x] **T5** 야구 수집 테스트 완료: `collector/baseball.py`에 `requests.Session()`·200명 묶음 조회·진행률 로그 적용 → 231개 팀 7,841명 스캔 **1분 17초**, 한국 출생 **16명** 발견(이정후, 김하성, 김혜성, 송성문, 문서준 등 + 마이너 11명). MLB/마이너 순위표 6개 파일 정상. (고우석은 현재 로스터 미포함)
- [x] **T6** 농구 수집 테스트 완료: `collector/basketball.py` 개선(`country_nullable='South Korea'` 1회 호출, G리그 `Showcase` 자동 전환, `LeagueStandingsV3`, `PlayerCareerStats` 추가, G리그 쇼케이스 통합 순위 그룹 `G리그 전체` 수정). **이현중**(Rip City Remix, 17/31위, 14경기 14.6점/7.1리바/2.3어시), NBA 30팀·G리그 31팀 순위표 수집 성공!
- [x] **T7** 뉴스·영상·한글 이름 확인 완료: Google 뉴스 RSS `429` 차단 해결(`User-Agent` 헤더 + 1.5초 대기 + 한국/현지 분리 + 성공 시에만 `newsUpdated` 갱신), YouTube Data API 정상(영상 4개씩). `config/names_ko.json`에 확인된 한글 이름 11명 추가(`unknownKoreanNames`에는 `Jayden Kim` 1명만 남음). `web/data/index.json`(17명, 28파일 216KB) 생성.
- [x] **T8** 프론트엔드 및 PWA 구현 완료: `web/index.html`에 `docs/frontend-prototype.html` 디자인/흐름 유지해 실제 JSON(`web/data/`) 연결, 가짜 데이터/히트맵/xG 제거, `node --check` 문법 통과, `web/manifest.json` + 아이콘 PNG 2종(`icon-192.png`, `icon-512.png`) 생성.
- [x] **T9** GitHub 저장소·Secrets·Actions·Cloudflare 배포 완료: Secrets 2개 등록, Actions 수동 실행 성공(`c23c2fd`), `https://korean-tracker.kyewoongjo.workers.dev` 자동 재배포 확인. 야구(16명+순위표 6개)·뉴스(한국/현지)·YouTube(4개) GitHub 서버 정상 갱신. 단, 농구(`stats.nba.com`)는 약 3분 후 미갱신(IP 차단/타임아웃 추정, 기존 이현중·순위표 유지), 축구는 무료 플랜 시즌 제한(0명, `ERRORS.md` 기록).
- [x] **T10** 폰 설치 확인 및 최종 한 장 정리 완료: `https://korean-tracker.kyewoongjo.workers.dev` 모바일 정상 동작 확인. 추가 요청 반영해 축구 시즌을 무료 플랜 허용 범위인 `2024`(24/25 시즌)로 전환, 1부 리그 우선 스캔 + `page<=3` 제한 우회 + `standings/match/rescan` 주기 `720시간` 최적화 적용. 36개 리그 순위표 + 13개 팀 스캔 완료(황의조·김지수 발견, 뉴스/영상 자동 수집, 전체 19명). 나머지 팀은 GitHub Actions가 하루 90회씩 자동 이어서 스캔.

## 참고
- Python 경로: `%LOCALAPPDATA%\Programs\Python\Python312\python.exe` (현재 세션 기준 PATH 미반영 가능)
- `git`: `%LOCALAPPDATA%\Programs\MinGit\cmd\git.exe` (현재 세션 기준 PATH 미반영 가능)
- GitHub 저장소: `https://github.com/kyewoongjo-cpu/korean-tracker` (초기 코드/데이터 업로드 완료)
