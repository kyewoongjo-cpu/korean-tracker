# 진행 상황 (PROGRESS.md)

마지막 업데이트: 2026-12-30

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

## Patch 4 적용 및 실호출 검증 (2026-12-26)
- [x] **P4-1** `korean-tracker-patch4.zip` 덮어쓰기 및 `config/names_ko.json` 합치기 완료 (기존 53개 모두 보존 + 패치 36개 + 신규 발견 선수 한글 이름 추가 → 109개 항목). `config/config.json` 유지(`video_refresh_hours`만 YouTube 100회/일 한도 보호를 위해 `12`→`24` 조정).
- [x] **P4-2** `.github/workflows/watch.yml`에 `NCP_APIGW_API_KEY_ID`, `NCP_APIGW_API_KEY` 추가 완료.
- [x] **P4-3** 오프라인 테스트 4종 통과: `test_offline.py`, `test_patch.py`, `test_patch2.py`, `smoke_front.js web/data` (초기 566화면 오류 0개 → 실데이터 1,146화면 오류 0개).
- [x] **P4-4** 야구(`baseball.run`) 실호출 통과: 231팀 7,840명 스캔, 한국 출생 **16명** (9분 20초, `feed/live` 신규 283개 저장 / **`cache/mlb_games` 용량 0.16 MB**). 이정후(143경기·타구 136·투구 600), 김혜성(43경기·타구 82·투구 481), 김하성(51경기·타구 65·투구 462), 송성문(78경기·타구 44·투구 283), 사진 URL `200 OK`, 이동 기록(`moves`) 정상. `baseball_extra.py`에 `requests.Session()` 재사용 추가.
- [x] **P4-5** 농구(`basketball.run`) 실호출 통과 (4.2초): `이현중`(Rip City Remix, 정규시즌 2경기, `ShotChartDetail` **샷차트 20슛 정상** — G리그 지원 확인). `cdn.nba.com` 일정 403 오류는 `nba_api` `ScheduleLeagueV2`로 수정(`177 gameDates` 정상).
- [x] **P4-6** 보완 데이터 실호출 통과:
  - **위키데이터 SPARQL**: 축구 845명·야구 189명·농구 11명 정상 조회. 일본·중국 등 비유럽/비미국 팀이 `eu` 그룹에 들어가던 버그 및 `(축구 선수)` 괄호 표기 제거 수정.
  - **football-data.org**: 8개 리그(`PL`, `ELC`, `PD`, `BL1`, `SA`, `FL1`, `DED`, `PPL`) 스캔 성공(239.7초), 한국 선수 **13명**(김지수·배준호·엄지성·백승호·이강인·김민재·황희찬·설영우·옌스 카스트로프·정우영·황인범·이현주·송민규) 및 순위표 8개·경기 일정 12~18경기 정상. 캐시 유효시간(5.5시간) 추가해 중복 호출 방지.
  - **축구 병합**: 총 **27명**(API-Football은 정지 상태라 미호출). 이적시장 `transfers.json` 3건 생성(고우석·황희찬·이강인).
- [x] **P4-7** 뉴스·영상(`media.run`) 실호출 통과: **네이버 API HUB** 정상 작동(44/44명 전원 수집), 현지 뉴스 39/44명, 공식 유튜브 영상 24/44명. `media.py`에서 라틴 악센트/접속사(`Atlético de Madrid` 등) 정규화 및 `FIBA`/`FIBA Basketball`/`MLS`/`KFA` 공식 채널 추가. `common.http_json` 오류 메시지의 API 키 마스킹 추가.
- [x] **P4-8** `python -m collector.watch` 실행 정상 (`새로 끝난 경기 없음`, exit 0). 전체 색인(`index.json`): 선수 **44명**, 한글 이름 미등록 **1명**(`Jayden Kim`), 순위표 **52개**, 이적 **3건**.
- [x] **P4-9** GitHub 배포 완료 (`d1a6f2d`): 원격 자동 갱신 이력(`c8ab9f3`, 2024 축구 스캔 54팀·8명 캐시 보존) 병합 후 `origin/main` 푸시 완료. (`.env` 및 `korean-tracker-patch4.zip` 제외 확인)

