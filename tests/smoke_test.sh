#!/usr/bin/env bash
# 로컬 HTTP 스모크 테스트 — 서버를 띄우고 실제 curl 요청으로 응답을 확인한다.
# 사용법: bash tests/smoke_test.sh [PORT]
set -u

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PORT="${1:-8790}"
BASE="http://127.0.0.1:${PORT}"
LOG="$(mktemp)"
BODY="/tmp/genrank_smoke_body.$$"
PASS=0
FAIL=0

cd "$ROOT" || exit 1
GENRANK_API_KEY="" PORT="$PORT" HOST="127.0.0.1" python3 server.py >"$LOG" 2>&1 &
SRV=$!
trap 'kill $SRV 2>/dev/null; wait $SRV 2>/dev/null; rm -f "$LOG" "$BODY"' EXIT

for i in $(seq 1 40); do
  if curl -s -o /dev/null -m 2 "$BASE/api/health"; then break; fi
  sleep 0.2
done

check() { # check <이름> <기대 코드> <curl 인자...>
  local name="$1"; local expect="$2"; shift 2
  local code
  code=$(curl -s -o "$BODY" -w '%{http_code}' -m 20 "$@")
  if [ "$code" = "$expect" ]; then
    PASS=$((PASS+1)); echo "  ✓ $name ($code)"
  else
    FAIL=$((FAIL+1)); echo "  ✗ $name (expected $expect, got $code) — $(head -c 200 "$BODY")"
  fi
}

assert_json() { # assert_json <이름> <python 식 — d 는 응답 JSON, f 는 BODY 파일 열기 가능>
  local name="$1"; local expr="$2"
  if python3 -c 'import json, sys
d = json.load(open(sys.argv[2], encoding="utf-8"))
assert eval(sys.argv[1]), sys.argv[1]' "$expr" "$BODY" 2>/dev/null
  then PASS=$((PASS+1)); echo "  ✓ $name"
  else FAIL=$((FAIL+1)); echo "  ✗ $name — $(head -c 300 "$BODY")"; fi
}

echo "== GenRank 레이더 스모크 테스트 ($BASE) =="

check "GET /api/health" 200 "$BASE/api/health"
assert_json "health ok=true, mode=demo" "d['ok'] is True and d['mode']=='demo'"

check "GET /api/status" 200 "$BASE/api/status"
assert_json "status: 키 값 노출 없음 + 출처 표기" "'grk_' not in json.dumps(d) and d['attribution']=='출처: GenRank.com'"

check "GET /api/home" 200 "$BASE/api/home"
assert_json "home: 샘플 카테고리 2개 + 측정 주차 2026-51" "len(d['samples']['categories'])==2 and d['week']['week_label']=='2026-51' and d['attribution']=='출처: GenRank.com'"
assert_json "home: 주간 변화 하이라이트 TOP 3 포함" "len(d['highlights']['items'])==3 and d['highlights']['week']['week_label']=='2026-51' and all(i['reasons'] for i in d['highlights']['items'])"

check "GET /api/highlights" 200 "$BASE/api/highlights"
assert_json "highlights: TOP 3 + 직전 주차 + 출처" "len(d['items'])==3 and d['week']['previous_week_label']=='2026-50' and len(d['consensus_shifts'])==2 and d['attribution']=='출처: GenRank.com'"
assert_json "highlights: 변화 점수 내림차순" "d['items'][0]['change_score'] >= d['items'][1]['change_score'] >= d['items'][2]['change_score']"

check "GET /api/categories?q=카페" 200 --get --data-urlencode "q=카페" "$BASE/api/categories"
assert_json "카테고리 검색 결과에 places-cafes" "d['total']>=1 and any(c['key']=='places-cafes' for c in d['categories'])"

check "GET /api/categories/places-cafes/radar" 200 "$BASE/api/categories/places-cafes/radar"
assert_json "radar: 핵심 분석 섹션 모두 존재" "all(k in d for k in ['momentum','mentions','source_trace','comentions','focus_question','insights']) and d['category']['key']=='places-cafes'"
assert_json "radar: 합의 엇갈림(컴포즈커피 3곳)" "d['focus_question']['consensus']['verdict']=='엇갈림' and d['focus_question']['consensus']['agree_count']==3 and d['focus_question']['consensus']['consensus_pick']['name']=='컴포즈커피'"
assert_json "radar: 4주 모멘텀 상승(메가엠지씨커피 +17)" "any(r['name']=='메가엠지씨커피' and r['delta']==17 for r in d['momentum']['risers'])"
assert_json "radar: 출처 역추적 lift·동시 언급 노드 존재" "len(d['source_trace']['domains'])>0 and len(d['source_trace']['brands'])>0 and len(d['comentions']['nodes'])>0 and len(d['comentions']['edges'])>0"
assert_json "radar: 측정 주차 + 출처 표기" "d['edition']['week_label']=='2026-51' and d['attribution']=='출처: GenRank.com'"
assert_json "radar: 실행 플레이북 3처방·FAQ·마크다운" "d['playbook']['available'] and len(d['playbook']['prescriptions'])==3 and len(d['playbook']['snippets'])>=4 and '# GenRank 실행 플레이북' in d['playbook']['markdown'] and '출처: GenRank.com' in d['playbook']['markdown']"

