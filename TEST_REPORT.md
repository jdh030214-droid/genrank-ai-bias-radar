# 테스트·검증 결과 보고 — GenRank 경쟁사 AI 공략 워크벤치 (Weekly Rival Action Workbench) (v4.0)

- 최초 작성: 2026-12-19 (v1.0) · 2026-12-21 2차 개선(v2.0) · 2026-12-21 3차 개선(v3.0) · **2026-12-21 4차 개선(v4.0) 검증으로 갱신**
- 환경: Linux 샌드박스, Python 3.12.16, 표준 라이브러리만 사용 (외부 패키지 불필요). 검증 보조로만 Playwright 1.66.1(headless Chromium), quickjs, esprima 사용 — 앱 런타임 의존성에는 없음.
- 실행 위치: `genrank-contest/dev/`
- 대상: 로컬 `server.py`(실API 모드/데모 모드) + **Render 실배포 https://genrank-ai-bias-radar.onrender.com** (v4.0 자동 배포 2026-12-21)
- 모드: `GENRANK_API_KEY` 미설정 → 데모 모드(2026-51 공개 데이터) / 발급 키 → 실API 모드(**측정 주차 2026-52 · 2026-12-20 에디션 · 방법론 v7.2**)

## 요약 (v4.0)

| 점검 | 결과 | 비고 |
|---|---|---|
| 단위 테스트 (`tests/test_analytics.py`) | **35/35 통과** | v3의 1:1 공략 워크벤치 4개·verify 1개 유지, 브리프 제목(`# GenRank 경쟁사 AI 공략 브리프 (Weekly Rival Action Workbench)`) 갱신 |
| HTTP 스모크 테스트 (`tests/smoke_test.sh`) | **66/66 통과** | v3 66개 유지 + `index.html(v4)` 정적 검증 강화: viewport `initial-scale=1.0` · 인라인 `@media (max-width: 680px)` · 정적 서비스 한 줄 설명 · 작품명 |
| 실API 모드 통합 흐름 (`tests/live_flow_test.py`) | **통과** | 가짜 GenRank v2 업스트림: Bearer·language=ko·캐시·304·503 재시도·키 비노출 |
| **Render 실배포 확인 (v4.0)** | **통과** | `/api/health` live · `/api/home` 2026-52·highlights TOP 3 · `/api/categories/places-cafes/versus?brand=이디야&rival=컴포즈커피` 200(브리프 4,350자) · `/verify` **34/34 일치** · 배포된 `index.html` 정적 v4 검증(viewport·인라인 `@media (max-width: 680px)`·서비스 한 줄 설명) |
| **화면 표시 수치 ↔ API 원문 대조** (`tests/verify_display_matches_api.py`, Render 실배포 대상) | **124/124 통과** | v2 88건 + v3 36건 유지. v4에서는 홈·카테고리의 접이식 `<details id="evidence-details">`를 사용자처럼 펼쳐 대조 → `screenshots/display_match_report.json` |
| **Playwright 데스크톱+모바일 실화면 검증** (`tests/playwright_verify.py`, Render 실배포 대상) | **64/64 통과** | 정적 HTML 4건(viewport `initial-scale=1.0`·인라인 `@media (max-width: 680px)`·JS 전 서비스 한 줄 설명·작품명) + 데스크톱 홈 워크벤치(① 선택·빠른 시작 4 → ② 처방·FAQ 문구 4 → ③ 체크리스트 5·완료율 1/5·20% 진행 바·localStorage 유지·초기화·브리프 복사/`.md` 다운로드 일치·브랜드 쌍 변경·카테고리 전환) + 첫 화면 대시보드 비노출(details 닫힘·보이는 표 0) + 홈·카테고리·모바일 대조 모달 34행 ✓ + 680px 1열 스택 + 가로 스크롤 0 · 콘솔 오류 0 → `screenshots/verification_report_live.json` |
| 데모 모드 Playwright 검증 | **64/64 통과** | 같은 스크립트를 데모 서버(2026-51)로 실행 (2026-12-21) |
| **429/503/stale 오류 UI 검증** (`tests/fault_ui_check.py`) | **16/16 통과** | 부분 오류 배너(503+429), 이전 응답 캐시(stale) 배지, 429 QUOTA_EXCEEDED 오류 패널, 503 브랜드 오류→다시 시도→복구 → `screenshots/fault_ui_report.json` |
| 실브라우저 화면 캡처 | **통과** | Render 실배포 대상 `screenshots/live_*.png`, `screenshots/mobile_*.png`, `docs/screenshots/*.png` (v4 홈 워크벤치·접이식 근거 데이터·체크리스트·대조 모달·모바일·오류) |
| 프론트엔드 렌더링 점검 (`tests/run_frontend_check.py`, quickjs) | **통과** | 홈(v4 워크벤치)·카테고리·브랜드·오류 화면 렌더링 예외 0 |
| JS 문법 검사 (esprima) | **통과** | `web/app.js` 파싱 오류 없음 |
| 실API 잘못된 키 | (v1 검증 유지) | 실제 GenRank.com 호출 → 401 한국어 오류 JSON, 키 값 비노출 |

