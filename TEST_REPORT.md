# 테스트·검증 결과 보고 — GenRank AI 편향·합의 레이더 (v2.0)

- 최초 작성: 2026-12-19 (v1.0) · **2026-12-21 2차 개선(v2.0) 검증으로 갱신**
- 환경: Linux 샌드박스, Python 3.12.16, 표준 라이브러리만 사용 (외부 패키지 불필요). 검증 보조로만 Playwright 1.66.1(headless Chromium), quickjs, esprima 사용 — 앱 런타임 의존성에는 없음.
- 실행 위치: `genrank-contest/dev/`
- 대상: 로컬 `server.py`(실API 모드/데모 모드) + **Render 실배포 https://genrank-ai-bias-radar.onrender.com**
- 모드: `GENRANK_API_KEY` 미설정 → 데모 모드(2026-51 공개 데이터) / 발급 키 → 실API 모드(**측정 주차 2026-52 · 2026-12-20 에디션 · 방법론 v7.2**)

## 요약 (v2.0)

| 점검 | 결과 | 비고 |
|---|---|---|
| 단위 테스트 (`tests/test_analytics.py`) | **30/30 통과** | v1 23개 + 플레이북·하이라이트·**2026-52 실API 스냅샷 회귀 7개** 추가 |
| HTTP 스모크 테스트 (`tests/smoke_test.sh`) | **54/54 통과** | v1 43개 + 하이라이트·플레이북(기본/브랜드 전환/404/홈 포함) 11개 추가 |
| 실API 모드 통합 흐름 (`tests/live_flow_test.py`) | **통과** | 가짜 GenRank v2 업스트림: Bearer·language=ko·캐시·304·503 재시도·키 비노출 |
| **Render 실배포 확인** | **통과 (2026-12-21)** | `GET /api/health` → `{"ok":true,"mode":"live"}` · `/api/home` → 2026-52 + `highlights` TOP 3(BBQ·컴포즈커피·도미노피자) · `/api/categories/places-cafes/radar` → `playbook`(처방 3·FAQ 4·마크다운 3,850자) · `playbook?brand=이디야` → 3,599자 |
| **화면 표시 수치 ↔ API 응답 일치** (`tests/verify_display_matches_api.py`, Render 실배포 대상) | **88/88 통과** | 데스크톱 1440×900 + 모바일 390×844, 마크다운 복사·다운로드 본문 = API markdown 글자까지 동일 → `screenshots/display_match_report.json` |
| **Playwright 데스크톱+모바일 실화면 검증** (`tests/playwright_verify.py`, Render 실배포 대상) | **21/21 통과** | 가로 스크롤 0(모바일 scrollWidth=390), 넘침 0, 버튼 잘림 0, 콘솔·페이지 오류 0, 브랜드 전환·클립보드 복사·.md 다운로드 동작 → `screenshots/verification_report_live.json` |
| 데모 모드 Playwright 검증 | **21/21 통과** | 같은 스크립트를 데모 서버(2026-51)로 실행 |
| **429/503/stale 오류 UI 검증** (`tests/fault_ui_check.py`) | **16/16 통과** | 부분 오류 배너(503+429), 이전 응답 캐시(stale) 배지, 429 QUOTA_EXCEEDED 오류 패널, 503 브랜드 오류→다시 시도→복구 → `screenshots/fault_ui_report.json` |
| 실브라우저 화면 캡처 | **통과** | Render 실배포 대상 `screenshots/live_*.png`, `screenshots/mobile_*.png`, `docs/screenshots/*.png` |
| JS 문법 검사 (esprima) | **통과** | `app.js`, `charts.js` 파싱 오류 없음 |
| 실API 잘못된 키 | (v1 검증 유지) | 실제 GenRank.com 호출 → 401 한국어 오류 JSON, 키 값 비노출 |

재현 명령:

```bash
cd genrank-contest/dev
python3 -m unittest discover -s tests -p 'test_*.py' -v     # 30 tests
bash tests/smoke_test.sh 8790                                # 54 checks
python3 tests/live_flow_test.py                              # fake upstream 실API 흐름
python3 tests/playwright_verify.py --base https://genrank-ai-bias-radar.onrender.com --label live
python3 tests/fault_ui_check.py                              # 429/503/stale 주입 + 스크린샷
python3 tests/verify_display_matches_api.py --base https://genrank-ai-bias-radar.onrender.com --expect-week 2026-52
python3 tests/run_frontend_check.py                          # (선택, quickjs)
```

