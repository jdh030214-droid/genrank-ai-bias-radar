#!/usr/bin/env python3
"""프론트엔드 런타임 점검 (quickjs가 있으면 실행).

실제 서버(localhost:8787)의 API를 quickjs 안의 fetch 브리지로 호출해
홈 → 카테고리 → 브랜드 화면 렌더링 코드가 예외 없이 HTML을 만드는지 확인한다.
quickjs가 없으면 건너뛴다(선택 의존성).
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = os.environ.get("RADAR_TEST_BASE", "http://127.0.0.1:8795")
PORT = BASE.rsplit(":", 1)[-1].rstrip("/")


def server_alive() -> bool:
    try:
        with urllib.request.urlopen(BASE + "/api/health", timeout=2) as resp:
            return resp.status == 200
    except Exception:  # noqa: BLE001
        return False


def http_get(url: str) -> str:
    if url.startswith("/"):
        url = BASE + url
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            result = {"status": resp.status, "text": resp.read().decode("utf-8")}
    except urllib.error.HTTPError as exc:
        result = {"status": exc.code, "text": exc.read().decode("utf-8", "replace")}
    except Exception as exc:  # noqa: BLE001
        result = {"status": 0, "text": json.dumps({"error": {"message": str(exc)}})}
    return json.dumps(result, ensure_ascii=False)


def main() -> int:
    try:
        import quickjs
    except ImportError:
        print("SKIP: quickjs 미설치")
        return 0

    proc = None
    if not server_alive():
        env = dict(os.environ, GENRANK_API_KEY="", PORT=PORT, HOST="127.0.0.1")
        proc = subprocess.Popen([sys.executable, str(ROOT / "server.py")], cwd=str(ROOT), env=env,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(50):
            if server_alive():
                break
            time.sleep(0.1)
    try:
        return _run_checks(quickjs)
    finally:
        if proc is not None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except Exception:  # noqa: BLE001
                proc.kill()


def _run_checks(quickjs) -> int:
    ctx = quickjs.Context()
    ctx.add_callable("__py_fetch", http_get)

    bootstrap = r"""
    var window = this;
    var listeners = {};
    window.addEventListener = function (type, fn) { (listeners[type] = listeners[type] || []).push(fn); };
    window.scrollTo = function () {};
    window.setTimeout = function () { return 0; };
    window.clearTimeout = function () {};
    var location = { hash: "#/" };
    window.location = location;
    function AbortController() { this.signal = {}; this.abort = function () {}; }
    function El(id) {
      this.id = id; this.innerHTML = ""; this.textContent = ""; this.hidden = false;
      this.classList = { add: function () {}, remove: function () {}, contains: function () { return false; } };
      this.style = {}; this.value = "";
    }
    El.prototype.addEventListener = function () {};
    El.prototype.querySelector = function () { return null; };
    El.prototype.querySelectorAll = function () { return []; };
    var elements = {};
    var document = {
      title: "",
      getElementById: function (id) { return elements[id] || (elements[id] = new El(id)); },
      addEventListener: function () {}
    };
    window.document = document;
    function fetch(url, opts) {
      return new Promise(function (resolve, reject) {
        try {
          var res = JSON.parse(__py_fetch(url));
          resolve({ ok: res.status >= 200 && res.status < 300, status: res.status,
                    text: function () { return Promise.resolve(res.text); } });
        } catch (e) { reject(e); }
      });
    }
    window.fetch = fetch;
    """
    ctx.eval(bootstrap)

    errors = []

    def run_js(code: str, label: str):
        try:
            return ctx.eval(code)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{label}: {type(exc).__name__}: {exc}")
            return None

    def pump(rounds: int = 40):
        for _ in range(rounds):
            try:
                ctx.execute_pending_job()
            except Exception as exc:  # noqa: BLE001
                errors.append(f"pending job: {type(exc).__name__}: {exc}")
                break
            time.sleep(0.01)

    run_js((ROOT / "web/charts.js").read_text(encoding="utf-8"), "charts.js")
    run_js((ROOT / "web/app.js").read_text(encoding="utf-8"), "app.js")
    pump(60)
    home_html = ctx.eval("document.getElementById('view').innerHTML")
    title = ctx.eval("document.title")
    print("HOME:", title, "| html chars:", len(home_html or ""))
    for needle in ["GenRank 경쟁사 AI 공략 워크벤치 — 선택 → 처방 → 실행", "경쟁사 대비 AI 추천 격차를 1:1로 분석", "근거 데이터·API 원문 대조 보기", "카페 및 베이커리", "출처: GenRank.com"]:
        if needle not in (home_html or ""):
            errors.append(f"home missing: {needle}")

    # 카테고리 화면
    ctx.eval("location.hash = '#/category/places-cafes'; (listeners['hashchange']||[]).forEach(function(f){f();});")
    pump(80)
    cat_html = ctx.eval("document.getElementById('view').innerHTML")
    print("CATEGORY:", ctx.eval("document.title"), "| html chars:", len(cat_html or ""))
    for needle in ["AI 합의 vs 편향 진단", "인용 출처 영향력 역추적", "4주 모멘텀", "동시 언급(Co-mention) 경쟁 지도", "1순위가 갈렸습니다", "<svg", "출처: GenRank.com"]:
        if needle not in (cat_html or ""):
            errors.append(f"category missing: {needle}")
    radar_box = ctx.eval("document.getElementById('radar-box').innerHTML")
    if "<svg" not in (radar_box or "") or "컴포즈커피" not in (radar_box or ""):
        errors.append("radar-box did not render radar chart")

    # 브랜드 화면
    ctx.eval("location.hash = '#/brand/moms-touch'; (listeners['hashchange']||[]).forEach(function(f){f();});")
    pump(80)
    brand_html = ctx.eval("document.getElementById('view').innerHTML")
    print("BRAND:", ctx.eval("document.title"), "| html chars:", len(brand_html or ""))
    for needle in ["질문별 AI 서비스 순위 편차", "인용 출처", "함께 언급된 경쟁 브랜드", "지역별 순위", "<svg"]:
        if needle not in (brand_html or ""):
            errors.append(f"brand missing: {needle}")

    # 존재하지 않는 카테고리 → 오류 화면
    ctx.eval("location.hash = '#/category/no-such-category'; (listeners['hashchange']||[]).forEach(function(f){f();});")
    pump(40)
    err_html = ctx.eval("document.getElementById('view').innerHTML")
    print("ERROR VIEW chars:", len(err_html or ""))
    if "데이터를 불러오지 못했습니다" not in (err_html or "") and "찾을 수 없습니다" not in (err_html or ""):
        errors.append("error view missing friendly message")

    if errors:
        print("\nFAILURES:")
        for e in errors:
            print(" -", e)
        return 1
    print("\n모든 프론트엔드 렌더링 점검 통과")
    return 0


if __name__ == "__main__":
    sys.exit(main())
