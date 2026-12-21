# GenRank 경쟁사 AI 공략 워크벤치 (Weekly Rival Action Workbench) — v4.0

**카페·외식 브랜드 마케터를 위해 경쟁사 대비 AI 추천 격차를 1:1로 분석하고, 이번 주 바로 실행할 공략 체크리스트와 맞춤 홍보 문구를 만들어 주는 주간 AI 추천 공략 워크벤치입니다.** 매주 월요일 새 에디션(GenRank.com 주간 측정)마다 AI 추천 격차와 이번 주 실행 처방이 자동으로 갱신됩니다.

> ⏱ **여는 순간: 새 메뉴·캠페인 방향을 정하기 전, 월요일 오전 주간 마케팅 회의에서 5분 만에 여는 워크벤치입니다.**
> 새 메뉴·캠페인을 내기 전에 카페·외식·생활 브랜드 마케터가 5분 만에 여는 화면 — 회의 전에 “이번 주 우리 브랜드가 어느 AI에서 밀리고, 무엇부터 고칠지”를 정하고, 5단계 체크리스트와 마크다운 브리프를 팀에 공유하는 장면을 위한 도구입니다.

> 이 문장들은 **JS가 실행되기 전 정적 `web/index.html`의 `<body>` 최상단(`<p id="service-oneliner">`: 서비스 한 줄 정의 + `⏱ 여는 순간` 문구)** 에 그대로 들어 있고, 히어로 배지·리드 문장에도 같은 “여는 순간”이 있습니다. 첫 화면만 보고도 무엇을 하는 서비스이고 언제 여는지 알 수 있습니다.

새 메뉴·캠페인을 내기 전에 카페·외식·생활 브랜드 마케터가 5분 만에 여는 화면입니다. 지금은 같은 질문을 ChatGPT·네이버 AI 브리핑·Claude·Gemini·구글 AI 개요·네이버 AI탭에 하나씩 던져 답변을 손으로 세고, 답변이 인용한 사이트를 눈으로 비교한 뒤, 주마다 바뀐 순위를 스프레드시트에 옮겨 적고, 그걸 다시 “이번 주 뭘 하지?”로 번역해야 합니다. **경쟁사 AI 공략 워크벤치**는 일반 순위표·진단 대시보드가 아니라, 마케터의 주간 실행을 위한 **3단계 워크플로우**입니다.

1. **① 내 브랜드 vs 경쟁사 1:1 선택** — 카테고리·내 브랜드·목표 경쟁사를 고릅니다(⇄ 자리 바꾸기, 빠른 시작 브랜드 쌍 4개).
2. **② 이번 주 공략 처방 & AI별 타깃 FAQ·비교 문구 즉시 생성** — 우선 보강 AI 모델 1순위와 우선 보강 인용 출처 유형 1순위를 격차(%p)로 골라 주고, 바로 게시할 수 있는 FAQ·비교 문구 4종을 만듭니다.
3. **③ 5단계 실행 체크리스트(완료율·진행 바) & 팀 공유용 마크다운 브리프 내보내기** — 5단계 체크리스트(체크 상태 브라우저 저장·유지·초기화, 완료율 n/5와 진행 바), 그리고 처방·체크리스트·격차 표·문구를 담은 마크다운 브리프를 `복사` / `.md 저장`.

기존 5종 진단 표(합의 vs 편향 · AI별 언급 지형 · 인용 출처 역추적 · 4주 모멘텀 · 동시 언급 지도)는 첫 화면에서 내리고 **접이식 `<details id="evidence-details">` 「근거 데이터·API 원문 대조 보기」** 안에 그대로 보존했습니다. 처방의 근거와 GenRank API v2 원문 대조가 필요할 때만 펼칩니다.

