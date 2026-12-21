# 로컬 테스트 결과 보고 — GenRank AI 편향·합의 레이더

- 테스트 일시: 2026-12-19 (KST) 최초 작성 · **2026-12-21 (KST) 실 API 키 연동 검증으로 갱신**
- 환경: Linux 샌드박스, Python 3.12.16, 표준 라이브러리만 사용 (외부 패키지 불필요)
- 실행 위치: `genrank-contest/dev/`
- 모드: `GENRANK_API_KEY` 미설정 → **데모 모드**(2026-51 공개 데이터 기반) / **2026-12-21 발급 키 → 실API 모드(측정 주차 2026-52 · 2026-12-20 에디션 · 방법론 v7.2)**
- 참고: 앱 자체는 표준 라이브러리만 사용합니다. 테스트 보조로만 quickjs(JS 렌더링 점검)와 esprima(JS 문법 검사)를 pip로 설치해 사용했으며 앱 런타임 의존성·요구사항에는 포함되지 않습니다.

## 요약

| 점검 | 결과 | 비고 |
|---|---|---|
| 단위 테스트 (`tests/test_analytics.py`) | **23/23 통과** | 합의·편향·모멘텀·출처 lift·동시 언급·캐시·ETag/stale·요율 제한·오류 메시지 + 실API 응답 모양 회귀 테스트 3개 |
| HTTP 스모크 테스트 (`tests/smoke_test.sh`) | **43/43 통과** | 실제 서버 기동 + curl, 정상·오류·보안 헤더·gzip |
| 실API 모드 통합 흐름 (`tests/live_flow_test.py`) | **통과** | 가짜 GenRank v2 업스트림: Bearer 헤더, language=ko, 캐시, 304, 503 재시도, 키 비노출 |
| **실 API 실키 연동 (`GENRANK_API_KEY`, `server.py` 실API 모드)** | **통과 (2026-12-21)** | 실제 GenRank.com API v2 · 2026-52주(2026-12-20): 홈·카테고리 레이더·질문 상세·브랜드 검색·브랜드 진단 모두 200, 부분 실패 0건. 응답 모양 차이 3건 보완 후 재검증 |
| **실브라우저 화면 캡처 (headless Chromium / Playwright)** | **통과 (2026-12-21)** | 실API 서버 대상 홈·카테고리 5개 섹션·브랜드 진단 캡처, 콘솔·페이지 오류 0건 → `docs/screenshots/` |
| 실API 잘못된 키 (`GENRANK_API_KEY=grk_invalid_…`) | **통과** | 실제 GenRank.com 호출 → 401 JSON 오류 메시지, 0.38초, 키 값 비노출 |
| 프론트엔드 렌더링 (`tests/run_frontend_check.py`, quickjs DOM 하네스) | **통과** | 홈·카테고리·브랜드·오류 화면 렌더링 + 차트 SVG 생성 (실API 데이터로도 통과) |
| JS 문법 검사 (esprima) | **통과** | `app.js`, `charts.js` 파싱 오류 없음 |

재현 명령:

```bash
cd genrank-contest/dev
python3 -m unittest discover -s tests -p 'test_*.py' -v
bash tests/smoke_test.sh 8790
python3 tests/live_flow_test.py
python3 tests/run_frontend_check.py
```

---

## 1. 단위 테스트 — 23개 통과

```
test_comention_clusters ... ok
test_consensus_empty_responses ... ok
test_consensus_hamburger_all_pick_burgerking_but_spread_below ... ok
test_consensus_split_cafe_lowprice ... ok
test_consensus_unanimous_cafe_best ... ok
test_entity_bias ... ok
test_entity_bias_filters_retired_models ... ok
test_insights_generation ... ok
test_korean_particles ... ok
test_mentions_bias ... ok
test_momentum ... ok
test_momentum_live_history_top_level_points ... ok
test_momentum_without_history ... ok
test_source_trace_empty ... ok
test_source_trace_live_graph_flat_links ... ok
test_source_trace_restaurant_lift ... ok
test_week_label_matches_genrank_notation ... ok
test_api_error_user_messages ... ok
test_client_cache_file_location ... ok
test_client_cache_hit_revalidate_and_stale ... ok
test_demo_mode_skips_network ... ok
test_file_cache_roundtrip_and_touch ... ok
test_rate_limiter_bursts_then_waits ... ok

Ran 23 tests in 0.012s — OK
```

