# GenRank AI 편향·합의 레이더

**이 서비스는 새 메뉴나 캠페인을 내기 전에 “AI에게 카페·외식 브랜드를 물으면 우리 브랜드가 몇 위로 불리는지”가 궁금한 프랜차이즈·중소 브랜드 마케터가, AI 서비스 6곳의 추천이 어디서 갈리고 어떤 출처가 순위를 밀어올리는지 한 화면에서 5분 만에 진단하려고 여는 웹 서비스입니다.**

지금은 같은 질문을 ChatGPT·네이버 AI 브리핑·Claude·Gemini·구글 AI 개요·네이버 AI탭에 하나씩 던져 답변을 손으로 세고, 답변이 인용한 사이트를 눈으로 비교한 뒤, 주마다 바뀐 순위를 스프레드시트에 옮겨 적어야 합니다. **AI 편향·합의 레이더**는 GenRank.com API v2의 여러 데이터(카테고리 순위 · 4주 추이 · AI 서비스별 언급 · 질문별 원문 답변과 인용 출처 · 함께 언급된 브랜드 · 지역 순위)를 엮어 ① AI 6곳이 같은 1위를 골랐는지, ② 어느 AI에서 강하고 약한지, ③ 어떤 사이트 인용이 이 브랜드 답변에 쏠리는지, ④ 4주 동안 오르는지 내리는지, ⑤ 누구와 함께 언급되는지를 자동으로 보여 줍니다. 손으로 하던 비교·집계를 대신하고, 한 번에 하나의 AI만 보면 놓치는 **AI 간 차이와 출처 편향**을 드러냅니다.

> 데이터 출처: **GenRank.com** (`출처: GenRank.com` 을 화면 상단·하단에 표시). 이 서비스는 GenRank.com의 보증을 받지 않았습니다.
> GenRank.com 순위는 품질·판매 순위가 아니라 AI 서비스가 같은 질문에 답하며 브랜드를 **언급한 결과**입니다.
>
> 🔗 **GitHub 공개 저장소**: https://github.com/jdh030214-droid/genrank-ai-bias-radar
> 🖼 **실제 화면 (실 API 2026-52주, headless Chromium 캡처)**: [홈](docs/screenshots/home.png) · [AI 합의 vs 편향](docs/screenshots/category_consensus.png) · [AI별 언급 지형](docs/screenshots/category_bias.png) · [인용 출처 역추적](docs/screenshots/category_sources.png) · [4주 모멘텀](docs/screenshots/category_momentum.png) · [동시 언급 지도](docs/screenshots/category_comentions.png) · [브랜드 진단](docs/screenshots/brand.png)
> 🎬 **시연 영상**: `demo_v1.mp4` (1920×1080, 약 64초 — 실제 `server.py` 실API 화면을 녹화하고 자막·내레이션을 입힌 작품 사용 시연, YouTube 공개 업로드용이라 저장소에는 용량 때문에 포함하지 않음)

---

## 1. 무엇을 보여 주나 (심사 기준 대응)

| 심사 항목 | 구현 내용 | 화면 위치 |
|---|---|---|
| **데이터 활용 25** | 세 가지 핵심 분석 + 측정 주차·출처 표기 | 아래 ①~⑤ |
| **문제와 사용자 20** | 첫 문단의 사용자·상황 정의, 첫 화면에서 서비스 설명, 원클릭 체험 버튼 | 홈 화면 |
| **완성도 25** | 서버 단일 실행, 빈 결과·느린 응답·429/503 오류 처리, 모바일 반응형 | 전체 |
| **독창성 20** | 순위표·챗봇이 아닌 “합의 vs 편향 · 출처 역추적 · 경쟁 지도” | 카테고리 레이더 |
| **기술 품질 10** | 표준 라이브러리만 사용, 모듈 분리, `cache/` 캐싱(ETag/조건부 요청/stale), 키 서버 보관 | `app/`, `web/`, `tests/` |

