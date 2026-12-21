#!/usr/bin/env python3
"""화면 표시 수치가 API 응답 수치와 일치하는지 자동 검증한다 (Playwright + urllib).

- /api/home · /api/highlights · /api/categories/{key}/radar · /api/categories/{key}/playbook
  · /api/entities/{id}/radar 응답의 숫자를 실제 렌더링된 DOM 텍스트와 대조한다.
- 실행 플레이북의 마크다운 복사·다운로드 내용이 API의 markdown 과 글자 하나까지 같은지 확인한다.
- 데스크톱(1440×900)과 모바일(390×844) 화면에서 핵심 수치를 확인한다.

실행:
    python3 tests/verify_display_matches_api.py --base https://genrank-ai-bias-radar.onrender.com --expect-week 2026-52
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEPS = "/workspace/tmp/chromedeps/usr/lib/x86_64-linux-gnu"
if os.path.isdir(DEPS) and DEPS not in os.environ.get("LD_LIBRARY_PATH", ""):
    os.environ["LD_LIBRARY_PATH"] = DEPS + (":" + os.environ["LD_LIBRARY_PATH"] if os.environ.get("LD_LIBRARY_PATH") else "")
if os.path.isdir("/workspace/tmp"):
    os.environ.setdefault("TMPDIR", "/workspace/tmp")

from playwright.sync_api import sync_playwright  # noqa: E402


def api_get(base: str, path: str):
    url = base.rstrip("/") + path
    try:
        with urllib.request.urlopen(url, timeout=120) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", "replace")
        try:
            return exc.code, json.loads(body)
        except ValueError:
            return exc.code, {"raw": body}


def norm(s: str) -> str:
    """inner_text 의 줄바꿈·탭·중복 공백을 한 칸으로 맞춰 비교한다."""
    return re.sub(r"\s+", " ", s or "").strip()


def fmt_num(v) -> str:
    """JS num(v, 1) 과 같은 표기: 최대 소수 1자리, 천 단위 쉼표, 정수면 소수 없음."""
    if v is None:
        return "—"
    n = round(float(v), 1)
    if n == int(n):
        return f"{int(n):,}"
    return f"{n:,.1f}"


def pct(v, digits: int = 0) -> str:
    if v is None:
        return "—"
    return f"{float(v) * 100:.{digits}f}%"


class Checker:
    def __init__(self):
        self.items: list[dict] = []

    def expect(self, name: str, expected, actual_ok: bool, actual: str = ""):
        ok = bool(actual_ok)
        self.items.append({"check": name, "expected": str(expected), "actual": actual or ("일치" if ok else "불일치"), "ok": ok})
        print(("  ✓ " if ok else "  ✗ ") + name + " — " + (actual or ("일치" if ok else "불일치")))
        return ok

    def text_has(self, name: str, haystack: str, needle: str):
        ok = norm(needle) in norm(haystack)
        return self.expect(name, f"화면에 '{needle[:60]}' 표시", ok, f"'{needle[:60]}' " + ("표시됨" if ok else "없음"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8814")
    ap.add_argument("--expect-week", default="", help="예: 2026-52 — 실API 측정 주차 확인")
    ap.add_argument("--report", default=str(ROOT / "screenshots" / "display_match_report.json"))
    args = ap.parse_args()
    base = args.base.rstrip("/")
    ck = Checker()

    # ------------------------------------------------------------ API 응답 (기준값)
    st_home, home = api_get(base, "/api/home")
    st_cafe, cafe = api_get(base, "/api/categories/places-cafes/radar")
    st_rest, rest = api_get(base, "/api/categories/services-restaurant-brands/radar")
    st_hl, highlights = api_get(base, "/api/highlights")
    st_pb_ediya, pb_ediya = api_get(base, "/api/categories/places-cafes/playbook?brand=" + urllib.parse.quote("이디야"))
    st_pb_404, pb_404 = api_get(base, "/api/categories/places-cafes/playbook?brand=no-such-brand")
    q_brand, q_rival = urllib.parse.quote("이디야"), urllib.parse.quote("컴포즈커피")
    st_vs, versus = api_get(base, f"/api/categories/places-cafes/versus?brand={q_brand}&rival={q_rival}")
    st_vf, verify = api_get(base, f"/api/categories/places-cafes/verify?brand={q_brand}&rival={q_rival}")
    st_es, es = api_get(base, "/api/entities/search?q=" + urllib.parse.quote("맘스터치"))
    entity_id = es["entities"][0]["id"]
    st_ent, ent = api_get(base, f"/api/entities/{urllib.parse.quote(entity_id)}/radar")

    meta = {"base": base, "checked_at": time.strftime("%Y-%m-%d %H:%M:%S"), "mode": home.get("mode"),
            "week_label": home.get("week", {}).get("week_label"), "week_start": home.get("week", {}).get("week_start"),
            "methodology_version": cafe.get("edition", {}).get("methodology_version")}
    print(f"== 화면 수치 ↔ API 응답 일치 검증 ({meta['checked_at']}) ==")
    print(f"base={base} mode={meta['mode']} week={meta['week_label']} ({meta['week_start']})")
    ck.expect("API /api/home 200", 200, st_home == 200, str(st_home))
    ck.expect("API /api/home 모드 live", "live", home.get("mode") == "live", str(home.get("mode")))
    if args.expect_week:
        ck.expect(f"측정 주차 = {args.expect_week}", args.expect_week, home.get("week", {}).get("week_label") == args.expect_week,
                  str(home.get("week", {}).get("week_label")))
    ck.expect("API attribution = 출처: GenRank.com", "출처: GenRank.com", home.get("attribution") == "출처: GenRank.com", str(home.get("attribution")))

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        ctx = browser.new_context(viewport={"width": 1440, "height": 900},
                                  permissions=["clipboard-read", "clipboard-write"])
        page = ctx.new_page()
        errors: list[str] = []
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))

        # ------------------------------------------------------------ 홈
        page.goto(base + "/", wait_until="networkidle", timeout=120000)
        page.wait_for_selector("#wb-checklist .sim-item", timeout=90000)
        page.wait_for_timeout(400)
        # v4: 홈 첫 화면은 1:1 공략 워크벤치, 근거 데이터(순위·하이라이트)는 접이식 details 안에 있다 → 펼쳐서 대조
        page.locator("#evidence-details > summary").click()
        page.wait_for_selector("#home-highlights .hl-card", state="visible", timeout=90000)
        page.wait_for_timeout(400)
        dom = page.locator("body").inner_text()
        wk = home["week"]
        ck.text_has("홈: 상단 주간 pill", dom, f"측정 주차 {wk['week_label']} · {wk['week_start']} 에디션")
        ck.text_has("홈: 측정 주차 통계 카드", dom, wk["week_label"])
        ck.text_has("홈: 측정 AI 수", dom, f"{home['size']['models']}곳")
        if home["size"].get("categories_total"):
            ck.text_has("홈: 카테고리 수", dom, f"{home['size']['categories_total']:,}개")
        for s in home["samples"]["categories"]:
            leader = s["leaders"][0]
            ck.text_has(f"홈: 샘플 '{s['name_ko']}' 1위 이름", dom, leader["name"])
            ck.text_has(f"홈: 샘플 '{s['name_ko']}' 1위 점수", dom, fmt_num(leader["score"]) + "점")
        hl = home["highlights"]
        for item in hl["items"]:
            ck.text_has(f"홈: 하이라이트 {item['place']}위 '{item['brand']['name']}'", dom, item["brand"]["name"])
            ck.text_has(f"홈: 하이라이트 이유({item['brand']['name']})", dom, item["reasons"][0])
        ck.text_has("홈: 하이라이트 주차 pill", dom, f"{hl['week']['previous_week_label']} → {hl['week']['week_label']}")
        for shift in hl.get("consensus_shifts", []):
            if shift.get("verdict_changed"):
                ck.text_has(f"홈: 합의 변화 '{shift['question_text']}'", dom,
                            f"{shift['prev_verdict']} {pct(shift['prev_share'])}")
                ck.text_has(f"홈: 합의 변화 후 '{shift['question_text']}'", dom,
                            f"{shift['verdict']} {pct(shift['share'])}")
        ck.expect("홈: '출처: GenRank.com' 표기", "표시", "출처: GenRank.com" in dom)
        ck.expect("API /api/highlights = 홈 highlights", "동일",
                  st_hl == 200 and [i["brand"]["name"] for i in highlights["items"]] == [i["brand"]["name"] for i in hl["items"]],
                  f"{[i['brand']['name'] for i in highlights['items']]}")
        ck.expect("홈: 콘솔·페이지 오류 0건", 0, len(errors) == 0, str(errors[:2]))

        # ------------------------------------------------------------ 카테고리 레이더 (카페)
        errors.clear()
        page.goto(base + "/#/category/places-cafes", wait_until="networkidle", timeout=120000)
        page.wait_for_selector("#section-playbook .pb-card", timeout=90000)
        # v4: 5종 진단 표는 접이식 '근거 데이터·API 원문 대조 보기' 안에 있다 → 펼쳐서 대조
        page.locator("#evidence-details > summary").click()
        page.wait_for_selector("#section-consensus", state="visible", timeout=30000)
        page.wait_for_timeout(500)
        dom = page.locator("body").inner_text()
        ed = cafe["edition"]
        ck.expect("API radar cafe 200", 200, st_cafe == 200, str(st_cafe))
        ck.text_has("카테고리: 측정 주차 pill", dom, f"측정 주차 {ed['week_label']} · {ed['week_start']} 에디션")
        ck.text_has("카테고리: 방법론 버전", dom, f"방법론 v{ed['methodology_version']}")
        ck.expect("카테고리: '출처: GenRank.com' 표기", "표시", "출처: GenRank.com" in dom)
        for ins in cafe["insights"]:
            ck.text_has(f"카테고리: 인사이트({ins['label']}) 배지", dom, ins["badge"])
            ck.text_has(f"카테고리: 인사이트({ins['label']}) 제목", dom, ins["title"])
        fq = cafe["focus_question"]["consensus"]
        ck.text_has("카테고리: 합의 판정", dom, fq["verdict"])
        ck.text_has("카테고리: 합의 헤드라인", dom, fq["headline"])
        ck.text_has("카테고리: 가중 합의", dom, f"가중 합의 {pct(fq['agree_weight_share'])}")
        mp = cafe["mentions"]["most_polarized"]
        ck.text_has("카테고리: 가장 갈리는 브랜드", dom, mp["name"])
        ck.text_has("카테고리: 편차 %p", dom, f"편차 {round(mp['gap'] * 100)}%p")
        for lift in cafe["source_trace"]["top_lifts"][:2]:
            ck.text_has(f"카테고리: 출처 쏠림 '{lift['brand']}×{lift['domain']}'", dom, f"{lift['brand']} × {lift['domain']} ×{lift['lift']}")
        if cafe["momentum"]["risers"]:
            r0 = cafe["momentum"]["risers"][0]
            ck.text_has("카테고리: 4주 상승 1위", dom, f"{r0['from']}→{r0['to']} ▲{r0['delta']}")
        for r in cafe["rankings"][:5]:
            ck.text_has(f"카테고리: 순위표 '{r['name']}' 점수", dom, fmt_num(r["score"]))
        # 실행 플레이북
        pb = cafe["playbook"]
        sel_brand = page.locator("#playbook-body .pb-summary strong").inner_text()
        ck.expect("플레이북: 기본 브랜드 = API playbook.brand.name", pb["brand"]["name"], sel_brand == pb["brand"]["name"], sel_brand)
        ck.text_has("플레이북: 브랜드 순위", dom, f"{pb['brand']['rank']}위")
        titles_dom = page.locator("#playbook-body .pb-title").all_inner_texts()
        ck.expect("플레이북: 처방 제목 3개가 API와 동일", "3개 일치",
                  titles_dom == [x["title"] for x in pb["prescriptions"]], f"{len(titles_dom)}개 / API {len(pb['prescriptions'])}개")
        for i, x in enumerate(pb["prescriptions"]):
            ck.text_has(f"플레이북: 처방 {x['rank']} 근거", dom, x["evidence"][0])
        qs_dom = page.locator("#section-playbook .snippet-q").all_inner_texts()
        ck.expect("플레이북: FAQ 문구 수 = API snippets 수", len(pb["snippets"]), len(qs_dom) == len(pb["snippets"]), f"{len(qs_dom)}개")
        ck.text_has("플레이북: FAQ 1 답변", dom, pb["snippets"][0]["answer"])
        md_preview = page.locator("#pb-md-preview").text_content() or ""
        ck.expect("플레이북: 마크다운 미리보기 = API markdown", f"{len(pb['markdown'])}자",
                  md_preview.strip() == pb["markdown"].strip(), f"미리보기 {len(md_preview.strip())}자")
        ck.text_has("플레이북: 결과 문장에 측정 주차", dom, f"GenRank.com {ed['week_label']} 측정 기준")

        # 복사·다운로드 = API markdown 과 정확히 일치
        page.click("#pb-copy-md")
        page.wait_for_timeout(350)
        clip = page.evaluate("() => navigator.clipboard.readText()")
        ck.expect("플레이북: 복사된 마크다운 = API markdown", f"{len(pb['markdown'])}자", clip == pb["markdown"],
                  f"클립보드 {len(clip)}자 / API {len(pb['markdown'])}자, 동일={clip == pb['markdown']}")
        with page.expect_download(timeout=15000) as dl_info:
            page.click("#pb-download-md")
        dl = dl_info.value
        dl_text = Path(dl.path()).read_text(encoding="utf-8") if dl.path() else ""
        ck.expect("플레이북: 다운로드 .md = API markdown", "동일", dl_text == pb["markdown"],
                  f"{dl.suggested_filename} ({len(dl_text)}자)")

        # 브랜드 전환: UI → API(이디야) 대조
        if st_pb_ediya == 200 and pb_ediya.get("available"):
            val = page.evaluate("() => (Array.from(document.querySelectorAll('#playbook-brand option')).find(o => o.textContent.includes('이디야')) || {}).value")
            if val:
                page.select_option("#playbook-brand", val)
                page.wait_for_function("() => (document.querySelector('#playbook-body .pb-summary strong') || {}).textContent === '이디야'", timeout=20000)
                page.wait_for_timeout(200)
                t2 = page.locator("#playbook-body .pb-title").all_inner_texts()
                ck.expect("플레이북: 브랜드 전환(이디야) 제목 = API", "3개 일치",
                          t2 == [x["title"] for x in pb_ediya["prescriptions"]], str(t2[:1]))
                dom2 = page.locator("#playbook-body").inner_text()
                ck.text_has("플레이북(이디야): 출처 쏠림 문장", dom2, pb_ediya["prescriptions"][1]["title"])
                ck.text_has("플레이북(이디야): FAQ 답변", dom2, pb_ediya["snippets"][0]["answer"])

        ck.expect("API playbook 없는 브랜드 → 404 NOT_FOUND", "404 NOT_FOUND",
                  st_pb_404 == 404 and pb_404.get("error", {}).get("code") == "NOT_FOUND",
                  f"{st_pb_404} {pb_404.get('error', {}).get('code')}")

        # ------------------------------------------------------------ v3 1:1 공략 시뮬레이터 (딥링크: 이디야 vs 컴포즈커피)
        ck.expect("API versus 200", 200, st_vs == 200 and versus.get("available") is True, str(st_vs))
        page.goto(base + "/#/category/places-cafes?brand=" + q_brand + "&rival=" + q_rival + "&sim=1", wait_until="networkidle", timeout=120000)
        page.wait_for_selector("#section-simulator .sim-item", timeout=90000)
        page.wait_for_function("() => (document.querySelector('#sim-body .sim-stat.me .sim-stat-value') || {}).textContent === '이디야'", timeout=30000)
        page.wait_for_function("() => (document.querySelector('#sim-body .sim-stat.rival .sim-stat-value') || {}).textContent === '컴포즈커피'", timeout=30000)
        page.wait_for_timeout(400)
        sim_dom = page.locator("#section-simulator").inner_text()
        ck.expect("시뮬레이터: 딥링크 브랜드 쌍 = API brand/rival", "이디야 vs 컴포즈커피",
                  versus["brand"]["name"] == "이디야" and versus["rival"]["name"] == "컴포즈커피" and "이디야" in sim_dom and "컴포즈커피" in sim_dom,
                  f"{versus['brand']['name']} vs {versus['rival']['name']}")
        ck.text_has("시뮬레이터: 내 브랜드 점수", sim_dom, f"{versus['brand']['rank']}위 · {fmt_num(versus['brand']['score'])}점")
        ck.text_has("시뮬레이터: 경쟁 브랜드 점수", sim_dom, f"{versus['rival']['rank']}위 · {fmt_num(versus['rival']['score'])}점")
        pm_api, pt_api = versus["priority_model"], versus["priority_type"]
        prio_dom = page.locator("#sim-prio-model").inner_text()
        ck.expect("시뮬레이터: 우선 보강 AI 모델 = API priority_model", f"{pm_api['name']} {pm_api['gap_pp']:+.1f}%p",
                  pm_api["name"] in prio_dom and f"{pm_api['gap_pp']:+.1f}%p" in prio_dom,
                  prio_dom.split("\n")[1] if "\n" in prio_dom else prio_dom[:60])
        type_dom = page.locator("#sim-prio-type").inner_text()
        ck.expect("시뮬레이터: 우선 보강 출처 유형 = API priority_type", f"{pt_api['label']} {pt_api['gap_pp']:+.1f}%p",
                  pt_api["label"] in type_dom and f"{pt_api['gap_pp']:+.1f}%p" in type_dom,
                  type_dom.split("\n")[1] if "\n" in type_dom else type_dom[:60])
        ck.expect("시뮬레이터: 체크리스트 개수 = API checklist", len(versus["checklist"]), page.locator("#sim-checklist .sim-item").count() == len(versus["checklist"]),
                  f"{page.locator('#sim-checklist .sim-item').count()}개")
        sim_titles = page.locator("#sim-checklist .sim-item-title").all_inner_texts()
        ck.expect("시뮬레이터: 체크리스트 제목 = API checklist 제목", "5개 동일",
                  sim_titles == [c["title"] for c in versus["checklist"]], str(sim_titles[:1]))
        ck.text_has("시뮬레이터: 1순위 체크리스트 근거", sim_dom, versus["checklist"][0]["evidence"][0])
        ck.text_has("시뮬레이터: 1순위 체크리스트 확인 지표", sim_dom, versus["checklist"][0]["metric"])
        ck.expect("시뮬레이터: 맞춤 문구 수 = API snippets", len(versus["snippets"]),
                  page.locator("#sim-body .sim-snippet-copy").count() == len(versus["snippets"]), f"{page.locator('#sim-body .sim-snippet-copy').count()}개")
        ck.text_has("시뮬레이터: 1:1 비교 문구 답변", sim_dom, versus["snippets"][0]["answer"])
        sim_md = page.locator("#sim-md-preview").text_content() or ""
        ck.expect("시뮬레이터: 마크다운 미리보기 = API markdown", f"{len(versus['markdown'])}자",
                  sim_md.strip() == versus["markdown"].strip(), f"미리보기 {len(sim_md.strip())}자")
        page.click("#sim-copy-md")
        page.wait_for_timeout(350)
        sim_clip = page.evaluate("() => navigator.clipboard.readText()")
        ck.expect("시뮬레이터: 복사된 공략 메모 = API markdown", f"{len(versus['markdown'])}자", sim_clip == versus["markdown"],
                  f"클립보드 {len(sim_clip)}자 / API {len(versus['markdown'])}자, 동일={sim_clip == versus['markdown']}")

        # ------------------------------------------------------------ v3 API v2 실데이터 대조 검증 모달
        vf_sum = verify.get("summary") or {}
        ck.expect("API verify 200 · 전체 일치", "all_match=True", st_vf == 200 and vf_sum.get("all_match") is True,
                  f"{st_vf} · {vf_sum.get('matched')}/{vf_sum.get('total')}")
        ck.expect("API verify: 30개 이상 · 5개 그룹(edition·score·mention_rate·lift·consensus)", "5개 그룹",
                  vf_sum.get("total", 0) >= 30 and all(g in (vf_sum.get("groups") or {}) for g in ("edition", "score", "mention_rate", "lift", "consensus")),
                  f"{vf_sum.get('total')}개 · {list((vf_sum.get('groups') or {}).keys())}")
        vf_fields = " ".join(c["raw_field"] for c in verify.get("checks", []))
        ck.expect("API verify: 원문 필드 edition·score·mention_rate·lift 포함", "4종 포함",
                  all(k in vf_fields for k in ("week_start", "score", "mentions/trials", "graph.sources.links")))
        page.click("#cat-verify-btn")
        page.wait_for_selector(".verify-summary", timeout=30000)
        page.wait_for_timeout(400)
        v_sum_dom = page.locator(".verify-summary").inner_text()
        ck.text_has("대조 모달: 일치 수 요약", v_sum_dom, f"{vf_sum.get('total')} / {vf_sum.get('total')} 항목 일치")
        v_rows = page.locator(".verify-table tbody tr").count()
        v_ok = page.locator(".v-match.ok").count()
        v_no = page.locator(".v-match.no").count()
        ck.expect("대조 모달: 행 수 = API checks 수 · 일치 표시 모두 ✓ · 불일치 0", f"{vf_sum.get('total')}행",
                  v_rows == vf_sum.get("total") and v_ok == v_rows and v_no == 0, f"행 {v_rows}, ✓ {v_ok}, ✗ {v_no}")
        ck.expect("대조 모달: 그룹 5개 표시", 5, page.locator(".verify-group").count() == 5, str(page.locator(".verify-group").count()))
        v_body = page.locator("#verify-body").inner_text()
        for grp in ("edition", "score", "mention_rate", "lift", "consensus"):
            ck.expect(f"대조 모달: '{grp}' 그룹 표시", "표시", page.locator(f".verify-group[data-group='{grp}']").count() == 1)
        first_ed = next(c for c in verify["checks"] if c["id"] == "edition-week-start")
        ck.text_has("대조 모달: 에디션 원문 필드(week_start)", v_body, first_ed["raw_field"])
        ck.text_has("대조 모달: 점수 원문 값(score)", v_body, str(next(c for c in verify["checks"] if c["group"] == "score")["raw_value"]))
        ck.text_has("대조 모달: 언급률 원문 수식(mentions/trials)", v_body, "mentions/trials")
        ck.expect("대조 모달: lift 그룹 4항목 이상 · 원문 카운트 재계산 표시", "≥4",
                  (vf_sum.get("groups", {}).get("lift", {}).get("total", 0) >= 4) and "graph.sources.links" in v_body)
        page.click("#verify-close")
        page.wait_for_timeout(200)
        ck.expect("대조 모달: 닫기", "hidden", page.locator("#verify-modal").is_hidden())
        ck.expect("v3 시뮬레이터·대조 모달: 콘솔·페이지 오류 0건", 0, len(errors) == 0, str(errors[:2]))

        # 외식 카테고리도 대조
        page.goto(base + "/#/category/services-restaurant-brands", wait_until="networkidle", timeout=120000)
        page.wait_for_selector("#section-playbook .pb-card", timeout=90000)
        page.locator("#evidence-details > summary").click()
        page.wait_for_selector("#section-consensus", state="visible", timeout=30000)
        page.wait_for_timeout(400)
        dom_r = page.locator("body").inner_text()
        ck.text_has("외식: 합의 헤드라인", dom_r, rest["focus_question"]["consensus"]["headline"])
        ck.text_has("외식: 플레이북 1순위 처방 제목", dom_r, rest["playbook"]["prescriptions"][0]["title"])
        ck.expect("외식: 측정 주차 pill", ed["week_label"], f"측정 주차 {rest['edition']['week_label']} · {rest['edition']['week_start']} 에디션" in dom_r)

        # 브랜드 진단 (맘스터치)
        page.goto(base + "/#/brand/" + urllib.parse.quote(entity_id), wait_until="networkidle", timeout=120000)
        page.wait_for_selector(".profile-head h1", timeout=90000)
        page.wait_for_timeout(400)
        dom_b = page.locator("body").inner_text()
        ck.expect("API entity radar 200", 200, st_ent == 200, str(st_ent))
        ck.text_has("브랜드: 이름", dom_b, ent["entity"]["name"])
        c0 = ent["categories"][0]
        ck.text_has("브랜드: 카테고리 순위", dom_b, f"{c0['total']:,}개 브랜드 중 {c0['rank']}위")
        for ins in ent["insights"][:3]:
            ck.text_has(f"브랜드: 인사이트({ins['label']}) 값", dom_b, ins["value"])
        if ent.get("regions"):
            ck.text_has("브랜드: 지역 순위", dom_b, ent["regions"][0]["name"])
        ck.expect("브랜드: '출처: GenRank.com' 표기", "표시", "출처: GenRank.com" in dom_b)
        ck.expect("카테고리·브랜드: 콘솔·페이지 오류 0건", 0, len(errors) == 0, str(errors[:2]))
        ctx.close()

        # ------------------------------------------------------------ 모바일 390×844 핵심 수치
        mctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        mp = mctx.new_page()
        merrors: list[str] = []
        mp.on("console", lambda m: merrors.append(m.text) if m.type == "error" else None)
        mp.on("pageerror", lambda e: merrors.append(str(e)))
        mp.goto(base + "/", wait_until="networkidle", timeout=120000)
        mp.wait_for_selector("#wb-checklist .sim-item", timeout=90000)
        mp.wait_for_timeout(300)
        mp.locator("#evidence-details > summary").click()
        mp.wait_for_selector("#home-highlights .hl-card", state="visible", timeout=90000)
        mp.wait_for_timeout(300)
        mdom = mp.locator("body").inner_text()
        ck.text_has("모바일 홈: 측정 주차", mdom, wk["week_label"])
        for item in hl["items"]:
            ck.text_has(f"모바일 홈: 하이라이트 '{item['brand']['name']}'", mdom, item["brand"]["name"])
        mp.goto(base + "/#/category/places-cafes", wait_until="networkidle", timeout=120000)
        mp.wait_for_selector("#section-playbook .pb-card", timeout=90000)
        mp.locator("#evidence-details > summary").click()
        mp.wait_for_selector("#section-consensus", state="visible", timeout=30000)
        mp.wait_for_timeout(300)
        mdom = mp.locator("body").inner_text()
        ck.text_has("모바일 카테고리: 합의 판정", mdom, fq["verdict"])
        ck.text_has("모바일 카테고리: 플레이북 1순위 처방", mdom, pb["prescriptions"][0]["title"])
        ck.expect("모바일 카테고리: 플레이북 카드 3개", 3, mp.locator("#section-playbook .pb-card").count() == 3)
        ck.text_has("모바일 카테고리: 시뮬레이터 우선 보강 AI 모델", mdom, versus["priority_model"]["name"])
        ck.expect("모바일 카테고리: 시뮬레이터 체크리스트 5개", len(versus["checklist"]), mp.locator("#sim-checklist .sim-item").count() == len(versus["checklist"]))
        mp.locator("#cat-verify-btn").scroll_into_view_if_needed()
        mp.click("#cat-verify-btn")
        mp.wait_for_selector(".verify-summary", timeout=30000)
        mp.wait_for_timeout(300)
        ck.text_has("모바일 대조 모달: 일치 수 요약", mp.locator(".verify-summary").inner_text(), f"{vf_sum.get('total')} / {vf_sum.get('total')} 항목 일치")
        ck.expect("모바일 대조 모달: 행 수 = API checks 수", vf_sum.get("total"), mp.locator(".verify-table tbody tr").count() == vf_sum.get("total"))
        ck.expect("모바일: 가로 스크롤 없음(대조 모달 열림 상태)", "scrollWidth<=390", mp.evaluate("() => document.documentElement.scrollWidth <= window.innerWidth + 1"))
        mp.click("#verify-close")
        mp.wait_for_timeout(150)
        ck.expect("모바일: 가로 스크롤 없음", "scrollWidth<=390", mp.evaluate("() => document.documentElement.scrollWidth <= window.innerWidth + 1"))
        ck.expect("모바일: 콘솔·페이지 오류 0건", 0, len(merrors) == 0, str(merrors[:2]))
        mctx.close()
        browser.close()

    passed = sum(1 for x in ck.items if x["ok"])
    failed = [x for x in ck.items if not x["ok"]]
    report = {"meta": meta, "passed": passed, "total": len(ck.items), "ok": not failed, "checks": ck.items}
    Path(args.report).parent.mkdir(parents=True, exist_ok=True)
    Path(args.report).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n결과: PASS={passed} FAIL={len(failed)} · report={args.report}")
    if failed:
        print("FAILURES:")
        for x in failed:
            print(" -", x["check"], "| expected:", x["expected"], "| actual:", x["actual"])
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