실API 응답 모양 회귀 테스트 3개 (2026-12-21 추가):
- `test_momentum_live_history_top_level_points`: 실 API v2 `/categories/{key}/history`는 `points`를 최상위 배열로 주고 `entities[].points`는 빈 배열 → 4주 모멘텀·스파크라인·상승/하락 계산 확인.
- `test_source_trace_live_graph_flat_links`: 실 API v2 `/graph`는 `sources.links` 평면 배열이고 `domains[]`에 링크가 없음 → 브랜드별 출처 비중·lift·top_lifts 계산 확인.
- `test_entity_bias_filters_retired_models`: 브랜드 개요 질문의 4주 창에 섞이는 은퇴 모델(`serpapi/bing-copilot` 등)을 제외하고 현재 패널 6곳만 비교하는지 확인.

핵심 검증값:
- **주차 표기**: `2026-12-13`(일) 시작 주 → `2026-51` (GenRank 표기와 일치, 주의 토요일 ISO 주차 사용).
- **합의 진단 — 저가 커피 질문**: `엇갈림`, 합의 1순위 `컴포즈커피` 3/6곳. ChatGPT=`더벤티` 1순위, Claude/Gemini/네이버 AI 브리핑=`컴포즈커피`, 구글 AI 개요·네이버 AI탭=`메가엠지씨커피`. `더벤티`는 ChatGPT 1위 ↔ 네이버 AI 브리핑 5위(격차 4계단).
- **합의 진단 — 카페 프랜차이즈 순위 질문**: `만장일치` 6/6, `메가엠지씨커피`.
- **합의 진단 — 햄버거 질문**: 6곳 모두 `버거킹` 1순위(만장일치)이지만 `맘스터치`는 3위~6위로 격차 3계단.
- **4주 모멘텀(카페)**: `메가엠지씨커피` 25위 → 8위(▲17), 컴포즈커피 최근 4주 내내 1위(변화 0).
- **AI별 편차(카페 언급 표)**: 가장 갈리는 브랜드 `컴포즈커피` — 최고 12/32(37.5%) ↔ 최저 5/32(15.6%), 편차 21.9%p.
- **출처 역추적(외식)**: 카테고리 1위 출처 `blog.naver.com` 16개 답변. `교촌치킨` 답변의 `fchamall.com` 인용 12건, lift 6.7배(평균 6.4% → 42.9%). 상위 lift 모두 fchamall.com(교촌치킨 6.72 · bhc 6.16 · BBQ 5.70).
- **동시 언급 클러스터(외식)**: `bhc · 교촌치킨 · 굽네치킨`, `맘스터치 · 버거킹 · 맥도날드`, `동대문 엽기떡볶이 · 신전떡볶이 · 청년다방` 등. 최다 동시 언급 쌍 26건(맘스터치×버거킹).
- **캐시/오류 처리**: TTL 이내 재요청은 백엔드 호출 0회, TTL 만료 후 ETag 조건부 요청으로 304면 본문 미수신, 상류 503이면 이전 캐시를 stale로 반환, 캐시가 없으면 `ApiError` 전파, 캐시 파일에 API 키 문자열 없음.
- **요율 제한**: 분당 10건 설정 시 첫 10건은 즉시(버스트), 11번째는 6초 대기.

## 2. HTTP 스모크 테스트 — 43개 통과

`bash tests/smoke_test.sh 8790` 출력 요약:

- 정상 응답: `/api/health`, `/api/status`, `/api/home`, `/api/categories?q=카페`, `/api/categories/places-cafes/radar`, `/api/categories/services-restaurant-brands/radar`, `/api/categories/places-cafes/question/cafes-best-general`, `/api/entities/search?q=맘스터치`, `/api/entities/moms-touch/radar` 모두 200.
- 데이터 검증:
  - 홈: 샘플 카테고리 2개, 측정 주차 `2026-51`, `출처: GenRank.com`.
  - 카페 레이더: 합의 `엇갈림`·컴포즈커피 3곳, 모멘텀 `메가엠지씨커피 +17`, 출처 도메인·브랜드 lift·동시 언급 노드/엣지 존재, 측정 주차·출처 표기.
  - 외식 레이더: `버거킹` 만장일치, `fchamall.com` 출처 쏠림.
  - 질문 상세: `만장일치` 메가엠지씨커피 6/6 + 질문 인용 출처.
  - 브랜드 진단(맘스터치): 질문별 편차·인용 출처·함께 언급된 브랜드·지역 6개·4주 추이.