---

## 1. 단위 테스트 — 30개 통과

```
(v1 23개: 합의·편향·모멘텀·출처 lift·동시 언급·캐시·ETag/stale·요율 제한·오류 메시지·실API 응답 모양 회귀)
test_action_playbook_demo_default_brand ... ok
test_action_playbook_brand_switch_and_unknown ... ok
test_action_playbook_live_2026_52_snapshot ... ok
test_restaurant_live_2026_52_playbook_not_consensus_pick ... ok
test_weekly_highlights_synthetic ... ok
test_weekly_highlights_live_2026_52_snapshot ... ok
test_highlights_service_demo ... ok

Ran 30 tests in 0.030s — OK
```

**2026-52 실API 스냅샷 회귀** (`tests/fixtures/live_2026_52_*.json`, 키 문자열 없음):
- `live_2026_52_places_cafes_radar.json`: `edition.week_label=2026-52`, `week_start=2026-12-20`, `methodology_version=7.2`, `rankings[0]={컴포즈커피, 194.1346}`, 합의 `강한 합의 0.92` → 플레이북 처방 1 `Naver AI Tab 15.6% ↔ Naver AI Briefing 40.6%`, 처방 2 `fchamall.com ×2.13`, 처방 3 `AI 6곳 중 5곳·가중 합의 92%`, FAQ `1위(194.1점)`가 응답 수치와 일치. 브랜드 전환 `이디야` → `fchamall.com ×3.53`.
- `live_2026_52_restaurant_radar.json`: 맘스터치 플레이북 처방 3 “1순위 합의는 BBQ (엇갈림 44%)”, Google AI Overviews가 맘스터치를 1순위로 꼽은 근거, FAQ `1위(111.0점)`.
- `live_2026_52_home.json`: `highlights.items` = `BBQ(5.36) → 컴포즈커피(5.22) → 도미노피자(4.5)`, 컴포즈커피 이유에 `엇갈림 58% → 강한 합의 92%`, BBQ 이유에 `약한 합의 61% → 엇갈림 44%`, 합의 전환 2건(GPT-6 Luna `더벤티→컴포즈커피`, Google AI Overviews `메가커피→컴포즈커피`), 상위 20위 제한 확인.
- 합성 테스트: 상위 20위 제한으로 45위 브랜드 제외, 변화 점수·이유·헤드라인·합의 판정 변화 보정 계산 확인.

## 2. HTTP 스모크 테스트 — 54개 통과

`bash tests/smoke_test.sh 8790` — v1 43개 + v2 11개:

- `GET /api/home` → 200, 샘플 카테고리 2개·측정 주차 2026-51(데모)·`출처: GenRank.com`, **`highlights.items` 3개**
- `GET /api/highlights` → 200, TOP 3·직전 주차 라벨(2026-50→2026-51)·합의 변화 2건·변화 점수 내림차순
- `GET /api/categories/places-cafes/radar` → 200, **`playbook.available=true`, 처방 3개, 스니펫 ≥4, 마크다운에 `# GenRank 실행 플레이북`·`출처: GenRank.com`**
- `GET /api/categories/places-cafes/playbook` → 200, 기본 브랜드 `컴포즈커피`, 처방 종류 `weak_ai/source_gap/consensus`
- `GET /api/categories/places-cafes/playbook?brand=이디야` → 200, 브랜드 전환 + 마크다운에 `이디야`
- `GET /api/categories/places-cafes/playbook?brand=no-such-brand` → **404 `NOT_FOUND`**
- 그 외 v1 검증(정상 응답·오류 형식·보안 헤더·gzip·`app.js` 키 문자열 없음) 모두 유지

## 3. 실API 모드 통합 테스트 — 가짜 v2 업스트림

`python3 tests/live_flow_test.py` → `실API 모드 통합 흐름 점검 통과 (가짜 업스트림 기준)` (첫 radar 1.03초·업스트림 10회, 재요청 증가 0회, ETag 304 1회, 503 1회 재시도 후 복구, 캐시 파일에 키 없음).

## 4. Render 실배포 (2026-12-21, 실제 GenRank.com · 2026-52주)

