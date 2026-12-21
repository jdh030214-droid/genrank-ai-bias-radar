# 테스트·검증 결과 보고 — GenRank AI 편향·합의 레이더 (v3.0)

- 최초 작성: 2026-12-19 (v1.0) · 2026-12-21 2차 개선(v2.0) · **2026-12-21 3차 개선(v3.0) 검증으로 갱신**
- 환경: Linux 샌드박스, Python 3.12.16, 표준 라이브러리만 사용 (외부 패키지 불필요). 검증 보조로만 Playwright 1.66.1(headless Chromium), quickjs, esprima 사용 — 앱 런타임 의존성에는 없음.
- 실행 위치: `genrank-contest/dev/`
- 대상: 로컬 `server.py`(실API 모드/데모 모드) + **Render 실배포 https://genrank-ai-bias-radar.onrender.com** (v3.0 자동 배포 2026-12-21)
- 모드: `GENRANK_API_KEY` 미설정 → 데모 모드(2026-51 공개 데이터) / 발급 키 → 실API 모드(**측정 주차 2026-52 · 2026-12-20 에디션 · 방법론 v7.2**)

## 요약 (v3.0)

| 점검 | 결과 | 비고 |
|---|---|---|
| 단위 테스트 (`tests/test_analytics.py`) | **35/35 통과** | v2 30개 + **1:1 시뮬레이터 4개·verify 1개** 추가 |
| HTTP 스모크 테스트 (`tests/smoke_test.sh`) | **66/66 통과** | v2 54개 + `/versus`(기본 3·브랜드 쌍 2·404 2)·`/verify`(기본 3·브랜드 쌍 2) 12개 추가 |
| 실API 모드 통합 흐름 (`tests/live_flow_test.py`) | **통과** | 가짜 GenRank v2 업스트림: Bearer·language=ko·캐시·304·503 재시도·키 비노출 |
| **Render 실배포 확인** | **통과** | `/api/health` live · `/api/home` 2026-52·highlights TOP 3 · `/api/categories/places-cafes/versus?brand=이디야&rival=컴포즈커피` 200 · `/verify` **34/34 일치** |
| **화면 표시 수치 ↔ API 원문 대조** (`tests/verify_display_matches_api.py`, Render 실배포 대상) | **124/124 통과** | v2 88건 + v3 36건(히어로·1:1 시뮬레이터·API v2 대조 모달·모바일 대조 모달) → `screenshots/display_match_report.json` |
| **Playwright 데스크톱+모바일 실화면 검증** (`tests/playwright_verify.py`, Render 실배포 대상) | **39/39 통과** | 가로 스크롤 0(모바일 390), 넘침 0, 버튼 잘림 0, 콘솔 오류 0 · 히어로 배지·주간 체크 카드·시뮬레이터 체크 유지(localStorage)·브랜드 쌍 전환·공략 메모 복사·대조 모달 34행 ✓·모바일 대조 모달 → `screenshots/verification_report_live.json` |
| 데모 모드 Playwright 검증 | **39/39 통과** | 같은 스크립트를 데모 서버(2026-51)로 실행 (2026-12-21) |
| **429/503/stale 오류 UI 검증** (`tests/fault_ui_check.py`) | **16/16 통과** | 부분 오류 배너(503+429), 이전 응답 캐시(stale) 배지, 429 QUOTA_EXCEEDED 오류 패널, 503 브랜드 오류→다시 시도→복구 → `screenshots/fault_ui_report.json` |
| 실브라우저 화면 캡처 | **통과** | Render 실배포 대상 `screenshots/live_*.png`, `screenshots/mobile_*.png`, `docs/screenshots/*.png` (히어로·시뮬레이터·대조 모달·모바일·오류) |
| JS 문법 검사 (esprima) | **통과** | `web/app.js` 파싱 오류 없음 |
| 실API 잘못된 키 | (v1 검증 유지) | 실제 GenRank.com 호출 → 401 한국어 오류 JSON, 키 값 비노출 |

재현 명령:

```bash
cd genrank-contest/dev
python3 -m unittest discover -s tests -p 'test_*.py' -v     # 35 tests
bash tests/smoke_test.sh 8790                                # 66 checks
python3 tests/live_flow_test.py                              # fake upstream 실API 흐름
python3 tests/playwright_verify.py --base https://genrank-ai-bias-radar.onrender.com --label live   # 39 checks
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

- `test_versus_live_2026_52_cafe_challenger`: 이디야(8위) vs 컴포즈커피(1위) → 우선 보강 AI 모델 `Naver AI Briefing` **-21.9%p**, 채널 `a-ha.io`·`blog.naver.com`; 우선 보강 출처 유형 `커뮤니티` **-16.9%p**, 채널 `a-ha.io`; 체크리스트 종류 `[weak_ai, source_gap, consensus, strength, weekly]` 5개, 근거·실행·지표 완비; 제목에 `21.9%p`·`커뮤니티`·`1순위 탈환`; 맞춤 문구 ≥4, 비교 문구에 `이디야 8위(87.3점)`; 마크다운 `# GenRank 1:1 공략 시뮬레이터 — 이디야 vs 컴포즈커피`·`출처: GenRank.com`·`2026-52`.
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
    → checklist 5개 · snippets 4개 · markdown 4,306자 · comention 33회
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

## 5. Playwright 실화면 검증 — 39/39 통과 (Render 실배포 · 데스크톱 1440×900 + 모바일 390×844)

**v2 21건 유지** + **v3 18건 추가**:

- 홈: 히어로 대상 사용자 배지 `🎯 카페·외식·생활 브랜드 마케터를 위한`, 주간 갱신 배지 `🗓 매주 월요일 새 에디션마다 AI 추천 격차와 이번 주 실행 처방을 자동 갱신`, 주간 체크 카드 3단계(`AI 1순위 합의 변화 2건 확인`), 1:1 브랜드 쌍 카드 4개.
- 카테고리: DOM 순서 `#section-simulator` → `#section-playbook` → `#section-consensus`, 우선 보강 AI 모델·출처 유형 카드 + 체크리스트 5개, 격차 표 2개.
- 시뮬레이터 상호작용: 첫 항목 체크 → `완료 1/5` → **새로고침 후 체크 유지(localStorage)** → 초기화 `완료 0/5`; 브랜드 쌍 `이디야 vs 컴포즈커피`로 변경 시 `Naver AI Briefing`·`커뮤니티`로 갱신; `📋 공략 메모 복사` 클립보드 4,306자(제목·출처·체크리스트 포함).
- 대조 검증 모달: 요약 `34 / 34 항목 일치 · 불일치 0건`, 5개 그룹·34행·`.v-match.no` 0개, `week_start`·`score`·`mentions/trials`·`lift` 원문 필드 노출, 닫기(hidden) 동작. 스크린샷 `screenshots/live_verify_modal.png`, `docs/screenshots/verify_modal.png`.
- 모바일 390×844: 홈·카테고리(시뮬레이터 포함)·대조 모달 열림 상태·브랜드 진단 모두 `scrollWidth=390`, offenders 0, clipped 0, 콘솔 오류 0; 대조 모달 34행·불일치 0. 스크린샷 `docs/screenshots/mobile_home_top.png`, `mobile_category_simulator.png`, `mobile_verify_modal.png` 등.
- 플레이북(브랜드 전환·마크다운/텍스트 복사·.md 다운로드 내용 일치) 및 v2 모바일 검증 모두 유지.

## 6. 화면 수치 ↔ API 원문 대조 스크립트 — 124/124 통과 (Render 실배포)

```
python3 tests/verify_display_matches_api.py --base https://genrank-ai-bias-radar.onrender.com --expect-week 2026-52
→ 결과: PASS=124 FAIL=0 · report=screenshots/display_match_report.json
meta: {"base": "https://genrank-ai-bias-radar.onrender.com", "checked_at": "2026-12-21 13:45:42", "mode": "live", "week_label": "2026-52", "week_start": "2026-12-20", "methodology_version": "7.2"}
```

- v2 88건(홈 하이라이트·카테고리 레이더·플레이북 제목/근거/FAQ/마크다운 복사·다운로드·외식·브랜드·모바일) 유지
- **v3 36건 추가**: 딥링크 `?brand=이디야&rival=컴포즈커피&sim=1` 브랜드 쌍·점수·우선 보강 모델/유형(이름 + `%p`)·체크리스트 5개 제목·근거·지표·맞춤 문구 4종·공략 메모 미리보기=API markdown·클립보드=API markdown, `/verify` API 34/34·5그룹·원문 필드 4종, 모달 요약·행 수=API checks·✓ 전부·✗ 0·그룹 5개·원문 필드/값 표시·닫기, 모바일 시뮬레이터 모델·체크리스트 5개·대조 모달 34행·오류 0.
- 데모 서버 대상으로도 같은 스크립트 실행 → 118/119(유일한 실패는 “API /api/home 모드 live” — 데모 모드라 예상된 차이), 나머지 전부 통과.

## 7. 429/503/stale 오류 UI 검증 — 16/16 통과

- **부분 실패(503 citations + 429 matrix)**: 카테고리 레이더 HTTP 200 유지, 노란 배너에 두 오류 안내, 실패 섹션만 빈 안내·나머지 섹션과 시뮬레이터/플레이북은 그대로 표시 → `fault_partial_banner_desktop.png` · `fault_partial_banner_mobile.png`
- **이전 응답 캐시(stale)**: 상류 503에도 TTL 지난 저장 응답으로 200 + “(이전 응답 캐시)” 배지 → `fault_stale_cache_banner_desktop.png`
- **429 QUOTA_EXCEEDED**: 한도 초과 오류 패널 + `다시 시도` → `fault_429_quota_error_desktop.png` · `fault_429_quota_error_mobile.png`
- **503 UNAVAILABLE(브랜드)**: 오류 패널 + `다시 시도` → 상류 복구 후 한 번에 정상 화면 복구 → `fault_503_brand_error_mobile.png` → `fault_503_brand_recovered_mobile.png`
- 위 7개 이미지 모두 `docs/screenshots/`에 복사해 README 본문에 직접 삽입했습니다.

## 8. 남은 한계·주의

- lift는 4주 graph(브랜드 답변 인용) ÷ 1주 citations(카테고리 평균 인용)로 계산하는 근사치입니다. 대조 모달에서 원문 카운트와 공식을 함께 표시합니다.
- 시뮬레이터 브랜드 선택 목록은 언급 지형 상위 15개 + 순위표 기준입니다.
- 오류 주입 검증은 가짜 v2 업스트림 기반이며 실제 GenRank.com에 429/503을 유발하지 않았습니다.
- 모바일 검증은 Playwright `is_mobile` 에뮬레이션이며 실기기(iPhone) 개별 브라우저 차이는 남아 있습니다.
- `GENRANK_API_KEY` 값은 코드·로그·캐시·응답·스크린샷 어디에도 노출되지 않았습니다(스모크·통합 테스트에서 `grk_` 문자열 부재 확인).