- 오류 응답: 없는 카테고리 404 `NOT_FOUND`, 브랜드 404, 검색어 없는 `/api/entities/search` 400 `VALIDATION_ERROR`, `POST /api/home` 405 `METHOD_NOT_ALLOWED`, `/api/unknown/path` 404 JSON.
- 정적 파일: `/`, `/app.js`, `/charts.js`, `/styles.css`, `/favicon.svg` 200. index.html에 `출처: GenRank.com`·뷰포트 메타·외부 스크립트 포함. app.js에 `grk_`/`Bearer ` 문자열 없음.
- 보안 헤더: `X-Content-Type-Options: nosniff`, `Content-Security-Policy`, `Referrer-Policy` 확인. gzip 압축 응답 확인.
- 데모 응답 시간(로컬): `/api/home` 0.0009s, 카페 radar 0.0036s, 브랜드 radar 0.0027s.

## 3. 실API 모드 통합 테스트 — 가짜 v2 업스트림

`python3 tests/live_flow_test.py` (로컬 8796 포트에 GenRank API v2 모양의 가짜 서버, 8797 포트에 레이더 서버를 실API 모드로 기동):

```
status: 200 mode: live
radar: HTTP 200 in 1.05s | calls so far: 10
consensus: 엇갈림 1순위가 갈렸습니다 — '컴포즈커피' 3곳, '메가엠지씨커피' 2곳, '더벤티' 1곳.
cache check: upstream calls 10 → 10 (재요청 시 증가 없어야 함)
entity radar: 200 맘스터치 | questions: 10
question detail: 200 만장일치
cache files: 12
etag revalidate: status 200 upstream calls 13 → 14
question live: HTTP 200 in 0.00s verdict=엇갈림

실API 모드 통합 흐름 점검 통과 (가짜 업스트림 기준)
```

- 가짜 업스트림은 `Authorization: Bearer <키>` 와 `language` 파라미터가 없으면 401/400을 반환하도록 했고, 레이더 서버가 모든 요청에 붙이는 것을 통과로 확인.
- `/citations` 첫 요청에 503(Retry-After: 1) → 1회 재시도 후 200으로 복구, 화면 `partial`에 오류가 남지 않음.
- 첫 radar(10회 호출, 1.05초) 이후 같은 화면 재요청은 업스트림 호출 증가 0회(파일 캐시 히트). `cache/api/*.json` 12개 생성.
- 캐시 만료(저장 시각 0으로 조작) 후 재요청 → ETag 조건부 요청 1회(304)만 업스트림에 도달.
- API 응답·캐시 파일 어디에도 키 문자열(`grk_…`, `Bearer`)이 없음을 확인.

## 4. 실 API 실키 연동 (2026-12-21, 실제 GenRank.com · 2026-52주)

`GENRANK_API_KEY`를 서버 환경변수로만 주입해 `server.py`를 실API 모드로 기동하고 HTTP로 호출 (키 값은 어떠한 출력·파일에도 기록되지 않음).

```
GET /api/status            → 200 mode=live  "GENRANK_API_KEY로 실시간 API를 호출합니다."
GET /api/home              → 200  1.56s   week 2026-52 (week_start 2026-12-20, run_status completed)
     panel: GPT-6 Luna 25% · Naver AI Briefing 23% · Claude Haiku 5.5 19% · Gemini 3.5 Flash-Lite 16% · Google AI Overviews 9% · Naver AI Tab 8%
     size: models 6, categories_total 622
     samples: 카페 및 베이커리(브랜드 361·질문 8·지역 질문 75, 1위 컴포즈커피) · 외식 프랜차이즈(브랜드 236·질문 8, 1위 맘스터치)
GET /api/categories?q=카페 → 200  5건 (places-cafes, places-study-cafes, …)
GET /api/categories/places-cafes/radar → 200 2.88s  edition 2026-52 · v7.2 · partial 0건
     consensus(저가 커피 질문): 강한 합의 — AI 6곳 중 5곳 컴포즈커피 1순위, 가중 합의 92%, Naver AI Tab만 메가커피
     가장 갈리는 브랜드: 스타벅스 (Claude Haiku 5.5 31% ↔ GPT-6 Luna 0%, 31%p)
     4주 모멘텀: 메가엠지씨커피 15→10위(▲5), 스타벅스 9→7(▲2), 더벤티 7→6(▲1) / 이디야 6→8위(▼2)
     출처 쏠림: 이디야×fchamall.com ×3.53, 더벤티×a-ha.io ×2.93, 메가커피×a-ha.io ×2.9
     인사이트 4개(합의·편차·모멘텀·출처) 모두 생성
GET /api/entities/search?q=맘스터치 → 200 (맘스터치 id 246b178b-…)
GET /api/entities/246b178b-…/radar → 200  맘스터치: 외식 프랜차이즈 1위/236, 질문 6개, 출처 10여 곳, 지역 순위 부평구 38위
GET /api/status (after) → stats: hits 20, misses 0, errors 0, stale 0 (파일 캐시 히트)
```