재현 명령:

```bash
cd genrank-contest/dev
python3 -m unittest discover -s tests -p 'test_*.py' -v     # 35 tests
bash tests/smoke_test.sh 8790                                # 66 checks
python3 tests/live_flow_test.py                              # fake upstream 실API 흐름
python3 tests/playwright_verify.py --base https://genrank-ai-bias-radar.onrender.com --label live   # 64 checks
python3 tests/fault_ui_check.py                              # 429/503/stale 주입 + 스크린샷 (16)
python3 tests/verify_display_matches_api.py --base https://genrank-ai-bias-radar.onrender.com --expect-week 2026-52   # 124 checks
python3 tests/run_frontend_check.py                          # (선택, quickjs)
```

---

## 1. 단위 테스트 — 35개 통과

```
(v1 23개: 합의·편향·모멘텀·출처 lift·동시 언급·캐시·ETag/stale·요율 제한·오류 메시지·실API 응답 모양 회귀)
(v2 7개: 실행 플레이북 데모/브랜드 전환/404, 2026-52 스냅샷 플레이북, 하이라이트 합성·스냅샷·데모 서비스)
test_versus_live_2026_52_cafe_challenger ... ok
test_versus_live_2026_52_cafe_leader_and_same_brand ... ok
test_versus_live_2026_52_restaurant ... ok
test_versus_service_demo_default_switch_and_404 ... ok
test_verify_demo_service_all_match ... ok

Ran 35 tests in 0.052s — OK
```

**v3 신규 테스트 (2026-52 실API 스냅샷 `tests/fixtures/live_2026_52_*.json`, 키 문자열 없음)**

- `test_versus_live_2026_52_cafe_challenger`: 이디야(8위) vs 컴포즈커피(1위) → 우선 보강 AI 모델 `Naver AI Briefing` **-21.9%p**, 채널 `a-ha.io`·`blog.naver.com`; 우선 보강 출처 유형 `커뮤니티` **-16.9%p**, 채널 `a-ha.io`; 체크리스트 종류 `[weak_ai, source_gap, consensus, strength, weekly]` 5개, 근거·실행·지표 완비; 제목에 `21.9%p`·`커뮤니티`·`1순위 탈환`; 맞춤 문구 ≥4, 비교 문구에 `이디야 8위(87.3점)`; 마크다운 `# GenRank 경쟁사 AI 공략 브리프 (Weekly Rival Action Workbench) — 이디야 vs 컴포즈커피`·`출처: GenRank.com`·`2026-52`.
- `test_versus_live_2026_52_cafe_leader_and_same_brand`: 컴포즈커피 vs 이디야 → 방어 1순위 `Naver AI Tab` **+3.1%p(가장 작은 격차)**, 출처 유형 `public`, `핵심 질문 1순위 방어`; 같은 브랜드 쌍은 `LookupError`.
- `test_versus_live_2026_52_restaurant`: 버거킹(3위) vs 맘스터치(1위) → `Naver AI Briefing` **-12.5%p**, 출처 유형 `언론`(카테고리 평균 대비 **-14.0%p**), `1순위 탈환`.
- `test_versus_service_demo_default_switch_and_404`: 데모 레이더에 기본 `versus`(컴포즈커피 vs 투썸) 포함, 브랜드 쌍 전환, 없는 브랜드·같은 브랜드 404.
- `test_verify_demo_service_all_match`: 데모 서비스 `/verify` 30항목 이상 **전부 일치**, 5개 그룹(edition·score·mention_rate·lift·consensus), 원문 필드에 `week_start`·`score`·`mentions/trials`·lift 계산식, 화면 표시 문자열에 측정 주차·%·×lift 포함.

## 2. HTTP 스모크 테스트 — 66개 통과

`bash tests/smoke_test.sh 8790` — v1 43개 + v2 11개 + **v3 12개**:

- `GET /api/categories/places-cafes/versus` → 200, 기본 브랜드 `컴포즈커피` vs `투썸`, `priority_model`·`priority_type` 존재, 체크리스트 5개(id·근거·실행·지표), `출처: GenRank.com`
- `GET /api/categories/places-cafes/versus?brand=이디야&rival=컴포즈커피` → 200, 브랜드 쌍 전환 + 마크다운·맞춤 문구 ≥4
- `GET /api/categories/places-cafes/versus?brand=이디야&rival=이디야` → **404 `NOT_FOUND`**
- `GET /api/categories/places-cafes/verify` → 200, summary 전체 일치·5개 그룹·원문 필드(week_start, score, mentions/trials, lift) 포함
- `GET /api/categories/places-cafes/verify?brand=이디야&rival=컴포즈커피` → 200, 30항목 이상 전체 일치
- 그 외 v1·v2 검증(정상 응답·오류 형식·보안 헤더·gzip·`app.js` 키 문자열 없음) 모두 유지

## 3. 실API 모드 통합 테스트 — 가짜 v2 업스트림

`python3 tests/live_flow_test.py` → `실API 모드 통합 흐름 점검 통과 (가짜 업스트림 기준)`.

## 4. Render 실배포 (2026-12-21, 실제 GenRank.com · 2026-52주)

```
GET https://genrank-ai-bias-radar.onrender.com/api/health → {"ok":true,"mode":"live"}
GET /api/home → 2026-52 (2026-12-20 에디션, v7.2) · highlights TOP 3 = BBQ·컴포즈커피·도미노피자 · partial 0
GET /api/categories/places-cafes/versus?brand=이디야&rival=컴포즈커피
    → brand 이디야 8위 87.275점 · rival 컴포즈커피 1위 194.1346점
    → priority_model Naver AI Briefing (18.8% vs 40.6%, -21.9%p, channels a-ha.io·blog.naver.com)
    → priority_type 커뮤니티 (0.0% vs 16.9%, -16.9%p, category 10.3%, channel a-ha.io)
    → checklist 5개 · snippets 4개 · markdown(팀 공유용 브리프) 4,350자 · comention 33회
GET /api/categories/services-restaurant-brands/versus?brand=버거킹&rival=맘스터치
    → 버거킹 3위 92.4471점 vs 맘스터치 1위 111.0476점 · Naver AI Briefing 12.5% vs 25.0% (-12.5%p)
    → priority_type 언론 (0.0% vs 카테고리 14.0%, -14.0%p) · checklist 5 · markdown 4,028자
GET /api/categories/places-cafes/verify?brand=이디야&rival=컴포즈커피
    → summary: total 34, matched 34, failed 0, all_match true
    → groups: edition 6/6 · score 3/3 · mention_rate 13/13 · lift 4/4 · consensus 8/8
    → raw_meta: api_version v2 · week_start 2026-12-20 · generated_at 2026-12-21T04:44:14.859Z
GET /api/categories/places-cafes/verify → 27/27 일치 (기본 브랜드 1개만)
```

### 4.1 API v2 원문 대조 항목 예시 (실측)