```
GET https://genrank-ai-bias-radar.onrender.com/api/health → {"ok":true,"mode":"live"}
GET /api/home                 → 200 week 2026-52 · previous 2026-51 · methodology 7.2 · partial []
    highlights: [BBQ 5.36, 컴포즈커피 5.22, 도미노피자 4.5]
    consensus_shifts: 카페 '저가 커피…' 엇갈림 58% → 강한 합의 92% (2 AI 전환) / 외식 '치킨…' 약한 합의 61% → 엇갈림 44% (2 AI 전환)
GET /api/categories/places-cafes/radar → 200 edition 2026-52 · v7.2 · partial []
    rankings[0] 컴포즈커피 194.1346 · consensus 강한 합의 92% · most_polarized 스타벅스 31%p · top_lift 이디야×fchamall.com ×3.53
    playbook(컴포즈커피): 처방 3 · FAQ 4 · markdown 3,850자
GET /api/categories/places-cafes/playbook?brand=이디야 → 200 markdown 3,599자 (처방2 fchamall.com ×3.53 · 부족 유형 커뮤니티)
GET /api/categories/services-restaurant-brands/radar → 200 playbook(맘스터치) 처방 3 · FAQ 4
```

## 5. 화면 표시 수치 ↔ API 응답 일치 — 88/88 (Render 실배포)

`python3 tests/verify_display_matches_api.py --base https://genrank-ai-bias-radar.onrender.com --expect-week 2026-52`

- 홈: 상단 pill `측정 주차 2026-52 · 2026-12-20 에디션`, 측정 AI `6곳`, 카테고리 `622개`, 샘플 1위 이름·점수(`194.1점`·`111점`), 하이라이트 TOP 3 이름·이유·합의 변화 배지, `출처: GenRank.com`
- 카테고리: 측정 주차 pill·`방법론 v7.2`·인사이트 4개 배지/제목, 합의 판정·헤드라인·`가중 합의 92%`, `스타벅스`·`편차 31%p`, `이디야 × fchamall.com ×3.53`, `15→10 ▲5`, 순위표 상위 5개 점수
- 플레이북: 처방 제목 3개 = API, 근거 문장·FAQ 문구 수(4)·답변 문장, 마크다운 미리보기 = API markdown
- **클립보드 복사 = API markdown(3,850자) 완전 동일**, **.md 다운로드 = API markdown 완전 동일**, 텍스트 요약 복사, 브랜드 전환(이디야) 후 제목·문장 = API playbook(이디야)
- 외식 카테고리 헤드라인·플레이북 제목, 브랜드 진단(맘스터치 `236개 브랜드 중 1위`·`96%`·`2~13위`·`부평구`)
- 모바일 390×844: 측정 주차·하이라이트 3개·합의 판정·플레이북 처방·카드 3개·가로 스크롤 없음·콘솔 오류 0
- 실패 0건 (`screenshots/display_match_report.json`)

## 6. Playwright 데스크톱 1440×900 + 모바일 390×844 — 21/21 (Render 실배포)

`screenshots/verification_report_live.json`:
- 데스크톱 홈/카테고리/브랜드: `scrollWidth=1440/vw=1440`, 넘침 0, 잘림 0, 콘솔·페이지 오류 0, 하이라이트 카드 3, 플레이북 카드 3, 스니펫 4
- 플레이북 상호작용: 브랜드 전환(컴포즈커피→이디야), 마크다운 클립보드 복사(3,599자) + 토스트, 텍스트 요약 복사, `.md 저장`(내용 = 복사본 동일)
- **모바일 390×844** 홈/카테고리/브랜드: `scrollWidth=390/vw=390`, 넘침 0, 잘림 0, 표 좌우 스크롤 안내 표시

생성 스크린샷 (`screenshots/`): `live_home_top.png`, `live_home_full.png`, `live_home_highlights.png`, `live_category_top.png`, `live_category_playbook.png`, `live_category_playbook_ediya.png`, `live_category_consensus.png`, `live_category_bias.png`, `live_category_sources.png`, `live_category_momentum.png`, `live_category_comentions.png`, `live_brand.png`, `mobile_home_top.png`, `mobile_home_highlights.png`, `mobile_category_top.png`, `mobile_category_playbook.png`, `mobile_category_playbook_report.png`, `mobile_category_consensus.png`, `mobile_category_bias.png`, `mobile_category_sources.png`, `mobile_category_momentum.png`, `mobile_category_comentions.png`, `mobile_brand.png`; `docs/screenshots/`에도 README 게시용 사본 저장.

