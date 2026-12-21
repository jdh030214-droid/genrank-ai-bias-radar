#!/usr/bin/env python3
"""오류 상황 UI 검증 — 가짜 GenRank v2 업스트림에 429/503 오류를 주입해 실제 화면 동작을 확인한다.

검증 시나리오:
A. 부분 실패(503 UNAVAILABLE + 429 RATE_LIMITED): 카테고리 레이더는 200을 유지하고
   상단 노란 배너(일부 데이터를 불러오지 못했습니다)로 실패 섹션을 안내, 나머지 섹션은 정상 표시.
B. 이전 응답 캐시(stale): 상류가 503이어도 TTL이 지난 저장 응답이 있으면 '(이전 응답 캐시)' 배지와 함께 표시.
C. 429 QUOTA_EXCEEDED(일 호출 한도 소진): 오류 패널 + 다시 시도 버튼 안내.
D. 503 UNAVAILABLE(브랜드 개요): 오류 패널 + 다시 시도 버튼 → 상류 복구 후 '다시 시도' 클릭 시 정상 복구.

결과: screenshots/fault_*.png + screenshots/fault_ui_report.json
실행: python3 tests/fault_ui_check.py
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app.demo_backend import DemoBackend  # noqa: E402

DEPS = "/workspace/tmp/chromedeps/usr/lib/x86_64-linux-gnu"
if os.path.isdir(DEPS) and DEPS not in os.environ.get("LD_LIBRARY_PATH", ""):
    os.environ["LD_LIBRARY_PATH"] = DEPS + (":" + os.environ["LD_LIBRARY_PATH"] if os.environ.get("LD_LIBRARY_PATH") else "")
if os.path.isdir("/workspace/tmp"):
    os.environ.setdefault("TMPDIR", "/workspace/tmp")

from playwright.sync_api import sync_playwright  # noqa: E402

UPSTREAM_PORT = 8896
APP_PORT = 8897
APP_KEY = "grk_fault_injection_test_key"
BASE = f"http://127.0.0.1:{APP_PORT}"
BACKEND = DemoBackend("ko")
CACHE_DIR = ROOT / "cache" / "api"
SHOTS = ROOT / "screenshots"


class FaultyUpstream(BaseHTTPRequestHandler):
    # path -> (status, code, message, retry_after)
    faults: dict[str, tuple] = {}
    calls: list[str] = []

    def log_message(self, *args):  # 조용히
        pass

    def _json(self, status: int, payload, extra: dict | None = None):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):  # noqa: N802
        parsed = urlparse(self.path)
        if not parsed.path.startswith("/api/v2/"):
            return self._json(404, {"error": "not found", "code": "NOT_FOUND"})
        path = parsed.path[len("/api/v2"):]
        query = {k: v[0] for k, v in parse_qs(parsed.query).items()}
        if self.headers.get("Authorization") != f"Bearer {APP_KEY}":
            return self._json(401, {"error": "bad key", "code": "UNAUTHORIZED"})
        if "language" not in query:
            return self._json(400, {"error": "language required", "code": "VALIDATION_ERROR"})
        FaultyUpstream.calls.append(path)
        if path in FaultyUpstream.faults:
            status, code, message, retry_after = FaultyUpstream.faults[path]
            extra = {"Retry-After": str(retry_after)} if retry_after is not None else None
            return self._json(status, {"error": message, "code": code}, extra)
        # 데모 백엔드에 없는 경로는 404
        try:
            payload = BACKEND.get(path, query)
        except Exception as exc:  # noqa: BLE001
            status = getattr(exc, "status", 500)
            return self._json(status, {"error": getattr(exc, "message", str(exc)), "code": getattr(exc, "code", "ERROR")})
        etag = '"etag-' + hashlib.md5((path + json.dumps(query, sort_keys=True)).encode()).hexdigest()[:10] + '"'
        if self.headers.get("If-None-Match") == etag:
            self.send_response(304)
            self.send_header("ETag", etag)
            self.end_headers()
            return
        return self._json(200, payload, {"ETag": etag})


def cache_files_for(path: str) -> list[Path]:
    found = []
    for f in CACHE_DIR.glob("*.json"):
        try:
            entry = json.loads(f.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        if entry.get("path") == path:
            found.append(f)
    return found


def delete_cache_for(*paths: str) -> int:
    n = 0
    for p in paths:
        for f in cache_files_for(p):
            f.unlink()
            n += 1
    return n


def expire_cache_for(path: str, age_seconds: int) -> int:
    n = 0
    for f in cache_files_for(path):
        entry = json.loads(f.read_text(encoding="utf-8"))
        entry["stored_at"] = time.time() - age_seconds
        f.write_text(json.dumps(entry, ensure_ascii=False), encoding="utf-8")
        n += 1
    return n


def app_get(path: str):
    try:
        with urllib.request.urlopen(BASE + path, timeout=40) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode("utf-8"))


class Checker:
    def __init__(self):
        self.items: list[dict] = []

    def expect(self, name: str, expected, ok: bool, actual: str = ""):
        self.items.append({"check": name, "expected": str(expected), "actual": actual or ("통과" if ok else "실패"), "ok": bool(ok)})
        print(("  ✓ " if ok else "  ✗ ") + name + " — " + (actual or ("통과" if ok else "실패")))


def main() -> int:
    SHOTS.mkdir(parents=True, exist_ok=True)
    backup_dir = Path("/workspace/tmp/cache_backup_fault_ui")
    if backup_dir.exists():
        shutil.rmtree(backup_dir, ignore_errors=True)
    backup_dir.mkdir(parents=True, exist_ok=True)
    if CACHE_DIR.exists():
        for f in CACHE_DIR.glob("*.json"):
            shutil.copy2(f, backup_dir / f.name)
            f.unlink()

    upstream = ThreadingHTTPServer(("127.0.0.1", UPSTREAM_PORT), FaultyUpstream)
    upstream.daemon_threads = True
    upstream.allow_reuse_address = True
    threading.Thread(target=upstream.serve_forever, daemon=True).start()

    env = dict(os.environ)
    env.update({
        "GENRANK_API_KEY": APP_KEY,
        "GENRANK_API_BASE": f"http://127.0.0.1:{UPSTREAM_PORT}/api/v2",
        "PORT": str(APP_PORT), "HOST": "127.0.0.1",
        "GENRANK_RATE_LIMIT_PER_MINUTE": "120",
        "CACHE_TTL_MINUTES": "720",
    })
    app_proc = subprocess.Popen([sys.executable, str(ROOT / "server.py")], cwd=str(ROOT), env=env,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ck = Checker()
    results: dict = {"started": time.strftime("%Y-%m-%d %H:%M:%S")}
    try:
        for _ in range(80):
            try:
                urllib.request.urlopen(BASE + "/api/health", timeout=1)
                break
            except Exception:  # noqa: BLE001
                time.sleep(0.1)

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            # ------------------------------------------------ 준비: 정상 응답으로 일부 캐시 채우기
            status, radar = app_get("/api/categories/places-cafes/radar")
            ck.expect("준비: 정상 상태 카테고리 레이더 200", 200, status == 200 and radar.get("ok") is True, f"partial={len(radar.get('partial', []))}")
            status, _ = app_get("/api/entities/moms-touch/radar")
            ck.expect("준비: 정상 상태 브랜드 진단 200", 200, status == 200, str(status))

            # ------------------------------------------------ A. 부분 실패 (503 + 429)
            delete_cache_for("/categories/places-cafes/citations", "/categories/places-cafes/matrix")
            FaultyUpstream.faults = {
                "/categories/places-cafes/citations": (503, "UNAVAILABLE", "index temporarily unavailable", 1),
                "/categories/places-cafes/matrix": (429, "RATE_LIMITED", "rate limited", 1),
            }
            t0 = time.time()
            status, radarA = app_get("/api/categories/places-cafes/radar")
            results["partial_api"] = {"status": status, "partial": radarA.get("partial"), "elapsed": round(time.time() - t0, 2)}
            ck.expect("A. 부분 실패: API는 200 유지 + partial 2건", "200/2",
                      status == 200 and len(radarA.get("partial", [])) == 2,
                      f"{status} / {[x.get('section') for x in radarA.get('partial', [])]}")

            ctx = browser.new_context(viewport={"width": 1440, "height": 900})
            page = ctx.new_page()
            errs: list[str] = []
            page.on("pageerror", lambda e: errs.append(str(e)))
            page.goto(BASE + "/#/category/places-cafes", wait_until="networkidle", timeout=90000)
            page.wait_for_selector("#section-playbook .pb-card", timeout=60000)
            # v4: 5종 진단 표는 접이식 '근거 데이터·API 원문 대조 보기' 안에 있다 → 펼쳐서 확인
            page.locator("#evidence-details > summary").click()
            page.wait_for_selector("#section-comentions", state="visible", timeout=60000)
            page.wait_for_timeout(500)
            banner = page.locator(".alert-amber").first
            banner_text = banner.inner_text() if banner.count() else ""
            ck.expect("A. 부분 실패 배너 표시", "일부 데이터를 불러오지 못했습니다",
                      "일부 데이터를 불러오지 못했습니다" in banner_text, banner_text.replace("\n", " ")[:110])
            ck.expect("A. 배너에 503 안내 문구", "GenRank.com 지수가 잠시 응답하지 않습니다",
                      "GenRank.com 지수가 잠시 응답하지 않습니다" in banner_text)
            ck.expect("A. 배너에 429 안내 문구", "분당 호출 한도",
                      "분당 호출 한도" in banner_text)
            dom = page.locator("body").inner_text()
            ck.expect("A. 실패 섹션은 빈 안내, 나머지는 정상", "합의·모멘텀·동시 언급 표시",
                      "AI 합의 vs 편향 진단" in dom and "인용 출처 데이터를 불러오지 못했습니다" in dom and "4주 모멘텀" in dom and "동시 언급(Co-mention) 경쟁 지도" in dom)
            page.screenshot(path=str(SHOTS / "fault_partial_banner_desktop.png"))
            page.evaluate("() => window.scrollTo(0, 0)")
            ctx.close()

            mctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
            mp = mctx.new_page()
            mp.goto(BASE + "/#/category/places-cafes", wait_until="networkidle", timeout=90000)
            mp.wait_for_selector(".alert-amber", timeout=60000)
            mp.wait_for_timeout(500)
            mp.screenshot(path=str(SHOTS / "fault_partial_banner_mobile.png"))
            mtext = mp.locator(".alert-amber").first.inner_text()
            ck.expect("A. 모바일(390×844) 부분 실패 배너 + 가로 스크롤 없음", "배너 표시 & scrollWidth<=390",
                      "일부 데이터를 불러오지 못했습니다" in mtext and mp.evaluate("() => document.documentElement.scrollWidth <= window.innerWidth + 1"))
            mctx.close()

            # ------------------------------------------------ B. 이전 응답 캐시(stale)
            FaultyUpstream.faults = {}
            delete_cache_for("/categories/places-cafes/rankings")
            status, _ = app_get("/api/categories/places-cafes/radar")
            n_exp = expire_cache_for("/categories/places-cafes/rankings", 720 * 60 + 30)
            FaultyUpstream.faults = {"/categories/places-cafes/rankings": (503, "UNAVAILABLE", "index down", 1)}
            status, radarB = app_get("/api/categories/places-cafes/radar")
            stale_entries = [x for x in radarB.get("partial", []) if x.get("section") == "rankings"]
            results["stale_api"] = {"status": status, "partial": radarB.get("partial")}
            ck.expect("B. stale: 상류 503에도 200 + '(이전 응답 캐시)' 안내",
                      "stale 1건",
                      status == 200 and len(stale_entries) == 1 and "(이전 응답 캐시)" in stale_entries[0].get("message", ""),
                      f"만료시킨 캐시 {n_exp}개 / {stale_entries[0].get('message', '')[:70] if stale_entries else '없음'}")

            ctx = browser.new_context(viewport={"width": 1440, "height": 900})
            page = ctx.new_page()
            page.goto(BASE + "/#/category/places-cafes", wait_until="networkidle", timeout=90000)
            page.wait_for_selector(".alert-amber", timeout=60000)
            page.locator("#evidence-details > summary").click()
            page.wait_for_selector("#section-comentions", state="visible", timeout=60000)
            page.wait_for_timeout(500)
            stext = page.locator(".alert-amber").first.inner_text()
            sdom = page.locator("body").inner_text()
            ck.expect("B. UI: '(이전 응답 캐시)' 배너 + 순위 데이터 유지", "배너 & 순위표 표시",
                      "(이전 응답 캐시)" in stext and "컴포즈커피" in sdom and "4주 모멘텀" in sdom)
            page.screenshot(path=str(SHOTS / "fault_stale_cache_banner_desktop.png"))
            ctx.close()

            # ------------------------------------------------ C. 429 QUOTA_EXCEEDED → 오류 패널
            delete_cache_for("/categories/services-restaurant-brands")
            FaultyUpstream.faults = {"/categories/services-restaurant-brands": (429, "QUOTA_EXCEEDED", "daily quota exceeded", None)}
            status, errC = app_get("/api/categories/services-restaurant-brands/radar")
            results["quota_api"] = {"status": status, "error": errC.get("error")}
            ck.expect("C. 429 QUOTA_EXCEEDED: API 429 + 한국어 안내", "429/오늘 또는 이번 달 API 호출 한도",
                      status == 429 and "오늘 또는 이번 달 API 호출 한도를 모두 사용했습니다" in (errC.get("error") or {}).get("message", ""),
                      f"{status} {errC.get('error', {}).get('message', '')[:60]}")

            ctx = browser.new_context(viewport={"width": 1440, "height": 900})
            page = ctx.new_page()
            page.goto(BASE + "/#/category/services-restaurant-brands", wait_until="networkidle", timeout=90000)
            page.wait_for_selector(".error-panel", timeout=60000)
            page.wait_for_timeout(400)
            etext = page.locator(".error-panel").inner_text()
            ck.expect("C. UI: 오류 패널 + 한도 안내 + 다시 시도 버튼", "모두 표시",
                      "데이터를 불러오지 못했습니다" in etext and "API 호출 한도를 모두 사용했습니다" in etext and "다시 시도" in etext,
                      etext.replace("\n", " ")[:110])
            page.screenshot(path=str(SHOTS / "fault_429_quota_error_desktop.png"))
            ctx.close()

            mctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
            mp = mctx.new_page()
            mp.goto(BASE + "/#/category/services-restaurant-brands", wait_until="networkidle", timeout=90000)
            mp.wait_for_selector(".error-panel", timeout=60000)
            mp.wait_for_timeout(400)
            mp.screenshot(path=str(SHOTS / "fault_429_quota_error_mobile.png"))
            ck.expect("C. 모바일(390×844) 오류 패널 + 가로 스크롤 없음", "버튼 잘림 없음",
                      mp.evaluate("() => document.documentElement.scrollWidth <= window.innerWidth + 1") and mp.locator(".error-panel .btn").is_visible())
            mctx.close()

            # ------------------------------------------------ D. 503 브랜드 → 오류 패널 → 복구
            delete_cache_for("/entities/moms-touch/overview")
            FaultyUpstream.faults = {"/entities/moms-touch/overview": (503, "UNAVAILABLE", "index down", 1)}
            status, errD = app_get("/api/entities/moms-touch/radar")
            results["brand503_api"] = {"status": status, "error": errD.get("error")}
            ck.expect("D. 503 브랜드: API 503 + 한국어 안내", "503/GenRank.com 지수가 잠시 응답하지 않습니다",
                      status == 503 and "GenRank.com 지수가 잠시 응답하지 않습니다" in (errD.get("error") or {}).get("message", ""),
                      f"{status} {errD.get('error', {}).get('message', '')[:60]}")

            mctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
            mp = mctx.new_page()
            mp.goto(BASE + "/#/brand/moms-touch", wait_until="networkidle", timeout=90000)
            mp.wait_for_selector(".error-panel", timeout=60000)
            mp.wait_for_timeout(400)
            dtext = mp.locator(".error-panel").inner_text()
            ck.expect("D. UI: 503 오류 패널 + 다시 시도 버튼", "표시",
                      "GenRank.com 지수가 잠시 응답하지 않습니다" in dtext and "다시 시도" in dtext, dtext.replace("\n", " ")[:100])
            mp.screenshot(path=str(SHOTS / "fault_503_brand_error_mobile.png"))
            # 상류 복구 후 '다시 시도' 클릭 → 정상 화면
            FaultyUpstream.faults = {}
            mp.click("#retry-btn")
            mp.wait_for_selector(".profile-head h1", timeout=30000)
            mp.wait_for_timeout(500)
            ck.expect("D. '다시 시도' 클릭 후 정상 복구", "맘스터치 화면", "맘스터치" in mp.locator(".profile-head h1").inner_text(),
                      mp.locator(".profile-head h1").inner_text())
            mp.screenshot(path=str(SHOTS / "fault_503_brand_recovered_mobile.png"))
            mctx.close()
            browser.close()
    finally:
        app_proc.terminate()
        try:
            app_proc.wait(timeout=5)
        except Exception:  # noqa: BLE001
            app_proc.kill()
        upstream.shutdown()
        upstream.server_close()
        # 테스트 동안의 캐시를 비우고 원래 캐시 복원
        if CACHE_DIR.exists():
            for f in CACHE_DIR.glob("*.json"):
                f.unlink()
            for f in backup_dir.glob("*.json"):
                shutil.copy2(f, CACHE_DIR / f.name)
            shutil.rmtree(backup_dir, ignore_errors=True)

    passed = sum(1 for x in ck.items if x["ok"])
    failed = [x for x in ck.items if not x["ok"]]
    results.update({"passed": passed, "total": len(ck.items), "ok": not failed, "checks": ck.items})
    (SHOTS / "fault_ui_report.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n결과: PASS={passed} FAIL={len(failed)} · report={SHOTS / 'fault_ui_report.json'}")
    for x in failed:
        print(" - FAIL:", x["check"], "|", x["actual"])
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
