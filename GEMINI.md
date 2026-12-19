# 작업 지시 (Gemini CLI 용)

## 사용자
- 코딩 지식이 **전혀 없는** 윈도우 사용자. 쉬운 한국어로 설명하고, 명령어는 **직접 실행**할 것.
- 사용자에게 매번 허락을 구하지 말고 합리적으로 진행. 결제·계정 삭제 같은 되돌리기 어려운 일만 확인.
- 사용자가 해야 하는 일(가입, 키 발급, 결제, 저장소 만들기)은 **화면에서 어디를 누르는지** 한 번에 하나씩 안내.
- API 키는 채팅에 붙여넣게 하지 말고 `.env` 파일(내 컴퓨터)과 GitHub Secrets(자동 실행)에 넣게 안내.

## 프로젝트
해외 리그의 한국 선수(축구·야구·농구)를 자동 수집해서 보여주는 앱. 구조:
`GitHub Actions(6시간마다) → collector(Python) → web/data/*.json → 정적 호스팅(Cloudflare Pages, web 폴더) → 앱(PWA)`
- 코드는 이미 작성돼 있음(`collector/`). **다만 실제 API 로 한 번도 실행해보지 않았음.** 응답 형식이 달라 오류가 날 수 있으니, 실제 호출 결과를 보고 고칠 것.
- 오프라인 테스트: `python tests/test_offline.py` (가짜 응답으로 흐름 검증, 현재 통과). 코드를 고친 뒤에도 통과해야 함.
- 데이터 형식: `docs/DATA_SCHEMA.md`. 화면 디자인 기준: `docs/frontend-prototype.html`.
- 가짜 수치를 화면에 표시하지 말 것. 데이터가 없으면 "-" 또는 항목 숨김.

## 알려진 위험 (정직하게 확인하고 사용자에게 알릴 것)
- 축구: API-Football 무료 플랜은 하루 100회·분당 10회(코드에 6.5초 간격 대기를 넣어둠). 한 번 실행에 10분 이상 걸릴 수 있음. 호출 한도(무료는 하루 100회 수준). `API_FOOTBALL_DAILY_BUDGET` 으로 조절. 팀 수백 개를 며칠에 나눠 스캔하는 구조. 시즌 중 이적한 선수는 소속팀이 잘못 잡힐 수 있음 → 확인.
- 축구: API-Football 은 히트맵·xG 를 주지 않음 → 히트맵 영역 숨김(대체 소스를 찾지 말고 사용자에게 보고).
- 농구 대안: API-Sports 에도 NBA·Basketball API 가 있음(같은 계정·키, 무료 플랜 있음). nba_api 가 막히면 이쪽에서 G리그 지원 여부를 확인.
- 농구: `collector/basketball.py` 는 nba_api 인자·함수 이름을 검증하지 못했음. 안 되면 수정. stats.nba.com 이 GitHub 서버 IP 를 막으면 대안(예: 다른 무료 소스 조사, 또는 `config/overrides.json` 의 include_ids 로 선수만 수동 지정)을 제시.
- 야구: `rosterType`, `sportId`(11~14, 16) 값, 마이너 순위 구조는 호출로 확인.
- 축구 리그 ID(`config/config.json`)는 기억 기반 → `python -m collector.verify_leagues` 로 검증 후 수정. 이탈리아 3부처럼 조(그룹)가 여럿인 리그는 따로 추가해야 함.

## 작업 순서
- **T1** 환경 점검: Python 3.12 확인(없으면 설치 안내), `pip install -r requirements.txt`, `python tests/test_offline.py`.
- **T2** 사용자와 함께 키 발급 → `.env` 작성(`.env.example` 복사). API-Football, YouTube Data API (네이버는 신규 개발자센터 등록이 중단되어 기본은 건너뜀: 키가 없으면 Google 뉴스 한국어판으로 대체됨. 원하면 NAVER API HUB 키를 `NCP_APIGW_API_KEY_ID` / `NCP_APIGW_API_KEY` 로 넣고 응답 형식 확인), DeepL(선택: 신규 무료 가입이 중단됐을 수 있고 카드 등록을 요구할 수 있음 → 안 되면 번역 없이 진행하거나 다른 번역 API 를 사용자에게 제안). (요금제·무료 한도는 가입 화면에서 최신 확인해서 알려줄 것)
- **T3** `python -m collector.verify_leagues` 실행, 틀린 리그 ID 수정.
- **T4** 축구 실행(`API_FOOTBALL_DAILY_BUDGET` 을 작게): 순위·한국 선수 발견·경기·커리어가 JSON 에 제대로 들어가는지 확인하고 오류 수정.
- **T5** 야구 실행, 확인, 수정. 기대 선수: 이정후, 김하성, 김혜성, 송성문, 고우석 등.
- **T6** 농구 실행, 확인, 수정(또는 대안 제시). 기대 선수: 이현중(G리그).
- **T7** 뉴스·번역·영상 확인. `index.json` 의 `unknownKoreanNames` 를 보고 `config/names_ko.json` 에 한글 이름 추가.
- **T8** 프론트엔드: `docs/frontend-prototype.html` 의 화면 흐름·디자인을 유지해서 `web/index.html` 로 옮기고, 샘플 데이터를 `web/data` 의 JSON 읽기로 교체(`docs/DATA_SCHEMA.md` 참고). 포함할 것: 축구(유럽 나라별/미국)·야구(메이저/마이너)·농구(NBA/G리그), 선수 상세(상세정보/경기/커리어/시즌/매체), 경기 상세, **리그 순위표와 선수 소속팀 순위**, 뉴스(한국/현지), 유튜브 영상(`https://www.youtube.com/embed/{videoId}`), 라이브 링크 버튼(`liveLinks`), "마지막 갱신 시각". PWA(홈 화면 설치)용 manifest 추가.
- **T9** 배포: GitHub 저장소 생성·업로드, Secrets 등록(`API_FOOTBALL_KEY`, `YOUTUBE_API_KEY`, 가진 것만: `NCP_APIGW_API_KEY_ID`, `NCP_APIGW_API_KEY`, `DEEPL_API_KEY`). workflow 의 env 에도 NCP 두 줄을 추가, Actions 수동 실행으로 확인, Cloudflare Pages 연결(빌드 명령 없음, 출력 폴더 `web`).
- **T10** 폰에서 열어 홈 화면에 설치하고 동작 확인. 마지막에 "앞으로 사용자가 할 일 / 가끔 점검할 일 / 알려진 한계" 를 한 장으로 정리해서 전달.
