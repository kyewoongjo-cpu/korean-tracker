# 해외파 코리안 트래커

해외 리그(축구·야구·농구)에서 뛰는 한국 선수를 자동으로 찾아 보여주는 앱의 **수집 프로그램 + 설정** 묶음이에요.

## 지금 상태 (솔직하게)
- ✅ 작성됨: 수집 프로그램 전체, 자동 실행 설정, 데이터 형식 문서, 가짜 데이터 테스트(통과)
- ⚠ **실제 API 로는 한 번도 실행해보지 못했어요.** 처음 실행하면 오류가 날 수 있고, 그걸 고치는 게 아래 1단계예요.
- ⏳ 앱 화면을 실제 데이터와 연결하는 작업(T8)과 배포는 아직이에요.

## 해야 할 일 (순서대로)
1. **Gemini CLI 설치** (무료). 공식 문서(geminicli.com)에서 윈도우 설치 방법을 확인하세요. Node.js 가 필요할 수 있고, 안내는 Gemini 가 도와줄 수 있어요.
2. 이 폴더를 압축 해제하고, 그 폴더 안에서 터미널(PowerShell)을 열어 `gemini` 를 실행해요.
3. Gemini 에게 이렇게 말해요:
   **"GEMINI.md 를 읽고 T1 부터 끝까지 진행해줘. 내가 해야 하는 일만 알려줘."**
4. 중간에 Gemini 가 요청하는 것만 하세요(가입, 키 발급, 저장소 만들기).

## 본인이 직접 해야 하는 일 (한 번만)
- GitHub 가입 · API-Football 가입과 키 · 네이버 검색 API 키 · YouTube Data API 키 · DeepL 무료 키 · Cloudflare Pages 연결
- 요금제와 무료 한도는 가입 화면에서 최신으로 확인하세요(바뀔 수 있어요).

## 폴더 설명
- `collector/` 수집 프로그램(soccer / baseball / basketball / media / run_all)
- `config/` 리그 목록, 한글 이름(`names_ko.json`), 수동 보정(`overrides.json`)
- `web/` 앱이 올라가는 폴더(`web/data` 는 수집 결과)
- `.github/workflows/update.yml` 6시간마다 자동 실행
- `docs/` 데이터 형식, 화면 디자인 기준
- `tests/` 가짜 데이터 테스트: `python tests/test_offline.py`