### ① AI 모델별 합의 vs 편향 진단
- 질문 하나에 AI 6곳이 **같은 1순위를 골랐는지** 판정합니다: `만장일치 / 강한 합의 / 약한 합의 / 엇갈림`.
- `합의 지수(가중 합의)` = 같은 1순위를 고른 AI들의 가중치 합 ÷ 응답한 AI 가중치 합.
- **브랜드별 AI 순위 매트릭스**: 각 AI 답변에서 몇 번째로 언급됐는지 나란히 비교, AI별 격차(최고-최저) 표시.
- 예시(2026-51, 카페 저가 커피 질문): AI 6곳 중 3곳만 `컴포즈커피`를 1순위로 골랐고 `ChatGPT`는 `더벤티`, `구글 AI 개요`·`네이버 AI탭`은 `메가엠지씨커피`를 1순위로 골라 **합의 50%·엇갈림**으로 진단됩니다.
- **AI 서비스별 언급 지형**: `/categories/{key}/matrix`의 4주 언급 수(32개 답변 중)를 레이더 차트와 히트 표로 보여 주고, 언급률 편차가 가장 큰 브랜드를 자동으로 짚어 줍니다.

### ② 인용 출처 영향력 역추적
- 카테고리 차원: `/categories/{key}/citations`의 도메인·출처 유형별 인용 수.
- 브랜드 차원: `/categories/{key}/graph`의 `domain → entity` 링크로 **그 브랜드를 언급한 답변이 유독 많이 인용한 사이트**를 찾습니다.
- `lift = (브랜드 언급 답변 중 해당 출처 인용 비중) ÷ (카테고리 전체 답변 중 해당 출처 인용 비중)` — 1보다 크면 평균보다 쏠린 출처.
- 예시(2026-51, 외식): `교촌치킨` 답변은 `fchamall.com` 인용 비중이 카테고리 평균의 **6.7배**(12개 답변)로, 출처 쏠림 1위로 잡힙니다.

### ③ 4주 모멘텀 & ④ 동시 언급 경쟁 구도
- `/categories/{key}/history`(8주)와 `/rankings`로 **4주 순위 변화**(최근 4주 창 시작 대비), 1주 변화(직전 에디션 대비), 상승·하락 브랜드, 순위 스파크라인을 그립니다.
- 예시(2026-51, 카페): `메가엠지씨커피`가 4주 만에 25위 → 8위(▲17).
- `/categories/{key}/graph`로 같은 답변에 함께 언급된 브랜드 네트워크를 그리고, 간단한 그리디 클러스터링으로 경쟁 그룹(예: `bhc · 교촌치킨 · 굽네치킨`, `맘스터치 · 버거킹 · 맥도날드`)을 묶습니다. 노드를 누르면 그 브랜드의 경쟁 상대와 동시 언급 수가 보입니다.

### ⑤ 브랜드 진단 화면
- `/entities/{id}/overview` 하나로: 카테고리별 순위, **질문별 AI 서비스 순위 편차**(가장 갈리는 질문 자동 강조), 언급 답변의 인용 출처, 함께 언급된 경쟁 브랜드, 최근 4주 추이, **지역별 순위**(`regions`).
- 홈의 검색창에서 브랜드(예: `맘스터치`, `컴포즈커피`)나 카테고리를 검색하거나, 원클릭 체험 버튼으로 바로 열 수 있습니다.