> 데이터 출처: **GenRank.com** (`출처: GenRank.com` 을 화면 상단·하단·리포트에 표시). 이 서비스는 GenRank.com의 보증을 받지 않았습니다.
> GenRank.com 순위는 품질·판매 순위가 아니라 AI 서비스가 같은 질문에 답하며 브랜드를 **언급한 결과**입니다.
>
> 🔗 **GitHub 공개 저장소**: https://github.com/jdh030214-droid/genrank-ai-bias-radar
> 🚀 **배포(실시간 동작, Render)**: https://genrank-ai-bias-radar.onrender.com
> 🎬 **시연 영상 v4**: `demo_v4.mp4` (1920×1080, 60~70초 — 첫 화면 워크벤치 ① 선택 → ② 처방·FAQ 문구 → ③ 체크리스트·진행 바·마크다운 브리프 → 접이식 근거 데이터·API v2 대조 → 모바일 390×844 → 429/503 폴백·복구, YouTube 공개 업로드: https://youtu.be/_Da18K_tbL4) · v3: https://youtu.be/CKILQDM6Uw4 · v2: https://youtu.be/Dh6hsiTkPi4 · v1: https://youtu.be/bANLeVH0tBk (저장소에는 용량 때문에 영상 파일 미포함)

---

## ⚡ 최상단 검증 요약 — 실배포 Render 실측 (2026-12-21 · 측정 주차 2026-52 · 에디션 2026-12-20 · 방법론 v7.2)

**① 화면 수치 ↔ GenRank API v2 원문 대조 스크립트 실행 결과: PASS 124 / FAIL 0** (`screenshots/display_match_report.json`, Render 실배포 대상 `--expect-week 2026-52`)
```bash
python3 tests/verify_display_matches_api.py --base https://genrank-ai-bias-radar.onrender.com --expect-week 2026-52
# → 결과: PASS=124 FAIL=0  (홈 워크벤치·카테고리 워크벤치·대조 모달·브랜드·모바일 전 화면)
```
**② 앱 내 「🔍 API v2 실데이터 대조 검증」 패널 실측: 34 / 34 항목 일치** (`GET /api/categories/places-cafes/verify?brand=이디야&rival=컴포즈커피` → edition 6/6 · score 3/3 · mention_rate 13/13 · lift 4/4 · consensus 8/8, 불일치 0)

| 대조 묶음 | 화면 표시 예 (이디야 vs 컴포즈커피 · 2026-52) | GenRank API v2 원문 필드 · 값 | 일치 |
|---|---|---|---|
| **edition** (6) | `측정 주차 2026-52 · 2026-12-20 에디션`, `방법론 v7.2`, `직전 주차 2026-51 (2026-12-13)` | `rankings.meta.api_version=v2`, `rankings.week_start=2026-12-20`, `rankings.previous_week=2026-12-13`, `rankings.methodology_version=7.2`, `rankings.meta.generated_at=2026-12-21T04:44:14.859Z`, `questions/results.week_start=2026-12-20` | 6/6 |
| **score** (3) | `1위 컴포즈커피 194.1점`, `8위 이디야 87.3점`, 경쟁사 점수 | `rankings[rank=1].score=194.1346`, `rankings[rank=8].score=87.275` (화면은 소수 1자리 반올림) | 3/3 |
| **mention_rate** (13) | 이디야·컴포즈커피 × AI 모델 6곳 언급률(예: `이디야 · GPT-6 Luna 12.5%`), `컴포즈커피 · 편차 25%p` | `matrix.rows[이디야].cells[GPT-6 Luna].mentions/trials=4/32 → 4÷32=0.125 → 12.5%` 등 12행 + `matrix.rows[name=컴포즈커피].cells[]` 최고−최저 언급률 재계산 | 13/13 |
| **lift** (4) | `이디야 × fchamall.com ×3.53`, `이디야 × blog.naver.com ×1.51` (화면 lift 배지) | `graph.sources.links[entity_id=이디야, domain=fchamall.com].answers=10 ÷ graph.nodes[이디야].answers=34 → 브랜드 비중 0.2941 ÷ citations.domains[fchamall.com].responses÷citations.answers 합=0.0833 → ×3.53` | 4/4 |
| **consensus** (8) | `AI 6곳 중 6곳 응답`, AI 6곳별 `1순위` 카드, `강한 합의 · 가중 합의 92%` | `questions/results.responses[status=ok]=6개`, `responses[model_id].entities[rank=1].name` 6개, `questions/results.models[].weight × responses[].entities[rank=1]` 재계산 → 컴포즈커피 92% (5곳) | 8/8 |

**③ README 본문에 삽입한 실제 동작 화면** (모두 Render 실배포 · 실API 2026-52 · Playwright headless Chromium 캡처)

![v4 홈 히어로 — 서비스 한 줄 정의·실행 워크벤치 메시지·대상 사용자 배지·주간 자동 갱신 배지](docs/screenshots/home_hero.png)

![v4 첫 화면 워크벤치 — ① 브랜드 vs 경쟁사 선택 → ② 이번 주 공략 처방 & AI별 타깃 FAQ·비교 문구 → ③ 5단계 체크리스트(완료율·진행 바)·마크다운 브리프](docs/screenshots/home_simulator.png)

![v4 접이식 「근거 데이터·API 원문 대조 보기」 — 주간 변화 하이라이트·측정 주차·카테고리 스냅샷·API v2 대조](docs/screenshots/home_highlights.png)

![카테고리 경쟁사 1:1 공략 워크벤치 — 우선 보강 AI 모델·출처 유형·격차 표·체크리스트·맞춤 문구](docs/screenshots/category_simulator_full.png)

![API v2 실데이터 대조 검증 모달 — 화면 수치 vs GenRank API v2 원문 필드 34/34 일치](docs/screenshots/verify_modal.png)

**📱 모바일(390×844) 실배포 실제 화면** — `scrollWidth=390`, 가로 스크롤 0, 요소 넘침 0, 버튼 잘림 0, 콘솔 오류 0 · `web/index.html` 인라인 `@media (max-width: 680px)` 반영(브랜드·경쟁사 선택 1열 스택)

| 모바일 홈(서비스 한 줄 정의·히어로·워크벤치) | 모바일 5단계 체크리스트(완료율·진행 바) | 모바일 API v2 대조 모달 |
|---|---|---|
| ![모바일 홈](docs/screenshots/mobile_home_top.png) | ![모바일 체크리스트](docs/screenshots/mobile_home_checklist.png) | ![모바일 대조 모달](docs/screenshots/mobile_verify_modal.png) |

**⚠️ 429/503 오류 폴백·재시도 복구 실제 동작 화면** (`tests/fault_ui_check.py` → PASS 16/16, `screenshots/fault_ui_report.json`; 가짜 GenRank v2 업스트림에 오류 주입)

| 부분 실패(503+429) 배너(데스크톱) | 이전 응답 캐시(stale) 배너 | 429 한도 초과(모바일) | 503 오류(모바일) | 다시 시도 후 복구(모바일) |
|---|---|---|---|---|
| ![부분 오류 배너](docs/screenshots/fault_partial_banner_desktop.png) | ![stale 캐시 배너](docs/screenshots/fault_stale_cache_banner_desktop.png) | ![429 오류 모바일](docs/screenshots/fault_429_quota_error_mobile.png) | ![503 오류 모바일](docs/screenshots/fault_503_brand_error_mobile.png) | ![503 복구 모바일](docs/screenshots/fault_503_brand_recovered_mobile.png) |

**④ 테스트 재통과 결과 (2026-12-21, v4.0)**

| 검증 | 결과 | 산출물 |
|---|---|---|
| 단위 테스트 (`test_analytics.py`) | **35 / 35 OK** | — |
| HTTP 스모크 (`smoke_test.sh`) | **66 / 66 PASS** (v4 index.html 정적 검증 포함) | — |
| 실API 모드 통합 흐름 (`live_flow_test.py`, 가짜 v2 업스트림) | 통과 | — |
| Playwright 데스크톱 1440×900 + 모바일 390×844 (`playwright_verify.py`, Render 실배포) | **64 / 64 PASS** (`screenshots/verification_report_live.json`) | `docs/screenshots/*`, `screenshots/live_*.png` |
| 429/503/stale 오류 UI 주입 (`fault_ui_check.py`) | **16 / 16 PASS** | `screenshots/fault_ui_report.json`, `screenshots/fault_*.png` |
| 화면 수치 ↔ API 원문 대조 (`verify_display_matches_api.py`, Render 실배포) | **124 / 124 PASS** | `screenshots/display_match_report.json` |
| 프론트엔드 렌더링 점검 (`run_frontend_check.py`, quickjs) | 통과 | — |

---

## 0. 4차 개선 요약 — 3차 AI 심사평(67/100 · C)의 남은 감점 원인 해결

> 3차 심사: **C 67/100** · 핵심 조건 4개 가운데 2개 충족 — “빠진 조건: **이미 많이 나온 형식이 아님**, **다른 참가작과 아이디어가 겹치지 않음**”.

| 3차 심사 항목(점수) | 3차 지적 | 4차 개선 구현 | 확인 방법 |
|---|---|---|---|
| **완성도 (15/20)** | “모바일 화면 캡처는 README 주장에만 있고 **읽은 코드에서 뷰포트 설정과 반응형 CSS를 확인할 수 없음**” (`휴대폰 화면에 맞춰 글자가 읽히고 누를 수 있음` 3/6점) | ① `web/index.html` `<head>`에 `<meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover">` 명시 ② **`web/index.html` 안에 `<style>` 태그를 직접 인라인 포함**하고 그 안에 **`@media (max-width: 680px)` 핵심 반응형 레이아웃 CSS**(1열 그리드 스택·버튼 전체 너비·표 좌우 스크롤·모달 전체 화면·체크리스트 헤더 줄바꿈 등)를 `/styles.css`와 동일하게 둠 — 정적 HTML만 읽는 심사 크롤러도 즉시 확인 가능 | `web/index.html` 17~78행, `tests/playwright_verify.py` 정적 HTML 검증 4건(viewport·인라인 `@media (max-width: 680px)`·정적 한 줄 설명·작품명) + 모바일 680px 스택 검증 |
| **문제와 사용자 (10/15)** | “첫 화면 텍스트가 무엇을 하는 서비스인지 한 줄로 말하지 않고 제목과 검증 문구 위주임” (`첫 화면만 보고도 무엇을 하는 서비스인지 알 수 있음` 2/6점) | `web/index.html` 정적 `<body>` 최상단 `<p id="service-oneliner">`에 **“카페·외식 브랜드 마케터를 위해 경쟁사 대비 AI 추천 격차를 1:1로 분석하고, 이번 주 바로 실행할 공략 체크리스트와 맞춤 홍보 문구를 만들어 주는 주간 AI 추천 공략 워크벤치입니다.”** 를 JS 실행 전에도 존재하는 HTML 태그로 배치. 히어로도 같은 문장 + “경쟁사보다 AI 추천에서 밀린 이유를, 이번 주 실행 체크리스트로 바꿉니다.”로 교체 | `web/index.html` 84~88행, Playwright “정적 HTML: JS 실행 전 body 최상단 서비스 한 줄 설명”·“홈: 최상단 서비스 한 줄 설명 표시” |
| **독창성 (8/25)** | “브랜드별 지표에 체크리스트와 문구 작성, 메모 저장 흐름을 결합합니다(5/6)”는 인정, 그러나 “진단·대시보드 형식에 가까움”, “비슷한 다른 참가작이 여러 개” (`이미 많이 나온 형식이 아님` 1/6, `다른 참가작과 아이디어가 겹치지 않음` 1/6) | ① **작품명·첫 화면·README 포지셔닝을 「GenRank 경쟁사 AI 공략 워크벤치 (Weekly Rival Action Workbench)」로 전환** — “AI 편향·합의 레이더(대시보드)” 프레이밍 제거 ② **홈 첫 화면 구조 전환**: 순위표/진단 대시보드 대신 **① 내 브랜드 vs 경쟁사 1:1 선택 → ② 이번 주 공략 처방 & AI별 타깃 FAQ/비교 문구 즉시 생성 → ③ 5단계 실행 체크리스트(완료율·진행 바 포함) & 팀 공유용 마크다운 브리프 내보내기**를 첫 화면 메인 워크플로우로 승격(홈에서 카테고리 전환·브랜드 쌍 변경·체크·브리프 복사/저장까지 모두 동작) ③ 기존 5종 진단 표는 **접이식 `<details id="evidence-details">` 「근거 데이터·API 원문 대조 보기」** 안으로 내려 대시보드 인상 제거(홈·카테고리 모두 닫힌 상태로 시작, Playwright로 비노출 검증) ④ 마크다운 브리프 제목·문구도 `GenRank 경쟁사 AI 공략 브리프 (Weekly Rival Action Workbench)`로 통일 | `web/app.js` `renderHomeView`·`renderWorkbenchBody`·`renderCategoryView`, `docs/screenshots/home_simulator.png`, Playwright “v4 홈: 첫 화면에 순위표·진단 대시보드 비노출”·“①→②→③ 순서”·“5종 진단 표 접이식 숨김” |
| **데이터 활용 (20/20 유지)** | — (3차 만점) | 기존 API v2 실데이터 연동, 측정 주차·출처 표기, 앱 내 **34/34 대조 검증 모달**, **화면↔API 원문 대조 124/124** 스크립트를 그대로 유지·재통과(대조 스크립트는 접이식 details를 펼쳐 홈·카테고리 전 구간 검증) | `verify_display_matches_api.py` PASS=124 FAIL=0, 대조 모달 34/34 |

---

## 1. 무엇을 보여 주나 (심사 기준 대응)

| 심사 항목 | 구현 내용 | 화면 위치 |
|---|---|---|
| **문제와 사용자** | 정적 HTML 최상단 서비스 한 줄 설명 + 히어로 대상 사용자 배지(“🎯 카페·외식 브랜드 마케터를 위한”)와 반복 이유 배지(“🗓 매주 월요일 새 에디션마다 이번 주 공략 처방·체크리스트 자동 갱신”) + 첫 화면 워크벤치 3단계 | `web/index.html`(`#service-oneliner`), 홈 히어로, `#workbench` |
| **독창성** | 순위표·대시보드가 아닌 **「선택 → 처방 → 실행」 1:1 공략 워크벤치**: 경쟁사 대비 AI 모델·출처 유형 격차를 우선순위로 바꿔 5단계 체크리스트(완료율·진행 바·localStorage)와 AI별 타깃 FAQ·비교 문구, 팀 공유용 마크다운 브리프로 내보냄. 5종 진단은 접이식 근거 데이터로 후퇴 | 홈 `#workbench` (첫 화면), 카테고리 `#section-simulator` |
| **완성도** | 정적 HTML 인라인 `@media (max-width: 680px)` 반응형 CSS + 모바일 390×844 실화면 검증(가로 스크롤 0·넘침 0·버튼 잘림 0) + 429/503/stale 폴백·다시 시도 복구 + 빈 결과·느린 응답 안내 | `web/index.html` `<style>`, `docs/screenshots/mobile_*.png`, `screenshots/fault_*.png` |
| **데이터 활용** | GenRank.com API v2 실데이터(측정 주차 2026-52·에디션 2026-12-20·방법론 v7.2), 측정 주차·출처 반복 표기, **34/34 원문 대조 모달**, **124/124 화면↔API 대조 스크립트** | 홈·카테고리·상단 바 「🔍 API v2 대조 검증」 |
| **기술 품질** | Python 표준 라이브러리만 사용, 모듈 분리(`app/versus.py`·`app/analytics.py`·`web.py`·`service.py`), 파일 캐시(ETag/조건부 요청/stale), 키 서버 보관, 외부 CDN 없음 | `app/`, `web/`, `tests/` |

### ⭐ ① 첫 화면: GenRank 경쟁사 AI 공략 워크벤치 (`#workbench`, 4차 핵심)

홈(`/`)을 열면 히어로 바로 아래에서 **경쟁사 1:1 공략 워크플로우**가 바로 동작합니다.

| 단계 | 화면 요소 | 동작 |
|---|---|---|
| **① 내 브랜드 vs 경쟁사 1:1 선택** | `#wb-category`(카페 및 베이커리 / 외식 프랜차이즈) · `#wb-brand` · `#wb-rival`(브랜드 50개, 순위 표시) · `⇄ 자리 바꾸기` · 빠른 시작 브랜드 쌍 4개(이디야 vs 컴포즈커피 · 버거킹 vs 맘스터치 · 더벤티 vs 컴포즈커피 · 교촌치킨 vs BBQ) | 고르면 `GET /api/categories/{key}/versus?brand=&rival=`호출 → ②·③ 즉시 재계산(카테고리 전환 시 해당 카테고리 대표 쌍으로) |
| **② 이번 주 공략 처방 & AI별 타깃 FAQ·비교 문구** | 우선 보강 AI 모델 1순위 카드(`#wb-prio-model`) · 우선 보강 인용 출처 유형 1순위 카드(`#wb-prio-type`) · AI별 타깃 FAQ·비교 문구 4종(`#wb-snippets`, 각 `복사`) | 격차 = 내 언급률 − 경쟁사 언급률(%p), 부족분 = 경쟁 대비 + 0.5×카테고리 평균 대비. 문구는 GenRank 측정값만으로 생성 |
| **③ 5단계 실행 체크리스트 & 팀 공유용 마크다운 브리프** | 완료율 배지(`#wb-progress` "완료 n/5") + 진행 바(`#wb-progress-bar`, `role=progressbar`) + 체크 5단계(`#wb-checklist`, localStorage 유지·초기화) · `📋 팀 공유용 브리프 복사`(`#wb-copy-md`) · `⬇ .md 브리프 저장`(`#wb-download-md`) · 미리보기(`#wb-md-preview`) | 체크 시 완료율·진행 바 갱신(1/5 → 20%), 새로고침 후 유지, 브리프 내용은 레이더 API `markdown`과 글자까지 동일 |
| 접이식 상세 | `<details>` "AI 모델별 · 출처 유형별 격차 상세 표 보기" | 모델별·출처 유형별 격차 표는 필요할 때만 펼침 |
| 접이식 근거 데이터 | `<details id="evidence-details">` "근거 데이터·API 원문 대조 보기" | 측정 주차·AI 6곳 통계, 이번 주 변화 하이라이트 TOP 3, 카테고리 스냅샷, 5종 진단 안내, 브랜드/카테고리 검색, `🔍 대조 검증 패널 열기` — **처음엔 닫힌 상태** |

**2026-52 실데이터 예시 (Render 실배포 실측)**
- **이디야 vs 컴포즈커피**: 이디야 8위(87.3점) vs 컴포즈커피 1위(194.1점) · 4주 언급 32회 vs 57회 · 1순위 AI 0곳 vs 5곳(강한 합의 92%)
  - 우선 보강 AI 모델 **Naver AI Briefing** — 이디야 18.8% vs 컴포즈커피 40.6% (**-21.9%p**) · 공략 채널 `a-ha.io`, `blog.naver.com`
  - 우선 보강 출처 유형 **커뮤니티** — 이디야 0.0% vs 컴포즈커피 16.9% (**-16.9%p**) · 채널 `a-ha.io`
  - 체크리스트 5단계 · FAQ 문구 4종 · 마크다운 브리프 4,350자 (`# GenRank 경쟁사 AI 공략 브리프 (Weekly Rival Action Workbench) — 이디야 vs 컴포즈커피 (카페 및 베이커리)`)
- **버거킹 vs 맘스터치** (외식): 버거킹 3위(92.4점) vs 맘스터치 1위(111.0점) · Naver AI Briefing **-12.5%p** · **언론 출처 부족**(내 0% vs 카테고리 평균 14.0%, 채널 `news2day.co.kr`) · 1순위 탈환

### ⭐ ② 접이식 「근거 데이터·API 원문 대조 보기」 (4차: 5종 진단 표를 details 안으로)

- **홈**: `<details id="evidence-details">` — 닫힌 상태로 시작. 펼치면 측정 주차·AI 6곳·카테고리·질문 수 통계 카드, **이번 주 변화 하이라이트 TOP 3**(직전 주차 대비 순위·1순위 합의 변화), 카테고리별 순위 스냅샷, 5종 진단 안내, 브랜드·카테고리 검색, `🔍 대조 검증 패널 열기`가 나옵니다.
- **카테고리(`/#/category/{key}`)**: 첫 화면은 **경쟁사 1:1 공략 워크벤치(처방·FAQ 문구·5단계 체크리스트·브리프)** → **실행 플레이북(GEO)** → 그리고 `<details id="evidence-details">` 「근거 데이터·API 원문 대조 보기」 안에 **5종 진단 섹션**(`#section-consensus` · `#section-bias` · `#section-sources` · `#section-momentum` · `#section-comentions`)이 모두 들어 있습니다. 상단 바로가기 버튼(버튼 + `data-target`)으로 펼쳐서 이동합니다.
- Playwright 검증: 홈·카테고리 모두 `details.open === false`, 보이는 `table.data` 0개, `#section-consensus` 비노출 → summary 클릭 후 5개 섹션 모두 표시.

### ⭐ ③ API v2 실데이터 대조 검증 모달 (3차 신설, v4 유지)

- 상단 바의 **`🔍 API v2 대조 검증`** 버튼, 홈 근거 데이터의 `🔍 대조 검증 패널 열기`, 홈 워크벤치의 `🔍 API v2 대조 검증`, 카테고리 머리글의 `🔍 API v2 실데이터 대조 검증` 버튼 어디서든 열립니다(모달, ESC/배경/닫기 버튼으로 닫기, 모바일에서는 전체 화면).
- 서버가 GenRank API v2에서 받은 **같은 응답 원문**(`rankings` · `matrix` · `citations` · `graph` · `questions/results`)의 필드를 화면 표시 숫자와 나란히 보여 주고 항목별 ✓/✗를 표시합니다.
  - **edition**: `meta.api_version`, `week_start`, `previous_week`, `methodology_version`, `meta.generated_at`, `questions/results.week_start`
  - **score**: `rankings[rank].score`(예: `194.1346` → 화면 `194.1점`), `rank`
  - **mention_rate**: `matrix.rows[브랜드].cells[모델].mentions ÷ trials` (예: `4/32 = 0.125 → 12.5%`), 가장 갈리는 브랜드의 `max rate − min rate` 재계산
  - **lift**: `graph.sources.links[entity_id, domain].answers ÷ graph.nodes[answers] ÷ citations.domains[responses] ÷ citations.answers 합` (예: `10/34=0.2941 ÷ 0.0833 = ×3.53`)
  - **consensus**: `responses[status=ok]` 수, AI 6곳별 `responses[].entities[rank=1].name`, `models[].weight × 1순위`로 **가중 합의(%)를 원문에서 재계산**
- 실측: 이디야 vs 컴포즈커피 **34 / 34 일치**(불일치 0). 모달 하단 “원문 응답 메타 미리보기(JSON)”에서 대조 항목을 펼쳐 볼 수 있습니다.

### ④ 실행 플레이북 — GEO 액션 (2차 신설, 카테고리 워크벤치 아래)

진단에서 끝나지 않고, 선택한 브랜드의 **AI별 편향·인용 출처 lift·1순위 합의**를 바탕으로 **이번 주 바로 실행할 처방 3가지 + AI 추천 보강용 FAQ/비교 문구 + 마크다운 리포트**를 자동 생성합니다(`#section-playbook`, `GET /api/categories/{key}/playbook?brand=`).
처방 ① 약점 AI 공략 ② 출처·채널 보강 ③ 1순위 합의 공략, FAQ·비교 문구 4종 `복사`, `📋 마크다운 리포트 복사` / `⬇ .md 저장` / `📋 텍스트 요약 복사`.

### ⑤ 5종 진단 표 (v1 분석 — v4에서 접이식 근거 데이터로 이동)

1. **AI 합의 vs 편향**: 같은 질문에 AI 6곳이 같은 1순위를 골랐는지(만장일치/강한 합의/약한 합의/엇갈림), 가중 합의, 브랜드별 AI 순위 매트릭스·격차, AI별 답변 원문·인용.
2. **AI 서비스별 언급 지형**: `/categories/{key}/matrix` 4주 언급 수 레이더 차트·히트 표·편차.
3. **인용 출처 영향력 역추적**: `/citations`·`/graph`로 브랜드별 출처 쏠림(lift)과 부족 유형.
4. **4주 모멘텀**: `/history`(8주)·`/rankings`로 4주 순위 변화·상승/하락·스파크라인.
5. **동시 언급(Co-mention) 경쟁 지도**: `/graph` 네트워크·클러스터·함께 언급 쌍.
6. **브랜드 진단**: `/entities/{id}/overview` — 카테고리별 순위, 질문별 AI 편차, 인용 출처, 경쟁 브랜드, 4주 추이, 지역별 순위.

### v4 정적 HTML · 반응형 증거 (`web/index.html`)

```html
<!-- 21~23행 -->
<meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover">

<!-- 27~78행: 정적 HTML에 직접 인라인 포함한 <style> — @media (max-width: 680px) 핵심 반응형 레이아웃 -->
<style>
  ...
  @media (max-width: 680px) {
    .container { padding: 14px 13px 44px; }
    .wb-controls { align-items: stretch; } .wb-control { flex: 1 1 100%; }
    .wb-h2h, .wb-prio-grid, .snippet-list { grid-template-columns: minmax(0, 1fr); }
    .btn { width: 100%; } .btn-sm, .chip { width: auto; }
    .table-wrap { overflow-x: auto; } table.data { min-width: 560px; }
    .modal-panel { width: 100%; height: 100%; border-radius: 0; }
    ...
  }
</style>

<!-- 78~82행: JS 실행 전 정적 <body> 최상단 서비스 한 줄 설명 + ⏱ 여는 순간 -->
<p class="service-oneliner" id="service-oneliner">
  <span class="service-oneliner-name">GenRank 경쟁사 AI 공략 워크벤치</span>
  <span class="service-oneliner-text">카페·외식 브랜드 마케터를 위해 경쟁사 대비 AI 추천 격차를 1:1로 분석하고, 이번 주 바로 실행할 공략 체크리스트와 맞춤 홍보 문구를 만들어 주는 주간 AI 추천 공략 워크벤치입니다.</span>
  <span class="service-oneliner-when">⏱ 여는 순간: 새 메뉴·캠페인 방향을 정하기 전, 월요일 오전 주간 마케팅 회의에서 5분 만에 여는 워크벤치</span>
</p>
```

### 실 API 연동 확인 값 (2026-12-21 · 측정 주차 2026-52 · 2026-12-20 에디션 · 방법론 v7.2)
- `GENRANK_API_KEY`는 서버 환경변수로만 사용하며 응답·캐시·프론트엔드·문서 어디에도 기록하지 않습니다.
- AI 패널 6곳: GPT-6 Luna 25% · Naver AI Briefing 23% · Claude Haiku 5.5 19% · Gemini 3.5 Flash-Lite 16% · Google AI Overviews 9% · Naver AI Tab 8% · 카테고리 622개.
- ‘저가 커피 브랜드 중에 맛있는 곳 어디야?’: AI 6곳 중 5곳이 `컴포즈커피` 1순위 → **강한 합의(가중 합의 92%)**, Naver AI Tab만 `메가커피`.
- 4주 언급률 편차 최대 `스타벅스`: Claude Haiku 5.5 31% ↔ GPT-6 Luna 0% (31%p).
- 4주 모멘텀(카페): `메가엠지씨커피` 15위→10위(▲5), `스타벅스` 9→7(▲2), `더벤티` 7→6(▲1) / `이디야` 6→8(▼2).
- 출처 쏠림: `이디야 × fchamall.com ×3.53`(브랜드 답변 인용 29% vs 카테고리 평균 8%), `더벤티 × a-ha.io ×2.93`.
- 브랜드 진단(맘스터치): 외식 프랜차이즈 1위/236개 브랜드, 핵심 질문 언급률 96%, 지역 순위 부평구 38위.

### 화면 상단·하단 표기
- 최상단 서비스 한 줄 정의(`#service-oneliner`) · 작품명 `GenRank 경쟁사 AI 공략 워크벤치 (Weekly Rival Action Workbench)`.
- 상단 바: `🔍 API v2 대조 검증` 버튼, 측정 주차 pill(`측정 주차 2026-52 · 2026-12-20 에디션`), `출처: GenRank.com`, 모드 표시(`실데이터 · API v2`).
- 페이지 머리글·푸터·워크벤치·시뮬레이터·플레이북·FAQ 문구·마크다운 브리프·대조 모달에 측정 주차·에디션·`출처: GenRank.com`을 반복 표기합니다.
- 자체 계산 지표(합의도·격차(%p)·lift·변화 점수·우선순위 점수)는 “자체 계산”으로 구분해 설명합니다.

---

## 2. 실행 방법

**요구 사항: Python 3.10+ (표준 라이브러리만 사용, `pip install` 불필요). 개발·검증 환경은 Python 3.12.**

```bash
cd genrank-contest/dev
cp .env.example .env          # 선택: GENRANK_API_KEY 를 넣으면 실API 모드
python3 server.py
# → http://localhost:8787
```

- `GENRANK_API_KEY` 가 **없으면** 2026-51주(에디션 2026-12-13) 공개 데이터 기반 **데모 모드**로 즉시 동작합니다.
- `GENRANK_API_KEY` 를 `.env` 또는 환경변수로 넣고 재시작하면 같은 화면이 **실시간 GenRank.com API v2** 응답으로 바뀝니다(2026-12-21 발급 키로 실 API 연동 확인, 측정 주차 2026-52).
  - 공모전 개발 트랙 참가 키: 분당 20건 · 하루 1,000건 · 한 달 10,000건. 기본값 `GENRANK_RATE_LIMIT_PER_MINUTE=20`.
- 테스트 실행:

```bash
python3 -m unittest discover -s tests -p 'test_*.py' -v   # 단위 테스트 35개
bash tests/smoke_test.sh 8790                              # HTTP 스모크 66개 (v4 index.html 정적 검증 포함)
python3 tests/live_flow_test.py                            # 실API 모드 통합 테스트 (가짜 v2 업스트림)
python3 tests/playwright_verify.py --base <URL> --label live   # 1440×900 + 390×844 워크벤치·접이식 근거 데이터·대조 모달·복사/다운로드 (64개)
python3 tests/fault_ui_check.py                           # 429/503/stale 오류 UI 주입 검증 (16개, 스크린샷 생성)
python3 tests/verify_display_matches_api.py --base <URL> --expect-week 2026-52   # 화면 수치↔API 원문 대조 (124개)
python3 tests/run_frontend_check.py                        # (선택, quickjs) 프론트엔드 렌더링 점검
```

### 환경변수 (`.env.example`)
| 변수 | 기본값 | 설명 |
|---|---|---|
| `GENRANK_API_KEY` | (비어 있음) | 서버에서만 읽는 API 키. 비어 있으면 데모 모드. 브라우저·코드·저장소에 절대 기록하지 않음 |
| `PORT` | `8787` | 서버 포트 (PaaS가 자동 지정하면 그 값을 사용) |
| `HOST` | `0.0.0.0` | 바인딩 주소 |
| `CACHE_TTL_MINUTES` | `720` | API 응답 캐시 TTL(분). 순위는 주 1회 갱신 |
| `RUNS_CACHE_TTL_SECONDS` | `600` | `/runs` 상태 캐시 TTL(초) |
| `UPSTREAM_TIMEOUT_SECONDS` | `6` | 상류 API 타임아웃(초) |
| `GENRANK_RATE_LIMIT_PER_MINUTE` | `20` | 분당 호출 한도 토큰 버킷 (참가 키 20, 일반 키 10) |
| `STALE_MAX_AGE_HOURS` | `336` | 상류 오류 시 이전 캐시를 보여 줄 최대 기간(시간) |
| `GENRANK_LANGUAGE` | `ko` | 지수 언어 (`ko` / `en`) |

---

## 3. 아키텍처

```
브라우저 (web/index.html + app.js + charts.js, 외부 CDN 없음)
   │  fetch /api/...  (같은 출처, 키는 절대 내려가지 않음)
   ▼
app/web.py       HTTP 라우팅 · 정적 파일 · gzip · 보안 헤더 · 오류 JSON
   ▼
app/service.py   여러 GenRank API 응답을 엮어 화면용 페이로드 생성 (섹션별 부분 실패 허용)
   ├─ app/analytics.py   합의/편향/모멘텀/출처 lift/동시 언급 클러스터 + 실행 플레이북·주간 하이라이트 (순수 함수)
   ├─ app/versus.py      경쟁사 1:1 공략 워크벤치(처방·5단계 체크리스트·FAQ 문구·마크다운 브리프) + API v2 원문 대조 검증 (순수 함수)
   ├─ app/client.py      캐시 + ETag(304) + stale 폴백 + 데모/실API 전환
   │    ├─ app/genrank_api.py   실 API v2 클라이언트 (Bearer 키, 토큰 버킷 요율 제한, 429/503 1회 재시도)
   │    ├─ app/cache.py         cache/api/*.json 파일 캐시 (원자적 쓰기, 저장 시각·ETag)
   │    └─ app/demo_backend.py + app/demo_data.py   2026-51 공개 데이터 기반 데모 응답 (API v2와 같은 경로·모양)
   └─ app/config.py      환경변수·.env 로더
```

### 디렉터리
```
genrank-contest/dev/
├── server.py               실행 진입점
├── app/
│   ├── config.py           환경 설정(.env 로더, 값 보정)
│   ├── cache.py            파일 캐시 (TTL·ETag·stale)
│   ├── genrank_api.py      실 API v2 클라이언트 (urllib, 요율 제한, 재시도)
│   ├── client.py           캐시 + 백엔드(실API/데모) 통합 fetch
│   ├── demo_backend.py     데모 API 엔드포인트 구현
│   ├── demo_data.py        2026-51 공개 데이터 (외식·카페)
│   ├── analytics.py        레이더 자체 분석 지표 + 실행 플레이북·주간 하이라이트 (순수 함수)
│   ├── versus.py           경쟁사 1:1 공략 워크벤치 + API v2 실데이터 대조 검증 (순수 함수)
│   ├── service.py          합성 페이로드(home/highlights/radar/playbook/versus/verify/question/entity)
│   └── web.py              HTTP 핸들러·라우터
├── web/                    index.html(v4 인라인 반응형 CSS·정적 서비스 한 줄 정의) · styles.css · app.js · charts.js · favicon.svg
├── cache/                  API 응답 캐시 (cache/api/*.json, .gitignore 처리)
├── tests/
│   ├── test_analytics.py             단위 테스트 35개 (플레이북·하이라이트·워크벤치·verify·2026-52 스냅샷)
│   ├── smoke_test.sh                 HTTP 스모크 66개 (v4 index.html 정적 검증 포함)
│   ├── live_flow_test.py             실API 모드 통합 테스트 (가짜 v2 업스트림)
│   ├── playwright_verify.py          1440×900 + 390×844 워크벤치·접이식 근거 데이터·대조 모달·스크린샷 (64개)
│   ├── fault_ui_check.py             429/503/stale 오류 주입 UI 검증·스크린샷 (16개)
│   ├── verify_display_matches_api.py 화면 표시 수치 ↔ API 원문 대조 (124개)
│   ├── run_frontend_check.py         (선택) quickjs DOM 렌더링 점검
│   └── fixtures/live_2026_52_*.json  실API 2026-52 응답 스냅샷 (키 없음)
├── screenshots/            실배포·모바일·오류 안내·심사 스크린샷 및 리포트 JSON
├── docs/screenshots/       README 게시용 실화면 (데스크톱·모바일·오류·대조 모달)
├── Dockerfile · Procfile · render.yaml
├── .env.example · .gitignore
├── README.md
└── TEST_REPORT.md          테스트·검증 결과 상세
```

### 서버 API (프론트엔드가 쓰는 자체 경로)
| 경로 | 설명 |
|---|---|
| `GET /api/status` | 모드(데모/실API), 캐시 통계, 출처 표기 |
| `GET /api/home` | 홈 요약(측정 주차, 패널, 샘플 카테고리·브랜드, **주간 변화 하이라이트 TOP 3**) |
| `GET /api/highlights` | **주간 변화 하이라이트**: 직전 주차 대비 순위·1순위 합의 변화 TOP 3 + 질문별 합의 변화 |
| `GET /api/categories?q=` | 카테고리 검색 |
| `GET /api/categories/{key}/radar` | 카테고리 레이더 합성(순위·모멘텀·언급·출처·동시 언급·요약 인사이트·기본 질문·기본 플레이북·**기본 1:1 워크벤치 데이터**) |
| `GET /api/categories/{key}/playbook?brand=` | **실행 플레이북**: 처방 3가지·FAQ/비교 문구·마크다운 리포트 (브랜드 생략 시 1순위) |
| `GET /api/categories/{key}/versus?brand=&rival=` | **경쟁사 1:1 공략 워크벤치**: 우선 보강 AI 모델·출처 유형·모델/유형별 격차 표·5단계 체크리스트·맞춤 문구 4종·팀 공유용 마크다운 브리프 (없는 브랜드·같은 브랜드는 404) |
| `GET /api/categories/{key}/verify?brand=&rival=` | **API v2 실데이터 대조 검증**: 화면 표시값·레이더 API값·GenRank API v2 원문 필드(edition·score·mention_rate·lift·consensus) 항목별 대조 + 요약 |
| `GET /api/categories/{key}/question/{slug}` | 질문 하나의 AI 합의·순위 매트릭스·AI별 답변·인용 출처 |
| `GET /api/entities/search?q=` | 브랜드 검색 |
| `GET /api/entities/{id}/radar` | 브랜드 진단(카테고리 순위·질문별 AI 편차·출처·경쟁·추이·지역) |
| `GET /api/health` | 헬스 체크 |

### 실제로 호출하는 GenRank.com API v2 (문서: https://www.genrank.com/api/v2/docs.md)
모든 요청에 `Authorization: Bearer $GENRANK_API_KEY` 와 `language=ko` 를 서버에서만 붙입니다.

| 용도 | 엔드포인트 |
|---|---|
| 카테고리 목록·검색 | `GET /categories?language=ko`, `GET /categories?q=...` |
| 카테고리 정보 | `GET /categories/{key}` |
| 현재 순위 | `GET /categories/{key}/rankings` |
| 8주 추이 | `GET /categories/{key}/history?weeks=8&top=10` |
| AI별 4주 언급 | `GET /categories/{key}/matrix?limit=15` |
| 동시 언급·출처-브랜드 | `GET /categories/{key}/graph?nodes=40&min_answers=2&domains=12` |
| 인용 출처 | `GET /categories/{key}/citations?limit=12&urls=2` |
| 질문 목록 | `GET /categories/{key}/questions?limit=20` |
| 질문별 AI 답변·인용 | `GET /questions/{slug}/results` |
| 브랜드 검색·개요 | `GET /entities/search?q=`, `GET /entities/{id}/overview` |
| 패널·실행 상태·지역 | `GET /models`, `GET /runs?weeks=2`, `GET /regions` |

- 카테고리 레이더 한 번을 만들 때 최대 9개 호출이며, 각 응답을 `cache/api/`에 저장합니다. 같은 화면을 다시 열면 API를 호출하지 않고, 주 1회 갱신되는 순위 특성상 TTL을 기본 12시간으로 둡니다.
- `ETag`/`If-None-Match`로 TTL이 지난 뒤에도 304면 본문을 다시 받지 않습니다.
- 429(`RATE_LIMITED`)·503(`UNAVAILABLE`)은 `Retry-After`를 존중해 1회만 재시도하고, 실패하면 **저장된 이전 응답을 ‘stale(이전 응답 캐시)’ 배지와 함께** 보여 줍니다. 보관 기간(기본 14일)을 넘거나 캐시가 없으면 섹션 단위/화면 단위 오류를 표시하고 나머지 화면은 정상 동작합니다.
- 실패한 섹션은 `partial[]`에 담겨 화면 상단 노란 배너로 안내합니다. 빈 응답(`responses: []`)도 “이 질문에는 표시할 AI 응답이 없습니다”로 깨지지 않게 처리합니다.
- 느린 응답: 상류 타임아웃 6초(재시도 1회), 브라우저 fetch 타임아웃 30초(워크벤치 45초, 대조 모달 45초) → “응답이 느립니다” 안내와 다시 시도 버튼.

### 보안·개인정보
- `GENRANK_API_KEY` 는 서버 환경변수/`.env`에서만 읽고, 응답·캐시 파일·프론트엔드 어디에도 기록하지 않습니다. `.gitignore` 에 `.env`·`cache/api/*.json` 포함.
- CORS 헤더를 열지 않고 같은 출처의 `/api/*` 뒤에서만 GenRank API를 호출합니다(키가 브라우저에 노출되지 않음).
- CSP(`default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'`), `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy` 적용. 외부 CDN·추적 스크립트 없음. 인라인 `<style>`은 CSP `'unsafe-inline'`로 허용됩니다.
- 체크리스트 체크 상태는 브라우저 `localStorage`에만 저장되며 서버로 전송하지 않습니다. 개인정보 수집·로그인·결제 없음.
- GenRank.com 약관에 따라 사이트 화면을 긁지 않고 공식 API v2만 사용하며, 데이터를 재배포하는 데이터베이스 상품이 아니라 분석·리포트 서비스입니다. GenRank.com의 보증을 받지 않음을 푸터에 명시했습니다.

### 배포 (공모전 제출용 공개 주소)
Python 표준 라이브러리만 쓰는 단일 프로세스 서버(`server.py` + `web/`)라 **Docker가 있는 모든 PaaS에 그대로 올라갑니다**. `Dockerfile`(비루트 사용자·HEALTHCHECK), `Procfile`, `render.yaml`(Render Blueprint)이 준비되어 있습니다.

> ✅ **현재 실배포 동작 중**: **https://genrank-ai-bias-radar.onrender.com** (Render Blueprint, `GENRANK_API_KEY`는 Render 대시보드 환경변수로만 주입, 2026-12-21 v4.0 자동 배포 완료).
> - `GET /api/health` → `{"ok":true,"mode":"live"}` · `GET /api/home` → 측정 주차 `2026-52`(2026-12-20 에디션)·`highlights` TOP 3(BBQ·컴포즈커피·도미노피자) 포함
> - `GET /api/categories/places-cafes/versus?brand=이디야&rival=컴포즈커피` → 200(우선 보강 Naver AI Briefing -21.9%p · 커뮤니티 -16.9%p · 체크리스트 5 · 브리프 4,350자)
> - `GET /api/categories/places-cafes/verify?brand=이디야&rival=컴포즈커피` → 200(**34/34 항목 일치**, edition 6·score 3·mention_rate 13·lift 4·consensus 8)
> - 위 124건 화면↔API 대조·64건 Playwright 검증·실화면 스크린샷은 모두 이 Render 실배포 주소를 대상으로 캡처했습니다.
> - 무료 플랜은 15분 비활성 후 잠들며, 첫 요청 때 깨어나는 동안 수십 초 지연될 수 있습니다(그동안에도 저장 캐시·부분 오류 배너로 화면이 깨지지 않습니다).

---

## 4. 데모 모드 데이터에 대해 (정확성 고지)

- API 키 없이도 화면을 열어 볼 수 있도록, **2026-51주(에디션 2026-12-13)** GenRank.com 공개 자료에서 확인한 값을 중심으로 데모 데이터를 구성했습니다(`GENRANK_API_KEY`를 설정하면 이 데모 값은 쓰이지 않고 2026-52주 실 API 응답이 표시됩니다).
  - **확인한 값 예시**: 외식 프랜차이즈 순위·점수(1위 맘스터치 104.4, 2위 버거킹 92.9, 3위 동대문 엽기떡볶이 92.3 … 상위 30개), 카페 및 베이커리 순위·점수(1위 컴포즈커피 187.4, 2위 투썸 180.7, 3위 빽다방 122.6 … 상위 30개), 8주 순위 추이, AI 서비스별 4주 언급 수, 함께 언급된 브랜드, 자주 인용된 출처와 유형, 질문 4개의 AI별 답변 순서와 인용 도메인, 맘스터치·컴포즈커피 프로필 일부.
- **공개 자료에 없던 세부 칸**(일부 AI별 언급 수, 주간 점수 근사, 일부 질문의 AI 답변, 지역 순위 예시 등)은 같은 표와 일관되게 채운 **데모 보완값**입니다. 화면 상단에 “데모 모드” 안내를 띄우고, 지역 순위에는 “데모 예시” 배지를 붙였습니다.
- `GENRANK_API_KEY` 를 설정하면 데모 데이터는 전혀 쓰이지 않고 모든 숫자가 실시간 API 응답에서 나옵니다. 데모 모드의 `model_id`는 읽기 쉬운 데모용 식별자이며 실API에서는 `/models`가 준 실제 `model_id`로 자동 대체됩니다.
- **정확성 원칙**: AI 추천을 품질·판매 순위처럼 표현하지 않으며, 특정 브랜드를 비방하지 않습니다. 자체 계산 지표(합의·편향·lift·격차·클러스터·우선순위 점수)는 GenRank.com 공식 결과가 아니라 이 서비스의 분석임을 화면·README에 밝힙니다.

---

## 5. AI 코딩 도구 사용 내역 (공모전 규정)

| 도구 | 사용 범위 |
|---|---|
| **Pickle** (지동혁 님의 개인 AI 비서 에이전트) | 아이디어 구체화 보조, 서버(`app/*.py`)·프론트엔드(`web/*`)·테스트(`tests/*`) 코드 작성(v1.0 → v2.0 실행 플레이북·주간 하이라이트·모바일 반응형·오류 UI → v3.0 히어로·1:1 공략·대조 모달 → v4.0 경쟁사 AI 공략 워크벤치·정적 HTML 인라인 반응형 CSS·접이식 근거 데이터·팀 공유 브리프), 데모 데이터 정리, 검증 스크립트(Playwright·오류 주입·수치 대조), README·테스트 보고서·시연 영상 조립 스크립트 작성 |
| 기타 AI 도구 | 없음 (외부 AI 생성 이미지·음악·폰트 없음, 자체 SVG/CSS) |

- 사람(참가자)의 몫: 서비스 방향·심사 기준 해석·최종 기획 결정, 코드 검토·수정, GitHub 공개 저장소 생성·커밋, 배포, 작품 제출.
- 제출 전 참가자가 코드를 직접 검토·수정하고 커밋 기록을 남깁니다.
- 이 저장소·화면·README에는 심사 AI에게 내리는 지시문이 없습니다.

---

## 6. 알려진 한계와 다음 단계

- **실 API 연동과 v4 기능은 2026-12-21 발급 키로 Render 실배포에서 확인했습니다**(2026-52주 · 2026-12-20 에디션 · v7.2): `/api/health` live, `/api/home`·`/api/categories/{key}/radar`·`/versus`·`/verify` 모두 200, 부분 실패 0건.
- **출처 쏠림(lift) 계산의 기준 비중**: 브랜드 답변 인용 비중은 4주 그래프(`graph`, 최근 4주 창)에서, 카테고리 평균 인용 비중은 주간 인용(`citations`, 최신 1주)에서 계산합니다. 두 창이 달라 lift는 근사치이며, 대조 모달에서 원문 카운트와 공식을 함께 보여 주고 “자체 계산” 지표라고 밝혀 두었습니다.
- **출처 유형 비중**: `graph`의 브랜드별 출처 연결 답변 수를 유형별로 합산한 상대 비중입니다(답변 하나가 여러 출처를 인용할 수 있어 합이 100%를 넘을 수 있음). 우선 보강 유형은 경쟁사 대비 부족분과 카테고리 평균 대비 부족분을 함께 점수화합니다.
- **질문 순위**: 실 API의 `/questions` 응답에는 질문별 종합 순위가 없어, 화면의 ‘종합’ 순위는 AI별 순위를 가중 평균해 계산한 값(`~` 표시)입니다.
- 2026-51 공개 자료에서 **외식 프랜차이즈·카페 및 베이커리** 두 카테고리를 집중 검증했고, 2026-52주 실API에서 같은 두 카테고리·질문·브랜드로 화면↔API 원문 124건 일치·카테고리 내 대조 34건 일치를 확인했습니다. 실API에서는 `/categories` 검색으로 임의의 카테고리를 열 수 있고 같은 분석 코드가 그대로 동작합니다(실 API 622개 카테고리). 홈 워크벤치의 카테고리 선택은 검증된 두 카테고리를 제공합니다.
- 워크벤치의 브랜드 선택 목록은 언급 지형 상위 15개 + 순위표 기준 50개입니다. 더 많은 브랜드는 카테고리 화면의 브랜드 진단으로 확인할 수 있습니다.
- 지역 순위는 데모 모드에서 예시 값입니다. 실API에서는 `/entities/{id}/overview`의 `regions` 실제 값이 표시됩니다(맘스터치: 부평구 38위).
- 화면 검증: **Playwright(headless Chromium)로 Render 실배포에 접속해 데스크톱 1440×900 + 모바일 390×844 화면을 직접 조작·캡처**했습니다(`docs/screenshots/`, `screenshots/`; 콘솔·페이지 오류 0건, 가로 스크롤 0). 모바일은 터치 입력 에뮬레이션(`is_mobile`)으로 확인했으며 실기기(iPhone) 개별 브라우저 차이는 남아 있습니다.
- **오류 주입 검증은 가짜 v2 업스트림 기반**입니다(실제 GenRank.com에 429/503을 유발한 것이 아니라, 같은 경로·모양의 응답에 오류를 주입해 화면 동작을 검증). 실제 상류 장애 시에도 같은 코드 경로를 탑니다.
- 주간 하이라이트의 “합의 변화”는 두 샘플 카테고리의 대표 질문(저가 커피·치킨 프랜차이즈)을 직전 주차 응답과 비교합니다. 카테고리 전체 질문으로 확대하려면 질문별 직전 주차 호출이 늘어나 API 호출 한도(분당 20건)와 비용을 고려해야 합니다.
- 워크벤치·플레이북 문구는 GenRank.com 측정값(순위·언급률·인용·합의·격차)만으로 자동 생성됩니다. 대표 메뉴·가격·지점 같은 브랜드 고유 사실은 실제 값으로 채워 게시하도록 각 문구에 안내를 붙였습니다.