## 7. 오류 안내 UI 검증 (429/503/stale) — 16/16

`python3 tests/fault_ui_check.py` — 가짜 GenRank v2 업스트림(8800대 포트)에 오류를 주입하고 레이더 서버를 실API 모드로 띄워 Playwright로 확인:

| 시나리오 | API 응답 | 화면 동작 | 스크린샷 |
|---|---|---|---|
| A. 부분 실패 (503 citations + 429 RATE_LIMITED matrix) | 200 + `partial` 2건 | 노란 배너 “일부 데이터를 불러오지 못했습니다” + 429/503 한국어 안내, 실패 섹션만 빈 안내, 합의·모멘텀·동시 언급·플레이북은 정상 표시. 모바일 390×844 가로 스크롤 0 | `fault_partial_banner_desktop.png`, `fault_partial_banner_mobile.png` |
| B. 이전 응답 캐시 (stale) | 200 + `partial` “(이전 응답 캐시)” | 배너에 `(이전 응답 캐시)` 표시, 순위표·모멘텀 데이터 유지 | `fault_stale_cache_banner_desktop.png` |
| C. 429 QUOTA_EXCEEDED | 429 + “오늘 또는 이번 달 API 호출 한도를 모두 사용했습니다…” | 오류 패널 “데이터를 불러오지 못했습니다” + 한도 안내 + `다시 시도` 버튼, 모바일 가로 스크롤 0 | `fault_429_quota_error_desktop.png`, `fault_429_quota_error_mobile.png` |
| D. 503 브랜드 개요 → 복구 | 503 + “GenRank.com 지수가 잠시 응답하지 않습니다…” | 오류 패널 + `다시 시도` → 상류 복구 후 클릭 한 번으로 맘스터치 정상 화면 복구 | `fault_503_brand_error_mobile.png`, `fault_503_brand_recovered_mobile.png` |

리포트: `screenshots/fault_ui_report.json`

## 8. 시연 영상 v2

- `genrank-contest/dev/demo_v2.mp4` — 1920×1080 · 30fps · H.264 + AAC 48kHz · **71.90초** · 18.3MB
- 구성: ① 홈 주간 변화 하이라이트(2026-51→2026-52) ② 카페 실행 플레이북(컴포즈커피) ③ 브랜드 전환(이디야)·FAQ 복사 ④ 마크다운 리포트 복사·.md 저장 ⑤ 모바일 390×844 실화면 ⑥ 429/503/stale 부분 오류 배너·이전 응답 캐시 ⑦ 429 안내→503 오류→다시 시도 복구 ⑧ 엔드카드(Render·GitHub·출처)
- 녹화 대상: 로컬 `server.py` 실API 모드(2026-52주 실시간 GenRank.com API v2) + 오류 주입 서버(가짜 v2 업스트림), 모바일은 Playwright 390×844 터치 입력
- 제작 스크립트·기록: `genrank-contest/demo_build_v2/` (`tools/record_clips_v2.py`, `record_results.json` — 녹화 오류 0건)
- YouTube 공개 업로드: https://youtu.be/Dh6hsiTkPi4

## 9. 검증하지 못한 것 / 한계

- 모바일은 Playwright 터치 에뮬레이션(390×844, dpr2)으로 검증했고 실기기(iPhone Safari) 개별 브라우저 차이는 별도 확인하지 않았습니다.
- 오류 UI 검증은 가짜 v2 업스트림에 오류를 주입한 것이며, 실제 GenRank.com 장애를 유발해 재현한 것은 아닙니다(같은 코드 경로).
- Render 무료 플랜은 15분 비활성 후 잠들어 첫 요청이 수십 초 지연될 수 있습니다.
- 실API 표본은 카페 및 베이커리(places-cafes)·외식 프랜차이즈(services-restaurant-brands)·브랜드 맘스터치를 집중 검증했습니다. 임의의 다른 카테고리도 `/categories` 검색으로 열고 같은 분석·플레이북 코드가 동작합니다.
- 질문별 ‘종합’ 순위는 실API가 제공하지 않아 모델별 순위 가중 평균(`~`)으로 계산한 자체 값이며, lift는 4주 그래프 vs 주간 인용의 창 차이로 근사치입니다(화면에 ‘자체 계산’ 표시).
