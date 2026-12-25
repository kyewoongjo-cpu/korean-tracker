# 패치 적용 지시 (AI 코딩 도구용)

사용자는 코딩을 모릅니다. 쉬운 한국어로 설명하고 명령은 직접 실행하세요. `.env`는 열어 읽지 마세요.

## 적용
1. 프로젝트 폴더를 통째로 백업(복사)한다.
2. 이 압축의 파일을 같은 경로에 덮어쓴다. (web/app.js, web/charts.js, collector/baseball_extra.py, collector/watch.py, .github/workflows/watch.yml 은 새 파일)
3. `python tests/test_offline.py`, `python tests/test_patch.py` 실행. (node 가 있으면 `node tests/smoke_front.js web/data` 도)
4. 로컬 서버로 web/ 를 열어 화면과 뒤로가기 동작을 확인한다.

## 실제 호출로 아직 검증 안 됨 → 하나씩 실행해 확인·수정
- 야구(키 불필요): `python -c "from collector import baseball,common; baseball.run(common.load(common.ROOT/'config'/'config.json'))"`
  - feed/live 타구 좌표·투구 좌표, /schedule, /transactions, 선수 사진 URL, 레벨별 gameLog
- 농구: basketball.run 실행. `shotchartdetail.ShotChartDetail` 인자 이름과 G리그 지원 여부 확인
- 영상: media.run 실행. `OFFICIAL_CHANNELS` 의 채널 이름이 실제 channelTitle 과 일치하는지 확인(결과가 0개면 실제 채널명을 보고 보정). 하루 검색 100회 한도 주의
- 축구: **API-Football 계정이 정지 상태**. 사용자가 대시보드에서 해결하기 전에는 호출하지 말 것. 새 계정을 만들게 하지 말 것.
  - 해결 후: /transfers(임대 판단)가 무료 플랜에서 되는지, type 값이 "Loan" 인지 확인
- watch: `python -m collector.watch` 실행 확인. 저장소가 비공개면 GitHub Actions 무료 시간(월 한도)을 확인하고, 넘을 것 같으면 watch.yml 의 주기를 늘릴 것
- 배포 후 GitHub Actions 에서 실패가 없는지 확인

## 주의
- 가짜 수치를 만들지 말 것. 데이터가 없으면 안내 문구를 그대로 둔다.
- 축구 히트맵·패스맵 좌표는 현재 소스에 없음. 약관을 어기는 스크래핑으로 채우지 말 것.

## 2차 추가분 (이전 패치를 포함한 누적본)
- 새 파일: config/windows.json, config/transfers_manual.json, collector/calendar_rules.py, collector/supplements.py, collector/transfers.py, tests/test_patch2.py
- `python tests/test_patch2.py` 실행
- 새 키(선택, 무료): football-data.org 가입 → `.env` 에 `FOOTBALL_DATA_KEY=` 추가, GitHub Secrets 에도 같은 이름으로 추가. 사용자에게 가입 화면을 안내하고 키는 직접 넣게 할 것
- 실제 호출로 확인할 것: 위키데이터 SPARQL 결과(한국 선수 수, 소속팀 정확도), football-data.org 무료 플랜에서 `competitions/{code}/teams` 에 squad 와 nationality 가 오는지, cdn.nba.com 일정 JSON 접근
- 실행: `python -m collector.run_all` (API-Football 은 정지 상태라 축구 1단계는 실패로 기록되고, 보완 소스 단계가 이어서 실행됨)
- 첫 실행 뒤 이적시장 목록을 사용자와 함께 확인하고, 틀리거나 빠진 것은 config/transfers_manual.json 에 추가

## 3차 추가분 (이 압축은 1~3차 누적본, 파일명 korean-tracker-patch3.zip)
- web: 순위표 목록(index.json 의 standingsList), 평균 비교 막대, 90분당, 커리어 합계, 경기 대회 선택
- collector/baseball.py: 올 시즌 전체 경기 좌표(실행당 선수별 새 feed 40개). 실행 시간과 cache 용량을 확인하고 크면 줄일 것
- config/names_ko.json: 이름 추가(기존 항목 보존해서 합칠 것)
- 축구 경기 기록의 passAccuracy 가 '성공 개수'인지 '%'인지 실제 데이터로 확인

## 4차 추가분 (파일명 korean-tracker-patch4.zip, 1~4차 누적)
- web/photos.js 새 파일. 실제 브라우저에서 사진 추가·새로고침 후 유지·삭제를 확인할 것. 사진은 업로드하지 않는다.