### 실 API 연동 확인 값 (2026-12-21 확인 · 측정 주차 2026-52 · 2026-12-20 에디션 · 방법론 v7.2)
- 발급받은 `GENRANK_API_KEY`로 `server.py`를 실API 모드로 실행해 홈·카테고리 레이더·질문 상세·브랜드 검색·브랜드 진단·검색을 모두 HTTP 200으로 확인했습니다(부분 실패 0건).
- AI 패널 6곳: GPT-6 Luna 25% · Naver AI Briefing 23% · Claude Haiku 5.5 19% · Gemini 3.5 Flash-Lite 16% · Google AI Overviews 9% · Naver AI Tab 8% · 카테고리 622개.
- **합의 vs 편향** — ‘저가 커피 브랜드 중에 맛있는 곳 어디야?’: AI 6곳 중 5곳이 `컴포즈커피`를 1순위로 꼽아 **강한 합의(가중 합의 92%)**. Naver AI Tab만 `메가커피`를 1순위로 꼽았습니다.
- **AI별 편차** — 4주 언급률이 가장 갈리는 브랜드는 `스타벅스`: Claude Haiku 5.5 31% ↔ GPT-6 Luna 0% (31%p).
- **4주 모멘텀(카페)** — `메가엠지씨커피` 15위→10위(▲5), `스타벅스` 9→7(▲2), `더벤티` 7→6(▲1) / `이디야` 6→8(▼2).
- **출처 쏠림** — `이디야` × `fchamall.com` ×3.53(브랜드 답변 인용 29% vs 카테고리 평균 8%), `더벤티` × `a-ha.io` ×2.93.
- **브랜드 진단(맘스터치)** — 외식 프랜차이즈 1위/236개 브랜드, 핵심 질문 언급률 96%, 지역 순위 부평구 38위.
- 실 API의 응답 모양(최상위 `points` 배열, 평면 `sources.links` 배열, 4주 창에 섞이는 은퇴 모델)에 맞춰 분석 계층을 보완했고, 아래 데모 모드의 2026-51 공개 자료 스냅샷과 같은 화면이 그대로 동작합니다.

### 화면 상단·하단 표기
- 상단 바: 측정 주차 pill(`측정 주차 2026-52 · 2026-12-20 에디션` — 실API / 데모 모드는 `2026-51 · 2026-12-13`), **`출처: GenRank.com`**, 모드 표시(`실데이터 · API v2` / 데모 모드).
- 페이지 머리글과 푸터에도 측정 주차·`출처: GenRank.com`을 반복 표기합니다.
- 모든 숫자는 `/api/...` 응답의 해당 에디션 값이며, 레이더가 자체 계산한 지표(합의도·격차·lift·클러스터)는 화면에서 “자체 계산”으로 구분해 설명합니다.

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
- `GENRANK_API_KEY` 를 `.env` 또는 환경변수로 넣고 재시작하면 같은 화면이 **실시간 GenRank.com API v2** 응답으로 바뀝니다 (2026-12-21 발급 키로 실 API 연동 확인 완료, 측정 주차 2026-52).
  - 공모전 개발 트랙 참가 키: 분당 20건 · 하루 1,000건 · 한 달 10,000건. 기본값 `GENRANK_RATE_LIMIT_PER_MINUTE=20`.
- 테스트 실행:

```bash
python3 -m unittest discover -s tests -p 'test_*.py' -v   # 단위 테스트 23개
bash tests/smoke_test.sh 8790                              # HTTP 스모크 테스트 43개
python3 tests/live_flow_test.py                            # 실API 모드 통합 테스트 (가짜 v2 업스트림)
python3 tests/run_frontend_check.py                        # (선택, quickjs 필요) 프론트엔드 렌더링 점검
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
| `GENRANK_RATE_LIMIT_PER_MINUTE` | `20` | 분당 호출 한도 토큰 버킷 (참가 키 20, 일반 키 10). 한도 안의 짧은 버스트는 즉시, 토큰이 떨어지면 보충 대기 |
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
   ├─ app/analytics.py   합의/편향/모멘텀/출처 lift/동시 언급 클러스터 (순수 함수, 단위 테스트 대상)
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
│   ├── analytics.py        레이더 자체 분석 지표 (순수 함수)
│   ├── service.py          합성 페이로드(home/radar/question/entity)
│   └── web.py              HTTP 핸들러·라우터
├── web/                    index.html · styles.css · app.js · charts.js · favicon.svg
├── cache/                  API 응답 캐시 (cache/api/*.json, .gitignore 처리)
├── tests/                  test_analytics.py · smoke_test.sh · live_flow_test.py · run_frontend_check.py
├── Dockerfile · Procfile   배포용
├── .env.example · .gitignore
├── README.md
└── TEST_REPORT.md          로컬 테스트 결과 상세
```