check "GET /api/categories/places-cafes/playbook" 200 "$BASE/api/categories/places-cafes/playbook"
assert_json "playbook: 기본 브랜드 컴포즈커피 + 처방 3종" "d['brand']['name']=='컴포즈커피' and [p['kind'] for p in d['prescriptions']]==['weak_ai','source_gap','consensus'] and d['attribution']=='출처: GenRank.com'"

check "GET playbook?brand=이디야" 200 --get --data-urlencode "brand=이디야" "$BASE/api/categories/places-cafes/playbook"
assert_json "playbook: 브랜드 전환(이디야) + 마크다운" "d['brand']['name']=='이디야' and '이디야' in d['markdown'] and len(d['prescriptions'])==3"

check "GET playbook 없는 브랜드 → 404" 404 --get --data-urlencode "brand=no-such-brand" "$BASE/api/categories/places-cafes/playbook"
assert_json "playbook 404 형식" "d['ok'] is False and d['error']['code']=='NOT_FOUND'"

check "GET /api/categories/places-cafes/versus" 200 "$BASE/api/categories/places-cafes/versus"
assert_json "versus: 기본 브랜드 vs 경쟁 + 우선순위 모델·유형 + 체크리스트 5" "d['available'] and d['brand']['name']=='컴포즈커피' and d['rival']['name']=='투썸' and d['priority_model'] and d['priority_type'] and len(d['checklist'])==5 and d['attribution']=='출처: GenRank.com'"
assert_json "versus: 체크리스트 id·근거·실행·지표 완비" "all(c['id'] and c['title'] and c['evidence'] and c['action'] and c['metric'] for c in d['checklist'])"

check "GET versus?brand=이디야&rival=컴포즈커피" 200 --get --data-urlencode "brand=이디야" --data-urlencode "rival=컴포즈커피" "$BASE/api/categories/places-cafes/versus"
assert_json "versus: 브랜드 쌍 전환(이디야 vs 컴포즈커피) + 마크다운" "d['brand']['name']=='이디야' and d['rival']['name']=='컴포즈커피' and d['priority_model']['name'] and '출처: GenRank.com' in d['markdown'] and len(d['snippets'])>=4"

check "GET versus 같은 브랜드 → 404" 404 --get --data-urlencode "brand=이디야" --data-urlencode "rival=이디야" "$BASE/api/categories/places-cafes/versus"
assert_json "versus 404 형식" "d['ok'] is False and d['error']['code']=='NOT_FOUND'"

check "GET /api/categories/places-cafes/verify" 200 "$BASE/api/categories/places-cafes/verify"
assert_json "verify: summary 전체 일치 + 5개 그룹" "d['summary']['total']>=25 and d['summary']['all_match'] is True and all(g in d['summary']['groups'] for g in ['edition','score','mention_rate','lift','consensus'])"
assert_json "verify: 화면·원문 필드(edition, score, mention_rate, lift) 포함" "any('week_start' in c['raw_field'] for c in d['checks']) and any(c['group']=='score' for c in d['checks']) and any('mentions/trials' in c['raw_field'] for c in d['checks']) and any(c['group']=='lift' for c in d['checks'])"

check "GET verify?brand=이디야&rival=컴포즈커피" 200 --get --data-urlencode "brand=이디야" --data-urlencode "rival=컴포즈커피" "$BASE/api/categories/places-cafes/verify"
assert_json "verify: 브랜드 쌍 지정 시 30개 이상 + 전체 일치" "d['brand']['name']=='이디야' and d['rival']['name']=='컴포즈커피' and d['summary']['total']>=30 and d['summary']['all_match'] is True"

check "GET /api/categories/services-restaurant-brands/radar" 200 "$BASE/api/categories/services-restaurant-brands/radar"
assert_json "외식: 만장일치 버거킹 + fchamall 출처 쏠림" "d['focus_question']['consensus']['consensus_pick']['name']=='버거킹' and any(l['domain']=='fchamall.com' for l in d['source_trace']['top_lifts'])"

check "GET question cafes-best-general" 200 "$BASE/api/categories/places-cafes/question/cafes-best-general"
assert_json "질문: 만장일치 메가엠지씨커피 + 질문 인용 출처" "d['consensus']['verdict']=='만장일치' and d['consensus']['agree_count']==6 and len(d['question_sources'])>0"