| 그룹 | 항목 | 화면 표시 | 레이더 API | GenRank API v2 원문 필드 · 값 | 일치 |
|---|---|---|---|---|---|
| edition | API 버전 | 상단 모드 배지 · API v2 | v2 | `rankings.meta.api_version` = v2 | ✓ |
| edition | 측정 주차 시작일(에디션) | 측정 주차 2026-52 · 2026-12-20 에디션 | 2026-12-20 | `rankings.week_start` = 2026-12-20 | ✓ |
| edition | 방법론 버전 | 방법론 v7.2 | 7.2 | `rankings.methodology_version` = 7.2 | ✓ |
| edition | 원문 생성 시각 | 측정 주차 2026-52 (에디션 2026-12-20) | 2026-12-20 | `rankings.meta.generated_at` = 2026-12-21T04:44:14.859Z | ✓ |
| score | 카테고리 1위 점수 | 1위 컴포즈커피 194.1점 | 1 / 194.1346 | `rankings[rank=1].score` = 194.1346 · rank=1 | ✓ |
| score | 내 브랜드(이디야) 점수 | 8위 이디야 87.3점 | 8 / 87.275 | `rankings[rank=8].score` = 87.275 · rank=8 | ✓ |
| mention_rate | 이디야 · GPT-6 Luna | 언급률 12.5% | 0.125 | `matrix.rows[이디야].cells[GPT-6 Luna].mentions/trials` = 4/32 → 4÷32=0.125 → 12.5% | ✓ |
| mention_rate | 컴포즈커피 · Naver AI Tab | 언급률 15.6% | 0.1562 | `matrix.rows[컴포즈커피].cells[Naver AI Tab].mentions/trials` = 5/32 → 0.1562 → 15.6% | ✓ |
| mention_rate | AI별 언급률 편차 최대 브랜드 | 컴포즈커피 · 편차 25%p | 컴포즈커피 / gap=0.25 | `matrix.rows[name=컴포즈커피].cells[]` mentions/trials → max rate − min rate = 0.25 → 25%p | ✓ |
| lift | 평균 대비 가장 쏠린 브랜드–출처 | 이디야 × fchamall.com ×3.53 | 3.53 | `graph.sources.links[entity_id=이디야, domain=fchamall.com].answers=10 ÷ graph.nodes[이디야].answers=34 → 0.2941 ÷ citations.domains[fchamall.com].responses÷citations.answers 합=0.0833 = ×3.53` | ✓ |
| lift | 이디야 상위 lift 출처 | 이디야 × blog.naver.com ×1.51 | 1.51 | graph link answers ÷ node answers ÷ citations domain share = ×1.51 | ✓ |
| consensus | 응답한 AI 수 | AI 6곳 중 6곳 응답 | 6 | `questions/results.responses[status=ok]` = 6개 응답 | ✓ |
| consensus | 1순위 · Claude Haiku 5.5 | 1순위 컴포즈커피 | 컴포즈커피 | `responses[model_id=anthropic/claude-haiku-5.5].entities[rank=1].name` = 컴포즈커피 | ✓ |
| consensus | 가중 합의(재계산) | 강한 합의 · 가중 합의 92% | 0.92 | `questions/results.models[].weight × responses[].entities[rank=1]` 합산 → 컴포즈커피 92% (5곳) | ✓ |

- 나머지 mention_rate 10행(AI 6곳 × 2브랜드 중 위 표 외)·lift 2행 등 포함 **34항목 전부 ✓, 불일치 0** — 모달·`screenshots/display_match_report.json`·`/api/.../verify`에서 직접 확인.

## 5. Playwright 실화면 검증 — 64/64 통과 (Render 실배포 · 데스크톱 1440×900 + 모바일 390×844)

**v4 핵심 검증 (3차 심사 지적 대응)**:

- **정적 HTML 4건**: `<meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover">` · 인라인 `<style>` 안 `@media (max-width: 680px)` + 그리드/버튼 규칙 · JS 실행 전 `<body>` 최상단 `<p id="service-oneliner">` 한 줄 설명(“경쟁사 대비 AI 추천 격차를 1:1로 분석” + “주간 AI 추천 공략 워크벤치”) · `<title>` 작품명 `GenRank 경쟁사 AI 공략 워크벤치 — Weekly Rival Action Workbench`.
- **홈 첫 화면 워크벤치**: 서비스 한 줄 설명 표시 · 히어로 대상 사용자/주간 갱신 배지 · `details.open === false`·보이는 `table.data` 0개·`#home-highlights` 비노출(대시보드 인상 제거) · DOM 순서 `#wb-controls` → `#wb-step-prescription` → `#wb-step-execution` · 카테고리 2 · 브랜드/경쟁사 선택지 50개씩(기본 이디야 vs 컴포즈커피) · 빠른 시작 4개 · 우선 보강 모델 `Naver AI Briefing`·유형 `커뮤니티` · FAQ 문구 4종 · 체크리스트 5개·`완료 0/5` → 첫 항목 체크 `완료 1/5`·진행 바 `20%` → 새로고침 후 유지 → 초기화 `완료 0/5` · 브리프 복사 4,350자(`# GenRank 경쟁사 AI 공략 브리프 (Weekly Rival Action Workbench)…`)·토스트 · `.md` 다운로드 내용 동일 · 브랜드 쌍 변경(더벤티 vs 이디야 → `Naver AI Tab`) · 빠른 시작(버거킹 vs 맘스터치)으로 카테고리 전환.
- **카테고리**: `#section-simulator` → `#section-playbook` → `#evidence-details` 순서 · details 닫힘 상태에서 `#section-consensus` 비노출 · summary 클릭 후 5개 진단 섹션 모두 표시 · 우선 보강 모델·유형·체크리스트 5·격차 표 2 · 체크리스트 저장/초기화 · 브랜드 쌍 변경 · 공략 메모 복사(4,350자) · 대조 모달 5개 그룹·34행·불일치 0.
- **모바일 390×844**: 홈 워크벤치·카테고리·대조 모달·브랜드 모두 `scrollWidth=390`, offenders 0, clipped 0, 콘솔 오류 0 · 680px 미디어쿼리로 브랜드/경쟁사 선택 1열 스택 확인 · 체크리스트 헤더 줄바꿈 보정 · 표 좌우 스크롤 안내 표시.
- **플레이북·브랜드 진단·모바일 검증 유지**: 브랜드 전환, 마크다운/텍스트 복사, `.md` 다운로드 내용 일치, 모바일 대조 모달 34행·불일치 0.
- 스크린샷: `docs/screenshots/home_hero.png` · `home_simulator.png`(워크벤치) · `home_highlights.png`(접이식 근거 데이터) · `mobile_home_top.png` · `mobile_home_checklist.png` · `category_simulator_full.png` · `verify_modal.png` · `mobile_verify_modal.png`.