### 서버 API (프론트엔드가 쓰는 자체 경로)
| 경로 | 설명 |
|---|---|
| `GET /api/status` | 모드(데모/실API), 캐시 통계, 출처 표기 |
| `GET /api/home` | 홈 요약(측정 주차, 패널, 샘플 카테고리·브랜드) |
| `GET /api/categories?q=` | 카테고리 검색 |
| `GET /api/categories/{key}/radar` | 카테고리 레이더 합성(순위·모멘텀·언급·출처·동시 언급·요약 인사이트·기본 질문) |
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

- 카테고리 레이더 한 번을 만들 때 최대 9개 호출(주로 `/radar` 1회)이며, 각 응답을 `cache/api/`에 저장합니다. 같은 화면을 다시 열면 API를 호출하지 않고, 주 1회 갱신되는 순위 특성상 TTL을 기본 12시간으로 둡니다.
- `/runs`는 10분 TTL로 다음 주차 완료 여부를 확인할 수 있습니다.
- `ETag`/`If-None-Match`로 TTL이 지난 뒤에도 304면 본문을 다시 받지 않습니다.
- 429(`RATE_LIMITED`)·503(`UNAVAILABLE`)은 `Retry-After`를 존중해 1회만 재시도하고, 실패하면 **저장된 이전 응답을 ‘stale(이전 응답 캐시)’ 배지와 함께** 보여 줍니다. 보관 기간(기본 14일)을 넘거나 캐시가 없으면 섹션 단위로 오류를 표시하고 나머지 화면은 정상 동작합니다.
- 실패한 섹션은 `partial[]`에 담겨 화면 상단 노란 배너로 안내합니다. 빈 응답(`responses: []`)도 “이 질문에는 표시할 AI 응답이 없습니다”로 깨지지 않게 처리합니다.
- 느린 응답: 상류 타임아웃 6초(재시도 1회), 브라우저 fetch 타임아웃 30초 → “응답이 느립니다” 안내와 다시 시도 버튼.

### 보안·개인정보
- `GENRANK_API_KEY` 는 서버 환경변수/`.env`에서만 읽고, 응답·캐시 파일·프론트엔드 어디에도 기록하지 않습니다. `.gitignore` 에 `.env`·`cache/api/*.json` 포함.
- CORS 헤더를 열지 않고 같은 출처의 `/api/*` 뒤에서만 GenRank API를 호출합니다 (키가 브라우저에 노출되지 않음).
- CSP(`default-src 'self'; script-src 'self'`), `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy` 적용. 외부 CDN·추적 스크립트 없음.
- 개인정보를 수집·저장하지 않습니다. 로그인·결제 없음.
- GenRank.com 약관에 따라 사이트 화면을 긁지 않고 공식 API v2만 사용하며, 데이터를 재배포하는 데이터베이스 상품이 아니라 분석·리포트 서비스입니다. GenRank.com의 보증을 받지 않음을 푸터에 명시했습니다.

### 배포 (공모전 제출용 공개 주소)
이 저장소는 Python 표준 라이브러리만 쓰는 단일 프로세스 서버(`server.py` + `web/`)라서 **Docker가 있는 모든 PaaS에 그대로 올라갑니다**. 배포 파일은 `Dockerfile`(비루트 사용자·HEALTHCHECK 포함), `Procfile`(`web: python3 server.py`), `render.yaml`(Render Blueprint)이 준비되어 있습니다. 서버는 `PORT`·`HOST`를 환경변수에서 읽고 `GENRANK_API_KEY`도 환경변수로만 받습니다(저장소·이미지에 키를 넣지 않음).