check "GET /api/categories/no-such-category/radar → 404" 404 "$BASE/api/categories/no-such-category/radar"
assert_json "404 JSON 오류 형식" "d['ok'] is False and d['error']['code']=='NOT_FOUND'"

check "GET /api/entities/search (검색어 없음) → 400" 400 "$BASE/api/entities/search"
assert_json "400 오류 형식" "d['ok'] is False and d['error']['code']=='VALIDATION_ERROR'"

check "GET /api/entities/search?q=맘스터치" 200 --get --data-urlencode "q=맘스터치" "$BASE/api/entities/search"
assert_json "브랜드 검색 첫 결과 맘스터치" "len(d['entities'])>0 and d['entities'][0]['name']=='맘스터치'"

check "GET /api/entities/moms-touch/radar" 200 "$BASE/api/entities/moms-touch/radar"
assert_json "브랜드 진단: 편차·출처·경쟁·지역·추이" "d['entity']['name']=='맘스터치' and len(d['bias']['questions'])>0 and len(d['sources'])>0 and len(d['co_mentions'])>0 and len(d['regions'])>0 and len(d['trend'])>0"

check "GET /api/entities/no-such-brand/radar → 404" 404 "$BASE/api/entities/no-such-brand/radar"
assert_json "브랜드 404 오류" "d['ok'] is False and d['error']['status']==404"

check "POST /api/home → 405" 405 -X POST "$BASE/api/home"
assert_json "405 JSON 오류" "d['ok'] is False and d['error']['code']=='METHOD_NOT_ALLOWED'"

check "GET /api/unknown/path → 404" 404 "$BASE/api/unknown/path"

check "GET / (index.html)" 200 "$BASE/"
if grep -q "출처: GenRank.com" "$BODY" && grep -q 'src="/app.js"' "$BODY" && grep -q 'name="viewport" content="width=device-width, initial-scale=1.0' "$BODY" \
   && grep -q '@media (max-width: 680px)' "$BODY" && grep -q '경쟁사 대비 AI 추천 격차를 1:1로 분석' "$BODY" && grep -q 'GenRank 경쟁사 AI 공략 워크벤치' "$BODY"; then
  PASS=$((PASS+1)); echo "  ✓ index.html(v4): 출처 표기 + viewport(initial-scale=1.0) + 인라인 @media(max-width:680px) + 정적 서비스 한 줄 설명 + 작품명"
else FAIL=$((FAIL+1)); echo "  ✗ index.html 내용 확인 실패"; fi

check "GET /app.js" 200 "$BASE/app.js"
# assert_json 은 JSON 응답용이라 JS 파일은 직접 검사한다
python3 -c 'import sys; s=open(sys.argv[1],encoding="utf-8").read(); assert "grk_" not in s and "Bearer " not in s' "$BODY" 2>/dev/null && { PASS=$((PASS+1)); echo "  ✓ app.js: 키·인증 문자열 없음"; } || { FAIL=$((FAIL+1)); echo "  ✗ app.js 키 문자열 검사 실패"; }

check "GET /charts.js" 200 "$BASE/charts.js"
check "GET /styles.css" 200 "$BASE/styles.css"
check "GET /favicon.svg" 200 "$BASE/favicon.svg"
check "SPA 알 수 없는 화면 경로 → index.html" 200 "$BASE/some-page"

echo "  · 보안 헤더 확인"
HDRS=$(curl -s -D - -o /dev/null -m 10 "$BASE/")
for h in "X-Content-Type-Options: nosniff" "Content-Security-Policy:" "Referrer-Policy:"; do
  if echo "$HDRS" | grep -qi "$h"; then PASS=$((PASS+1)); echo "  ✓ 헤더 $h"; else FAIL=$((FAIL+1)); echo "  ✗ 헤더 누락: $h"; fi
done

echo "  · gzip 응답 확인"
GZIP=$(curl -s -H "Accept-Encoding: gzip" -D - -o /dev/null -m 10 "$BASE/api/home" | grep -i "content-encoding: gzip" | head -1)
if [ -n "$GZIP" ]; then PASS=$((PASS+1)); echo "  ✓ gzip 압축 응답"; else FAIL=$((FAIL+1)); echo "  ✗ gzip 응답 없음"; fi

echo "  · 응답 시간 확인"
for path in "/api/home" "/api/categories/places-cafes/radar" "/api/entities/moms-touch/radar"; do
  t=$(curl -s -o /dev/null -m 20 -w '%{time_total}s' "$BASE$path")
  echo "    $path → $t"
done

echo
echo "결과: PASS=$PASS FAIL=$FAIL"
[ "$FAIL" -eq 0 ]