## 6. 화면 수치 ↔ API 원문 대조 스크립트 — 124/124 통과 (Render 실배포)

```
python3 tests/verify_display_matches_api.py --base https://genrank-ai-bias-radar.onrender.com --expect-week 2026-52
→ 결과: PASS=124 FAIL=0 · report=screenshots/display_match_report.json
meta: {"base": "https://genrank-ai-bias-radar.onrender.com", "checked_at": "2026-12-21 13:45:42", "mode": "live", "week_label": "2026-52", "week_start": "2026-12-20", "methodology_version": "7.2"}
```

- v2 88건(홈 하이라이트·카테고리 레이더·플레이북 제목/근거/FAQ/마크다운 복사·다운로드·외식·브랜드·모바일) 유지
- **v3 36건 추가**: 딥링크 `?brand=이디야&rival=컴포즈커피&sim=1` 브랜드 쌍·점수·우선 보강 모델/유형(이름 + `%p`)·체크리스트 5개 제목·근거·지표·맞춤 문구 4종·공략 메모 미리보기=API markdown·클립보드=API markdown, `/verify` API 34/34·5그룹·원문 필드 4종, 모달 요약·행 수=API checks·✓ 전부·✗ 0·그룹 5개·원문 필드/값 표시·닫기, 모바일 시뮬레이터 모델·체크리스트 5개·대조 모달 34행·오류 0.
- v4에서도 같은 124개 항목 전부 통과(대조 스크립트는 접이식 details를 사용자처럼 summary 클릭으로 펼쳐 홈·카테고리 전 구간을 검증).

## 7. 429/503/stale 오류 UI 검증 — 16/16 통과

- **부분 실패(503 citations + 429 matrix)**: 카테고리 레이더 HTTP 200 유지, 노란 배너에 두 오류 안내, 실패 섹션만 빈 안내·나머지 섹션과 시뮬레이터/플레이북은 그대로 표시 → `fault_partial_banner_desktop.png` · `fault_partial_banner_mobile.png`
- **이전 응답 캐시(stale)**: 상류 503에도 TTL 지난 저장 응답으로 200 + “(이전 응답 캐시)” 배지 → `fault_stale_cache_banner_desktop.png`
- **429 QUOTA_EXCEEDED**: 한도 초과 오류 패널 + `다시 시도` → `fault_429_quota_error_desktop.png` · `fault_429_quota_error_mobile.png`
- **503 UNAVAILABLE(브랜드)**: 오류 패널 + `다시 시도` → 상류 복구 후 한 번에 정상 화면 복구 → `fault_503_brand_error_mobile.png` → `fault_503_brand_recovered_mobile.png`
- 위 7개 이미지 모두 `docs/screenshots/`에 복사해 README 본문에 직접 삽입했습니다.

## 8. 남은 한계·주의

- lift는 4주 graph(브랜드 답변 인용) ÷ 1주 citations(카테고리 평균 인용)로 계산하는 근사치입니다. 대조 모달에서 원문 카운트와 공식을 함께 표시합니다.
- 워크벤치·시뮬레이터 브랜드 선택 목록은 언급 지형 상위 15개 + 순위표 기준 50개입니다.
- 오류 주입 검증은 가짜 v2 업스트림 기반이며 실제 GenRank.com에 429/503을 유발하지 않았습니다.
- 모바일 검증은 Playwright `is_mobile` 에뮬레이션이며 실기기(iPhone) 개별 브라우저 차이는 남아 있습니다.
- `GENRANK_API_KEY` 값은 코드·로그·캐시·응답·스크린샷 어디에도 노출되지 않았습니다(스모크·통합 테스트에서 `grk_` 문자열 부재 확인).