## Patch 5~7 및 종목별 보강 (2026-12-26 밤 ~ 2026-12-27 새벽)
- [x] **P5~7** `patch5/6/7` 적용 (`f0ed8f9`): `breaker`(API-Football 차단·원복 방지), 즐겨찾기, 선수 추가, 라이브·중계 화면 추가
- [x] 축구 27명(전체 44명) 목록 복구 및 `extra_players.json` 초기화 (`6ad2763`)
- [x] 농구(G리그) 보강 (`d38ac95`, `e293f63`, `9685081`): G리그 쇼케이스 경기(14경기·샷차트 135슛) 수집, NBA/G리그 예정 경기 전체 표시(8경기 제한 해제), G리그 정규·쇼케이스 시즌 기록 및 샷차트 분리 표시
- [x] 야구 보강 (`1e35db9`, `6e47821`, `0a2aba5`): MLB+마이너 레벨별 커리어·경기 수집 및 마이너리그 높은 순 정렬, 시즌 탭 레벨별 표·그림 연동 및 투수/타자 라벨 구분, 마이너리그 남은 경기 좌표 100개 일괄 보충(김혜성·조원빈·엄형찬·김성준)

## 공통 화면 개편 및 배포 (2026-12-27)
- [x] **라이브 · 오늘 경기** 별도 화면 전환 (`web/live.js`): 메인 화면 드랍다운 제거 → 누르면 전용 화면 진입(`‹ 뒤로`·폰 뒤로가기 지원), **전체 / ⚽ 축구 / ⚾ 야구 / 🏀 농구** 탭 및 종목별 구역 분리 표시, 기존 공식 중계 화면·새로고침 버튼 유지
- [x] **즐겨찾기** 개편 및 위치 이동 (`web/favorites.js`): 메인 화면 맨 아래로 이동, 누르면 전용 화면 진입, **전체 / ⚽ 축구 / ⚾ 야구 / 🏀 농구** 탭 및 카테고리별 정렬, 카드 우측 `★` 바로 해제 버튼 추가
- [x] **＋ 원하는 선수 추가** 버튼을 즐겨찾기 화면 안(하단 `선수 관리` 구역)으로 이동 (메인 화면 하단에는 `★ 즐겨찾기`만 유지)
- [x] 화면 이동·상태·캐시 버전 갱신 (`web/app.js`, `web/index.html` → `app.js?v=20261227d`, `favorites.js?v=7`, `live.js?v=8`)
- [x] 검증 통과: 문법 검사(`node --check`), `smoke_front.js web/data`(1,154화면 문제 0개), 라이브·즐겨찾기 시나리오 22개 + 원하는 선수 추가 이동 6개 항목 모두 통과
- [x] GitHub 배포 완료: 원격 자동 데이터 갱신 5건 병합 후 푸시 (`e20d2c8`, `7daaff5`)

## 이적시장 한글 이름 버그 수정 및 최신 데이터 반영 (2026-12-30)
- [x] GitHub 최신 자동 갱신 커밋 16건 반영 (`3a49317` → `6058565`, 2026-12-30 21:43 KST 데이터)
- [x] 이적시장 한글 이름 처리 버그 수정 (`collector/supplements.py`, `collector/transfers.py`):
  - 원인: `name_key()`가 한글을 모두 지워 모든 한국 선수 이름이 빈 문자열(`""`)로 취급됨 → ① 모든 이적 선수가 이현중(`k1631253`) ID로 잘못 연결됨 ② 같은 달 이적한 선수가 중복으로 삭제됨(2026-07 이강인 누락)
  - 수정: `name_key()`에 한글(`가-힣`) 유지, `transfers.merge()`에서 영문/한글 기준 중복 판별, `transfers.resolve_ids()`로 종목·이름 검증 후 ID 연결(명단 밖 선수는 `None`)
- [x] `web/data/transfers.json`·`web/data/index.json` 재생성: 총 **4건** 복구 및 ID 교정 (고우석 `None`, 황희찬 `wQ18551518`, 홍석주 `wQ110268350`, **이강인 `wQ16174734` 복구**)
- [x] 회귀 테스트 추가(`tests/test_patch2.py`) 및 전체 테스트 통과 (`test_offline.py`, `test_patch.py`, `test_patch2.py`, `smoke_front.js` 1,154화면 오류 0개)

## 참고
- Python 경로: `%LOCALAPPDATA%\Programs\Python\Python312\python.exe` (현재 세션 기준 PATH 미반영 가능)
- `git`: `%LOCALAPPDATA%\Programs\MinGit\cmd\git.exe` (현재 세션 기준 PATH 미반영 가능)
- GitHub 저장소: `https://github.com/kyewoongjo-cpu/korean-tracker` (초기 코드/데이터 업로드 완료)