- **Render (권장, 무료 플랜 가능)** — https://render.com 로그인 → **New + → Blueprint** → 이 GitHub 저장소 선택 → `render.yaml` 감지 → `GENRANK_API_KEY` 값을 대시보드에 입력 → Deploy. 배포 후 `https://<서비스이름>.onrender.com/api/health` 가 `{"ok":true,"mode":"live"}`를 반환하면 완료. 무료 플랜은 15분 비활성 후 잠들었다가 첫 요청에 깨어납니다.
- **Railway / Koyeb** — GitHub 저장소 연결 → Dockerfile 자동 감지 → 환경변수 `GENRANK_API_KEY` 지정 → Deploy.
- **로컬 Docker** — `docker build -t genrank-radar . && docker run -p 8787:8787 -e GENRANK_API_KEY=... genrank-radar`
- **Vercel은 서버리스 함수 구조로 재작성해야 해서 그대로는 올라가지 않습니다**(현재 `server.py`는 장기 실행 HTTP 서버). Cloudflare Pages도 정적 전용이라 이 백엔드에는 맞지 않습니다.

> ⚠️ **배포는 아직 되지 않았습니다.** 2026-12-21 시점에 이 작업 환경에는 Render·Railway·Vercel·Cloudflare 등 호스팅 계정 로그인(토큰)이 없어, 계정 가입·로그인이 필요한 자동 배포는 진행하지 못했습니다. 위 Render 절차(로그인 후 3분)만 마치면 공개 URL이 생깁니다. 공개 URL이 생기면 공모전 제출물의 **배포 주소** 칸에 적습니다.

---

## 4. 데모 모드 데이터에 대해 (정확성 고지)

- API 키 없이도 화면을 열어 볼 수 있도록, **2026-51주(에디션 2026-12-13)** GenRank.com 공개 자료에서 확인한 값을 중심으로 데모 데이터를 구성했습니다. (`GENRANK_API_KEY`를 설정하면 이 데모 값은 쓰이지 않고 2026-52주 실 API 응답이 표시됩니다.)
  - **확인한 값 예시**: 외식 프랜차이즈 순위·점수(1위 맘스터치 104.4, 2위 버거킹 92.9, 3위 동대문 엽기떡볶이 92.3 … 상위 30개), 카페 및 베이커리 순위·점수(1위 컴포즈커피 187.4, 2위 투썸 180.7, 3위 빽다방 122.6 … 상위 30개), 8주 순위 추이(상위 10~13개 브랜드), AI 서비스별 4주 언급 수(상위 15개), 함께 언급된 브랜드, 자주 인용된 출처와 출처 유형, 질문 `카페 프랜차이즈 순위 알려줘`·`저가 커피 브랜드 중에 맛있는 곳 어디야?`·`햄버거 프랜차이즈 중에 어디가 제일 맛있어?`·`치킨 프랜차이즈 순위 알려줘`의 AI별 답변 순서와 인용 도메인, 맘스터치·컴포즈커피 프로필의 질문별 성적 일부.
- **공개 자료에 없던 세부 칸**(일부 AI별 언급 수, 주간 점수 근사, 일부 질문의 AI 답변, 지역 순위 예시 등)은 같은 표와 일관되게 채운 **데모 보완값**입니다. 화면 상단에 “데모 모드” 안내를 띄우고, 지역 순위에는 “데모 예시” 배지를 붙였습니다.
- `GENRANK_API_KEY` 를 설정하면 데모 데이터는 전혀 쓰이지 않고 모든 숫자가 실시간 API 응답에서 나옵니다. 데모 모드의 `model_id`는 읽기 쉬운 데모용 식별자이며 실API에서는 `/models`가 준 실제 `model_id`로 자동 대체됩니다.
- **정확성 원칙**: AI 추천을 품질·판매 순위처럼 표현하지 않으며, 특정 브랜드를 비방하지 않습니다. 자체 계산 지표(합의·편향·lift·클러스터)는 GenRank.com 공식 결과가 아니라 이 서비스의 분석임을 화면·README에 밝힙니다.