- 첫 호출 후 `cache/api/*.json` 16개가 생성됐고, 같은 화면 재요청은 캐시 히트(새 업스트림 호출 0회)였습니다.
- `cache/api/*.json`·응답 본문 어디에도 키 문자열(`grk_`)이나 `Bearer` 값이 없음을 `grep`으로 확인했습니다.
- 실 API 연동 중 발견해 고친 응답 모양 차이 3건: ① history `points` 최상위 배열 ② graph `sources.links` 평면 배열 ③ 브랜드 개요 질문의 은퇴 모델 혼입. 보완 전에는 모멘텀 상승/하락·스파크라인·브랜드 출처 쏠림이 비어 있었고, 보완 후 실값으로 채워졌습니다.
- 실브라우저 확인: 이 환경의 원격 브라우저는 로컬 서버에 접근할 수 없어, **headless Chromium(Playwright 1.66.1)**을 로컬에 설치해 실API 서버(`http://127.0.0.1:8799`)에 접속했습니다. 1440×900 뷰포트로 홈·카테고리 레이더 5개 섹션·브랜드 진단을 캡처했고 콘솔·페이지 오류 0건이었습니다 (`docs/screenshots/`).

### 잘못된 키 오류 처리 (실제 GenRank.com)

`GENRANK_API_KEY=grk_invalid_for_smoke_test_only python3 server.py` → `GET /api/categories/services-restaurant-brands/radar`:

```
HTTP 401 in 0.382s
{"ok":false,"error":{"code":"UNAUTHORIZED","message":"GenRank API 키가 없거나 만료되었습니다. 서버의 GENRANK_API_KEY 환경변수를 확인해 주세요.","status":401}}
```

- 실제 GenRank.com API v2에 연결·응답 수신은 정상이며, 401을 화면용 한국어 오류 JSON으로 변환. 응답 본문에 키 값 0건.

## 5. 프론트엔드 렌더링 점검 (quickjs DOM 하네스)

`python3 tests/run_frontend_check.py` — 실제 로컬 서버 API를 호출해 `charts.js`+`app.js`를 실행:

```
HOME: GenRank AI 편향·합의 레이더 | html chars: 4408
CATEGORY: 카페 및 베이커리 · AI 편향·합의 레이더 | html chars: 71608
BRAND: 맘스터치 · 브랜드 진단 · AI 편향·합의 레이더 | html chars: 12097
ERROR VIEW chars: 299
모든 프론트엔드 렌더링 점검 통과
```

- 확인한 문자열: 홈(“AI 6곳은 같은 1등을 고를까”, 원클릭 체험, 샘플 카테고리), 카테고리(“AI 합의 vs 편향 진단”, “인용 출처 영향력 역추적”, “4주 모멘텀”, “동시 언급(Co-mention) 경쟁 지도”, “1순위가 갈렸습니다”, 출처 표기, `<svg>`), 브랜드(“질문별 AI 서비스 순위 편차”, “인용 출처”, “함께 언급된 경쟁 브랜드”, “지역별 순위”, `<svg>`).
- 레이더 차트 영역(`radar-box`)이 선택 브랜드(컴포즈커피)로 SVG를 생성.
- 없는 카테고리 → 친화적 오류 화면 + 다시 시도 버튼.
- `app.js`·`charts.js` 문법 검사(esprima) 통과.

## 6. 검증하지 못한 것 (한계)

- **공개 배포 URL**: 2026-12-21 시점에 호스팅(Render·Railway·Vercel·Cloudflare 등) 계정 로그인이 없어 실제 배포는 하지 못했습니다. `Dockerfile`·`Procfile`·`render.yaml`로 배포 준비는 완료되어 있습니다.
- **모바일 실기기 화면**: CSS 미디어쿼리(960px/680px)로 모바일 레이아웃을 정의하고 데스크톱 headless Chromium 캡처와 quickjs 렌더링으로 확인했지만, 실제 휴대폰 브라우저에서는 확인하지 못했습니다. 배포 후 실기기 확인이 필요합니다.
- **다른 카테고리 표본**: 실 API에서는 카페 및 베이커리(places-cafes)와 브랜드 맘스터치를 집중 확인했습니다. 임의의 다른 카테고리도 `/categories` 검색으로 열 수 있으나, 표본이 좁습니다.
