#!/usr/bin/env python3
"""2차 개선 검증 — Playwright(headless Chromium)로 데스크톱(1440×900)·모바일(390×844) 실화면을 점검한다.

점검 항목:
1. 데스크톱: 홈(주간 하이라이트) · 카테고리 레이더(실행 플레이북 포함) · 브랜드 진단 — 콘솔·페이지 오류 0
2. 모바일 390×844: 홈 · 카테고리 레이더 · 브랜드 진단
   - 페이지 가로 스크롤 없음 (documentElement.scrollWidth <= innerWidth)
   - 화면 밖으로 넘치는 텍스트/요소 없음 (스크롤 가능한 표 내부 제외)
   - 잘린 버튼/입력 없음
3. 실행 플레이북 동작: 브랜드 전환(API 호출) · 마크다운/텍스트 복사(clipboard) · .md 다운로드
4. 스크린샷 저장 (기본: genrank-contest/dev/screenshots, --docs 로 docs/screenshots 도 갱신)

실행:
    python3 tests/playwright_verify.py --base https://genrank-ai-bias-radar.onrender.com --label live
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# 이 샌드박스의 Playwright Chromium 은 chromedeps(X11·NSS 라이브러리)를 LD_LIBRARY_PATH 로 붙여 실행한다.
DEPS = "/workspace/tmp/chromedeps/usr/lib/x86_64-linux-gnu"
if os.path.isdir(DEPS) and DEPS not in os.environ.get("LD_LIBRARY_PATH", ""):
    os.environ["LD_LIBRARY_PATH"] = DEPS + (":" + os.environ["LD_LIBRARY_PATH"] if os.environ.get("LD_LIBRARY_PATH") else "")
if os.path.isdir("/workspace/tmp"):
    os.environ.setdefault("TMPDIR", "/workspace/tmp")

from playwright.sync_api import sync_playwright  # noqa: E402

OVERFLOW_JS = r"""
() => {
  const vw = window.innerWidth, doc = document.documentElement;
  const out = {vw, scrollWidth: doc.scrollWidth, bodyScrollWidth: document.body.scrollWidth, offenders: [], clipped: []};
  for (const el of document.querySelectorAll('body *')) {
    const r = el.getBoundingClientRect();
    if (r.width === 0 || r.height === 0) continue;
    const cls = (el.className || '').toString();
    if (cls.indexOf('skip-link') >= 0) continue;
    if (r.right > vw + 0.5 || r.left < -0.5) {
      let p = el.parentElement, inScroll = false;
      while (p && p !== document.body) {
        const cs = getComputedStyle(p);
        if ((cs.overflowX === 'auto' || cs.overflowX === 'scroll') && p.scrollWidth > p.clientWidth) { inScroll = true; break; }
        p = p.parentElement;
      }
      if (!inScroll) out.offenders.push({tag: el.tagName, cls: cls.slice(0, 60), left: Math.round(r.left), right: Math.round(r.right), w: Math.round(r.width), text: (el.textContent || '').trim().slice(0, 50)});
    }
  }
  for (const el of document.querySelectorAll('button, a.btn, select, input')) {
    const r = el.getBoundingClientRect();
    if (r.width === 0) continue;
    const text = (el.textContent || el.value || '').trim().slice(0, 30);
    if (r.right > vw + 0.5 || r.left < -0.5) out.clipped.push({tag: el.tagName, text, reason: 'offscreen'});
    else if (el.tagName !== 'SELECT' && el.tagName !== 'INPUT' && el.scrollWidth > el.clientWidth + 2 && getComputedStyle(el).overflow !== 'visible') {
      out.clipped.push({tag: el.tagName, text, reason: 'clipped', sw: el.scrollWidth, cw: el.clientWidth});
    }
  }
  out.offenders = out.offenders.slice(0, 12);
  out.clipped = out.clipped.slice(0, 12);
  return out;
}
"""


def resolve_brand_id(base: str) -> str:
    """브랜드 딥링크는 실API에서 UUID id, 데모에서 slug(맘스터치)를 쓰므로 검색 API로 id를 먼저 얻는다."""
    try:
        url = base + "/api/entities/search?q=" + urllib.parse.quote("맘스터치")
        with urllib.request.urlopen(url, timeout=60) as r:
            d = json.loads(r.read().decode("utf-8"))
        ents = d.get("entities") or []
        if ents and ents[0].get("id"):
            return str(ents[0]["id"])
    except Exception:  # noqa: BLE001
        pass
    return "moms-touch"


def goto(page, url: str) -> None:
    page.goto(url, wait_until="networkidle", timeout=90000)
    page.wait_for_timeout(600)


def wait_category(page) -> None:
    page.wait_for_selector("#section-comentions", timeout=60000)
    page.wait_for_selector("#section-playbook .pb-card", timeout=60000)
    page.wait_for_selector("#section-simulator .sim-item", timeout=60000)
    page.wait_for_timeout(300)


def wait_brand(page) -> None:
    page.wait_for_selector(".profile-head h1", timeout=60000)
    page.wait_for_timeout(300)


def check_view(page, label: str, checks: list, errors: list) -> dict:
    res = page.evaluate(OVERFLOW_JS)
    ok = (res["scrollWidth"] <= res["vw"] + 1) and not res["offenders"] and not res["clipped"]
    checks.append({"check": f"{label}: 가로 스크롤·요소 넘침·버튼 잘림 없음",
                   "expected": "scrollWidth<=innerWidth, offenders=0, clipped=0",
                   "actual": f"scrollWidth={res['scrollWidth']}/vw={res['vw']}, offenders={len(res['offenders'])}, clipped={len(res['clipped'])}",
                   "ok": ok, "detail": {"offenders": res["offenders"], "clipped": res["clipped"]}})
    if errors:
        checks.append({"check": f"{label}: 콘솔·페이지 오류 0건", "expected": "0", "actual": str(errors[:3]), "ok": False})
    else:
        checks.append({"check": f"{label}: 콘솔·페이지 오류 0건", "expected": "0", "actual": "0", "ok": True})
    return res


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8811")
    ap.add_argument("--label", default="demo", help="live | demo — 파일 이름 접두사")
    ap.add_argument("--out", default=str(ROOT / "screenshots"))
    ap.add_argument("--docs", default=str(ROOT / "docs" / "screenshots"))
    ap.add_argument("--report", default="")
    args = ap.parse_args()

    base = args.base.rstrip("/")
    out_dir = Path(args.out)
    docs_dir = Path(args.docs)
    out_dir.mkdir(parents=True, exist_ok=True)
    docs_dir.mkdir(parents=True, exist_ok=True)

    checks: list[dict] = []
    results: dict = {"base": base, "label": args.label, "started": time.strftime("%Y-%m-%d %H:%M:%S"), "checks": checks}
    brand_id = resolve_brand_id(base)
    brand_url = base + "/#/brand/" + urllib.parse.quote(brand_id)
    results["brand_id"] = brand_id

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)

        # ------------------------------------------------------------ desktop 1440×900
        ctx = browser.new_context(viewport={"width": 1440, "height": 900},
                                  permissions=["clipboard-read", "clipboard-write"])
        page = ctx.new_page()
        errors: list[str] = []
        page.on("console", lambda m: errors.append(f"console: {m.text}") if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))

        goto(page, base + "/")
        page.wait_for_selector("#home-highlights .hl-card", timeout=60000)
        check_view(page, "desktop 홈", checks, errors)
        page.screenshot(path=str(out_dir / f"{args.label}_home_top.png"))
        page.screenshot(path=str(out_dir / f"{args.label}_home_full.png"), full_page=True)
        page.locator("#home-highlights").screenshot(path=str(out_dir / f"{args.label}_home_highlights.png"))
        page.screenshot(path=str(docs_dir / "home.png"))
        page.locator("#home-highlights").screenshot(path=str(docs_dir / "home_highlights.png"))
        hl_cards = page.locator("#home-highlights .hl-card").count()
        checks.append({"check": "홈: 주간 변화 하이라이트 카드 3개", "expected": "3", "actual": str(hl_cards), "ok": hl_cards == 3})
        # v3 히어로: 마케터 페르소나 배지 · 주간 갱신 배지 · 주간 체크 카드 · 대결 카드
        persona = page.locator(".hero-badge-persona").inner_text()
        checks.append({"check": "v3 홈 히어로: 대상 사용자(카페·외식·생활 브랜드 마케터) 배지", "expected": "카페·외식·생활 브랜드 마케터를 위한 포함",
                       "actual": persona, "ok": "카페·외식·생활 브랜드 마케터를 위한" in persona})
        weekly_badge = page.locator(".hero-badge-weekly").inner_text()
        checks.append({"check": "v3 홈 히어로: 매주 월요일 자동 갱신 이유 배지", "expected": "매주 월요일 새 에디션 자동 갱신 포함",
                       "actual": weekly_badge, "ok": "매주 월요일" in weekly_badge and "자동 갱신" in weekly_badge})
        hw_items = page.locator("#hero-weekly-card .hw-item").count()
        hw_progress = page.locator("#hero-weekly-card .hw-title").all_inner_texts()
        checks.append({"check": "v3 홈: 주간 체크 카드 3단계", "expected": "3", "actual": f"{hw_items}개 · {hw_progress[:1]}",
                       "ok": hw_items == 3 and len(hw_progress) == 3 and any("확인" in t or "점검" in t for t in hw_progress)})
        matchups = page.locator(".matchup-card").count()
        checks.append({"check": "v3 홈: 1:1 공략 시뮬레이터 브랜드 쌍 카드", "expected": "4", "actual": str(matchups), "ok": matchups == 4})
        page.locator(".hero").screenshot(path=str(out_dir / f"{args.label}_home_hero.png"))
        page.locator(".hero").screenshot(path=str(docs_dir / "home_hero.png"))
        page.locator("#home-simulator").screenshot(path=str(docs_dir / "home_simulator.png"))
        page.locator("#home-simulator").screenshot(path=str(out_dir / f"{args.label}_home_simulator.png"))

        errors.clear()
        goto(page, base + "/#/category/places-cafes")
        wait_category(page)
        check_view(page, "desktop 카테고리 레이더", checks, errors)
        order_ok = page.evaluate("() => { const s = document.getElementById('section-simulator'); const p = document.getElementById('section-playbook'); const c = document.getElementById('section-consensus'); return !!(s && p && c) && !!(s.compareDocumentPosition(p) & Node.DOCUMENT_POSITION_FOLLOWING) && !!(p.compareDocumentPosition(c) & Node.DOCUMENT_POSITION_FOLLOWING); }")
        checks.append({"check": "v3 카테고리: 1:1 시뮬레이터 → 실행 플레이북 → 진단 대시보드 순서", "expected": "simulator<playbook<consensus",
                       "actual": f"order={order_ok}", "ok": order_ok})
        sim_items = page.locator("#sim-checklist .sim-item").count()
        prio_model = page.locator("#sim-prio-model .sim-prio-value").inner_text()
        prio_type = page.locator("#sim-prio-type .sim-prio-value").inner_text()
        checks.append({"check": "v3 시뮬레이터: 우선 보강 AI 모델·출처 유형 카드 + 체크리스트 5개", "expected": "모델·유형 값 + 5개",
                       "actual": f"모델={prio_model}, 유형={prio_type}, items={sim_items}", "ok": bool(prio_model and prio_type) and sim_items == 5})
        sim_groups = page.locator("#sim-body .table-wrap table.data").count()
        checks.append({"check": "v3 시뮬레이터: AI 모델별·출처 유형별 격차 표", "expected": "2개", "actual": str(sim_groups), "ok": sim_groups >= 2})
        page.screenshot(path=str(out_dir / f"{args.label}_category_top.png"))
        page.locator("#section-simulator").screenshot(path=str(out_dir / f"{args.label}_category_simulator.png"))
        page.locator("#section-simulator").screenshot(path=str(docs_dir / "category_simulator_full.png"))
        page.screenshot(path=str(docs_dir / "category_playbook.png"))
        page.locator("#section-playbook").screenshot(path=str(out_dir / f"{args.label}_category_playbook.png"))
        page.locator("#section-playbook").screenshot(path=str(docs_dir / "category_playbook_full.png"))
        for sec, fname in [("consensus", "category_consensus.png"), ("bias", "category_bias.png"),
                           ("sources", "category_sources.png"), ("momentum", "category_momentum.png"),
                           ("comentions", "category_comentions.png")]:
            loc = page.locator(f"#section-{sec}")
            loc.screenshot(path=str(docs_dir / fname))
            loc.screenshot(path=str(out_dir / f"{args.label}_{fname}"))
        pb_cards = page.locator("#section-playbook .pb-card").count()
        snippet_cards = page.locator("#section-playbook .snippet-card").count()
        checks.append({"check": "카테고리: 실행 플레이북 처방 카드 3개", "expected": "3", "actual": str(pb_cards), "ok": pb_cards == 3})
        checks.append({"check": "카테고리: FAQ·비교 문구 스니펫 ≥4", "expected": ">=4", "actual": str(snippet_cards), "ok": snippet_cards >= 4})

        # 플레이북 상호작용: 브랜드 전환 → 복사 → 다운로드
        default_brand = page.eval_on_selector("#playbook-brand", "el => el.options[el.selectedIndex].textContent")
        val = page.evaluate("() => (Array.from(document.querySelectorAll('#playbook-brand option')).find(o => o.textContent.includes('이디야')) || {}).value")
        if val:
            page.select_option("#playbook-brand", val)
            page.wait_for_function("() => (document.querySelector('#playbook-body .pb-summary strong') || {}).textContent === '이디야'", timeout=20000)
            switched = page.locator("#playbook-body .pb-summary strong").inner_text()
            checks.append({"check": "플레이북: 브랜드 선택 변경(컴포즈커피→이디야)", "expected": "이디야",
                           "actual": f"{default_brand} → {switched}", "ok": switched == "이디야"})
            page.locator("#section-playbook").screenshot(path=str(out_dir / f"{args.label}_category_playbook_ediya.png"))
        else:
            checks.append({"check": "플레이북: 브랜드 선택 변경", "expected": "이디야 옵션", "actual": "옵션 없음", "ok": False})

        page.click("#pb-copy-md")
        page.wait_for_timeout(400)
        clip = page.evaluate("() => navigator.clipboard.readText()")
        ok_clip = clip.startswith("# GenRank 실행 플레이북") and "출처: GenRank.com" in clip and "## 2. 이번 주 실행 처방 3가지" in clip
        checks.append({"check": "플레이북: 마크다운 리포트 클립보드 복사", "expected": "마크다운 전문(제목·처방·출처 포함)",
                       "actual": f"{len(clip)}자, '{clip[:46].replace(chr(10), ' ')}…'", "ok": ok_clip})
        toast = page.locator("#toast").inner_text()
        checks.append({"check": "플레이북: 복사 후 토스트 안내", "expected": "복사했습니다 포함", "actual": toast, "ok": "복사했습니다" in toast})

        page.click("#pb-copy-text")
        page.wait_for_timeout(250)
        clip_text = page.evaluate("() => navigator.clipboard.readText()")
        checks.append({"check": "플레이북: 텍스트 요약 복사", "expected": "[GenRank 실행 플레이북] 시작",
                       "actual": clip_text.split("\n")[0][:70], "ok": clip_text.startswith("[GenRank 실행 플레이북]")})

        with page.expect_download(timeout=15000) as dl_info:
            page.click("#pb-download-md")
        dl = dl_info.value
        dl_path = dl.path()
        dl_text = Path(dl_path).read_text(encoding="utf-8") if dl_path else ""
        ok_dl = dl.suggested_filename.endswith(".md") and dl_text == clip
        checks.append({"check": "플레이북: .md 파일 다운로드(내용=복사본)", "expected": "*.md, 내용 동일",
                       "actual": f"{dl.suggested_filename} ({len(dl_text)}자, 동일={dl_text == clip})", "ok": ok_dl})

        # v3 시뮬레이터 상호작용: 체크 상태 저장 → 새로고침 유지 → 초기화
        first_cb = page.locator("#sim-checklist .sim-check").first
        first_cb.check()
        page.wait_for_timeout(200)
        prog1 = page.locator("#sim-progress").inner_text()
        page.reload(wait_until="networkidle", timeout=90000)
        wait_category(page)
        kept = page.locator("#sim-checklist .sim-check").first.is_checked()
        prog2 = page.locator("#sim-progress").inner_text()
        checks.append({"check": "v3 시뮬레이터: 체크리스트 체크 → 새로고침 후 유지(localStorage)", "expected": "완료 1/5 유지",
                       "actual": f"체크 후 {prog1} → 새로고침 {prog2}, checked={kept}", "ok": "완료 1/" in prog2 and kept})
        page.click("#sim-reset")
        page.wait_for_timeout(200)
        prog3 = page.locator("#sim-progress").inner_text()
        checks.append({"check": "v3 시뮬레이터: 체크 초기화", "expected": "완료 0/", "actual": prog3, "ok": prog3.startswith("완료 0/")})

        # 브랜드 쌍 변경: 이디야 vs 컴포즈커피 (API /versus 호출)
        bval = page.evaluate("() => (Array.from(document.querySelectorAll('#sim-brand option')).find(o => o.textContent.includes('이디야')) || {}).value")
        rval = page.evaluate("() => (Array.from(document.querySelectorAll('#sim-rival option')).find(o => o.textContent.includes('컴포즈커피')) || {}).value")
        if bval and rval:
            page.select_option("#sim-brand", bval)
            page.wait_for_function("() => (document.querySelector('#sim-body .sim-stat.me .sim-stat-value') || {}).textContent === '이디야'", timeout=20000)
            page.select_option("#sim-rival", rval)
            page.wait_for_function("() => (document.querySelector('#sim-body .sim-stat.rival .sim-stat-value') || {}).textContent === '컴포즈커피'", timeout=20000)
            page.wait_for_timeout(300)
            pm2 = page.locator("#sim-prio-model .sim-prio-value").inner_text()
            pt2 = page.locator("#sim-prio-type .sim-prio-value").inner_text()
            checks.append({"check": "v3 시뮬레이터: 브랜드 쌍 변경(이디야 vs 컴포즈커피) → 우선 보강 모델·유형 갱신", "expected": "이디야 vs 컴포즈커피 + 새 우선순위",
                           "actual": f"모델={pm2}, 유형={pt2}", "ok": bool(pm2 and pt2)})
            page.locator("#section-simulator").screenshot(path=str(docs_dir / "category_simulator_full.png"))
            page.locator("#section-simulator").screenshot(path=str(out_dir / f"{args.label}_category_simulator.png"))
        else:
            checks.append({"check": "v3 시뮬레이터: 브랜드 쌍 변경", "expected": "이디야/컴포즈커피 옵션", "actual": "옵션 없음", "ok": False})

        page.click("#sim-copy-md")
        page.wait_for_timeout(400)
        sim_clip = page.evaluate("() => navigator.clipboard.readText()")
        ok_sim_clip = sim_clip.startswith("# GenRank 1:1 공략 시뮬레이터 — 이디야 vs 컴포즈커피") and "출처: GenRank.com" in sim_clip and "## 2. 우선순위 실행 체크리스트" in sim_clip
        checks.append({"check": "v3 시뮬레이터: 공략 메모 마크다운 클립보드 복사", "expected": "1:1 공략 시뮬레이터 마크다운",
                       "actual": f"{len(sim_clip)}자, '{sim_clip[:50].replace(chr(10), ' ')}…'", "ok": ok_sim_clip})

        # v3 API v2 실데이터 대조 모달
        page.click("#cat-verify-btn")
        page.wait_for_selector(".verify-summary", timeout=30000)
        page.wait_for_timeout(300)
        vsum = page.locator(".verify-summary").inner_text()
        vrows = page.locator(".verify-table tbody tr").count()
        vbad = page.locator(".v-match.no").count()
        vgroups = page.locator(".verify-group").count()
        checks.append({"check": "v3 대조 검증 모달: 요약·5개 그룹·30개 이상 항목 표시", "expected": "5개 그룹, ≥30행, 불일치 0",
                       "actual": f"그룹 {vgroups}, 행 {vrows}, 불일치 {vbad} · {vsum[:70].replace(chr(10), ' ')}", "ok": vgroups == 5 and vrows >= 30 and vbad == 0})
        ok_vcontent = all(k in vsum for k in ("이디야", "컴포즈커피")) and "항목 일치" in vsum
        checks.append({"check": "v3 대조 검증 모달: 현재 화면 브랜드 쌍 + 일치 수 표시", "expected": "이디야 vs 컴포즈커피 · 항목 일치",
                       "actual": vsum[:110].replace(chr(10), ' '), "ok": ok_vcontent})
        vtext = page.locator("#verify-body").inner_text()
        has_fields = ("week_start" in vtext) and ("score" in vtext) and ("mentions/trials" in vtext) and ("lift" in vtext.lower())
        checks.append({"check": "v3 대조 검증 모달: 원문 필드(edition·score·mention_rate·lift) 노출", "expected": "4종 필드 표시",
                       "actual": f"fields={has_fields}", "ok": has_fields})
        page.screenshot(path=str(out_dir / f"{args.label}_verify_modal.png"))
        page.screenshot(path=str(docs_dir / "verify_modal.png"))
        page.click("#verify-close")
        page.wait_for_timeout(200)
        modal_hidden = page.locator("#verify-modal").is_hidden()
        checks.append({"check": "v3 대조 검증 모달: 닫기", "expected": "hidden", "actual": str(modal_hidden), "ok": modal_hidden})

        errors.clear()
        goto(page, brand_url)
        wait_brand(page)
        check_view(page, "desktop 브랜드 진단", checks, errors)
        page.screenshot(path=str(out_dir / f"{args.label}_brand.png"))
        page.screenshot(path=str(docs_dir / "brand.png"), full_page=True)
        ctx.close()

        # ------------------------------------------------------------ mobile 390×844
        mctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                   is_mobile=True, has_touch=True)
        mp = mctx.new_page()
        merrors: list[str] = []
        mp.on("console", lambda m: merrors.append(f"console: {m.text}") if m.type == "error" else None)
        mp.on("pageerror", lambda e: merrors.append(f"pageerror: {e}"))

        goto(mp, base + "/")
        mp.wait_for_selector("#home-highlights .hl-card", timeout=60000)
        check_view(mp, "mobile(390×844) 홈", checks, merrors)
        mp.screenshot(path=str(out_dir / "mobile_home_top.png"))
        mp.locator("#home-highlights").scroll_into_view_if_needed()
        mp.wait_for_timeout(500)
        mp.screenshot(path=str(out_dir / "mobile_home_highlights.png"))
        mp.locator("#home-highlights").screenshot(path=str(docs_dir / "mobile_home_highlights.png"))

        merrors.clear()
        goto(mp, base + "/#/category/places-cafes")
        wait_category(mp)
        check_view(mp, "mobile(390×844) 카테고리 레이더", checks, merrors)
        mp.screenshot(path=str(out_dir / "mobile_category_top.png"))
        mp.locator("#section-simulator").scroll_into_view_if_needed()
        mp.wait_for_timeout(450)
        mp.screenshot(path=str(out_dir / "mobile_category_simulator.png"))
        mp.locator("#section-simulator").screenshot(path=str(docs_dir / "mobile_category_simulator_full.png"))
        # v3 API v2 실데이터 대조 모달 (모바일)
        mp.locator("#cat-verify-btn").scroll_into_view_if_needed()
        mp.wait_for_timeout(200)
        mp.click("#cat-verify-btn")
        mp.wait_for_selector(".verify-summary", timeout=30000)
        mp.wait_for_timeout(400)
        check_view(mp, "mobile(390×844) API v2 대조 모달", checks, merrors)
        msum = mp.locator(".verify-summary").inner_text()
        mv_rows = mp.locator(".verify-table tbody tr").count()
        mv_bad = mp.locator(".v-match.no").count()
        checks.append({"check": "mobile: 대조 검증 모달 요약·행 표시", "expected": "항목 일치 · ≥25행 · 불일치 0",
                       "actual": f"행 {mv_rows}, 불일치 {mv_bad} · {msum[:60].replace(chr(10), ' ')}", "ok": "항목 일치" in msum and mv_rows >= 25 and mv_bad == 0})
        mp.screenshot(path=str(out_dir / "mobile_verify_modal.png"))
        mp.screenshot(path=str(docs_dir / "mobile_verify_modal.png"))
        mp.click("#verify-close")
        mp.wait_for_timeout(200)
        for sel, fname in [("#section-playbook", "mobile_category_playbook.png"),
                           ("#section-consensus", "mobile_category_consensus.png"),
                           ("#section-bias", "mobile_category_bias.png"),
                           ("#section-sources", "mobile_category_sources.png"),
                           ("#section-momentum", "mobile_category_momentum.png"),
                           ("#section-comentions", "mobile_category_comentions.png")]:
            mp.locator(sel).scroll_into_view_if_needed()
            mp.wait_for_timeout(450)
            mp.screenshot(path=str(out_dir / fname))
        # 표가 들어 있는 카드 안에서 좌우 스크롤 안내가 보이는지
        hint_visible = mp.locator("table.data").first.is_visible()
        table_hint = mp.locator(".table-hint").first.is_visible()
        checks.append({"check": "mobile: 표 좌우 스크롤 안내 표시", "expected": "True", "actual": f"table={hint_visible}, hint={table_hint}", "ok": table_hint})
        mp.locator("#section-playbook .pb-report-bar").scroll_into_view_if_needed()
        mp.wait_for_timeout(350)
        mp.screenshot(path=str(out_dir / "mobile_category_playbook_report.png"))
        mp.locator("#section-playbook").screenshot(path=str(docs_dir / "mobile_category_playbook_full.png"))

        merrors.clear()
        goto(mp, brand_url)
        wait_brand(mp)
        check_view(mp, "mobile(390×844) 브랜드 진단", checks, merrors)
        mp.screenshot(path=str(out_dir / "mobile_brand.png"))
        mp.screenshot(path=str(docs_dir / "mobile_brand_full.png"), full_page=True)
        mctx.close()
        browser.close()

    passed = sum(1 for c in checks if c["ok"])
    failed = [c for c in checks if not c["ok"]]
    results["passed"] = passed
    results["total"] = len(checks)
    results["ok"] = not failed
    report_path = Path(args.report) if args.report else out_dir / f"verification_report_{args.label}.json"
    report_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"== Playwright 검증 ({args.label}) {base} ==")
    for c in checks:
        print(("  ✓ " if c["ok"] else "  ✗ ") + c["check"] + " — " + str(c["actual"]))
    print(f"\n결과: PASS={passed} FAIL={len(failed)} · report={report_path}")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