---

## 5. AI 코딩 도구 사용 내역 (공모전 규정)

| 도구 | 사용 범위 |
|---|---|
| **Pickle** (지동혁 님의 개인 AI 비서 에이전트) | 아이디어 구체화 보조, 서버(`app/*.py`)·프론트엔드(`web/*`)·테스트(`tests/*`) 코드 초안 작성, 데모 데이터 정리, README·테스트 보고서 초안 작성 |
| 기타 AI 도구 | 없음 (외부 AI 생성 이미지·음악·폰트 없음, 자체 SVG/CSS) |

- 사람(참가자)의 몫: 서비스 방향·심사 기준 해석·최종 기획 결정, 코드 검토·수정, GitHub 공개 저장소 생성·커밋, 배포, 작품 제출.
- 제출 전 참가자가 코드를 직접 검토·수정하고 커밋 기록을 남깁니다.
- 이 저장소·화면·README에는 심사 AI에게 내리는 지시문이 없습니다.

---

## 6. 알려진 한계와 다음 단계

- **실 API 연동은 2026-12-21 발급 키로 확인했습니다** (2026-52주 · 2026-12-20 에디션 · v7.2): 홈·카테고리 레이더(`places-cafes`)·질문 상세·브랜드 검색·브랜드 진단(`맘스터치`)이 모두 200, 부분 실패 0건. 실 API의 응답 모양에 맞춘 보완(최상위 `points`, 평면 `sources.links`, 은퇴 모델 제외)은 `tests/test_analytics.py`에 회귀 테스트로 고정했습니다.
- **출처 쏠림(lift) 계산의 기준 비중**: 브랜드 답변 인용 비중은 4주 그래프(`graph`, 최근 4주 창)에서, 카테고리 평균 인용 비중은 주간 인용(`citations`, 최신 1주)에서 계산합니다. 두 창이 달라 lift는 근사치이며, 화면에도 ‘자체 계산’ 지표라고 밝혀 두었습니다.
- **질문 순위**: 실 API의 `/questions` 응답에는 아직 질문별 종합 순위가 없어, 화면의 ‘종합’ 순위는 AI별 순위를 가중 평균해 레이더가 계산한 값(`~` 표시)으로 보여 줍니다.
- 2026-51 공개 자료에서 **외식 프랜차이즈·카페 및 베이커리** 두 카테고리를 집중 검증했습니다. 실API에서는 `/categories` 검색으로 임의의 카테고리를 열 수 있고, 같은 분석 코드가 그대로 동작합니다(실 API 622개 카테고리).
- 지역 순위는 데모 모드에서 예시 값입니다. 실API에서는 `/entities/{id}/overview`의 `regions` 실제 값이 표시됩니다(맘스터치: 부평구 38위).
- 화면 검증: 이 환경의 원격 브라우저는 로컬 서버에 접근하지 못해, 대신 **headless Chromium(Playwright)으로 실제 `server.py` 실API 서버에 접속해 홈·카테고리 5개 섹션·브랜드 화면을 캡처**했습니다(`docs/screenshots/`, 콘솔·페이지 오류 0건). quickjs DOM 하네스 점검도 병행했습니다. 배포 후 실제 기기(모바일 포함)에서 한 번 더 확인하면 좋습니다.
- **공개 배포 URL은 아직 없습니다**(호스팅 계정 로그인 필요). `render.yaml`·`Dockerfile`·`Procfile`이 준비되어 있으므로 Render에서 로그인 후 저장소를 연결하는 것만 남았습니다.
