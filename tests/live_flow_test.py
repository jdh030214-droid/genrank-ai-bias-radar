#!/usr/bin/env python3
"""실API 모드 흐름 통합 테스트 — 가짜 GenRank v2 업스트림을 세워 검증한다.

검증 항목:
- 서버가 Authorization: Bearer <키> 와 language=ko 를 붙여 업스트림을 호출하는가
- TTL 이내 재요청은 캐시를 사용해 업스트림 호출이 늘지 않는가 (cache/api/*.json 생성)
- ETag/If-None-Match 304 경로와, 503 1회 재시도가 동작하는가
- 캐시 파일·브라우저 응답 어디에도 API 키가 남지 않는가
- 실API 응답으로 데모와 같은 레이더 분석이 만들어지는가
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app.demo_backend import DemoBackend  # noqa: E402

UPSTREAM_PORT = 8796
APP_PORT = 8797
API_KEY = "grk_fake_live_key_for_test"
BACKEND = DemoBackend("ko")


class FakeUpstream(BaseHTTPRequestHandler):
    calls: list[str] = []
    failures: dict[str, int] = {}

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
        if self.headers.get("Authorization") != f"Bearer {API_KEY}":
            return self._json(401, {"error": "bad key", "code": "UNAUTHORIZED"})
        if "language" not in query:
            return self._json(400, {"error": "language required", "code": "VALIDATION_ERROR"})
        FakeUpstream.calls.append(path)

        # 503을 한 번 일으켜 재시도 로직 확인 (citations)
        if path.endswith("/citations") and FakeUpstream.failures.get(path, 0) == 0:
            FakeUpstream.failures[path] = 1
            return self._json(503, {"error": "temporarily unavailable", "code": "UNAVAILABLE"}, {"Retry-After": "1"})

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
        return self._json(200, payload, {"ETag": etag, "Cache-Control": "private, max-age=60"})


def app_get(path: str) -> tuple[int, dict]:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{APP_PORT}{path}", timeout=20) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode("utf-8"))


def main() -> int:
    upstream = ThreadingHTTPServer(("127.0.0.1", UPSTREAM_PORT), FakeUpstream)
    upstream.daemon_threads = True
    upstream.allow_reuse_address = True
    thread = threading.Thread(target=upstream.serve_forever, daemon=True)
    thread.start()

    cache_backup = None
    app_proc = None
    errors: list[str] = []
    try:
        env = dict(os.environ)
        env.update({
            "GENRANK_API_KEY": API_KEY,
            "GENRANK_API_BASE": f"http://127.0.0.1:{UPSTREAM_PORT}/api/v2",
            "PORT": str(APP_PORT),
            "HOST": "127.0.0.1",
            "GENRANK_RATE_LIMIT_PER_MINUTE": "120",
            "CACHE_TTL_MINUTES": "720",
        })
        # 테스트 전용 캐시 디렉터리를 쓰도록 cache/api 를 비운다
        cache_dir = ROOT / "cache" / "api"
        cache_dir.mkdir(parents=True, exist_ok=True)
        for f in cache_dir.glob("*.json"):
            f.unlink()
        app_proc = subprocess.Popen([sys.executable, str(ROOT / "server.py")], cwd=str(ROOT), env=env,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(50):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{APP_PORT}/api/health", timeout=1)
                break
            except Exception:  # noqa: BLE001
                time.sleep(0.1)

        status, body = app_get("/api/status")
        print("status:", status, "mode:", body.get("mode"))
        if body.get("mode") != "live":
            errors.append("mode is not live")

        t0 = time.time()
        status, radar = app_get("/api/categories/places-cafes/radar")
        print(f"radar: HTTP {status} in {time.time()-t0:.2f}s | calls so far: {len(FakeUpstream.calls)}")
        if status != 200 or not radar.get("ok"):
            errors.append(f"radar failed: {status} {radar}")
        if radar.get("mode") != "live":
            errors.append("radar mode is not live")
        if radar.get("category", {}).get("name_ko") != "카페 및 베이커리":
            errors.append("unexpected category from live upstream")
        c = (radar.get("focus_question") or {}).get("consensus") or {}
        print("consensus:", c.get("verdict"), c.get("headline"))
        if c.get("verdict") != "엇갈림" or c.get("agree_count") != 3:
            errors.append("live consensus analysis mismatch")
        if not radar.get("source_trace", {}).get("domains"):
            errors.append("live source_trace missing")
        stale_partials = [p for p in radar.get("partial", []) if p.get("section") == "citations"]
        # citations 503 → 1회 재시도 후 200 이므로 partial에 남지 않아야 한다
        if stale_partials:
            errors.append(f"citations should recover after retry: {stale_partials}")

        calls_after_first = len(FakeUpstream.calls)
        status, radar2 = app_get("/api/categories/places-cafes/radar")
        calls_after_second = len(FakeUpstream.calls)
        print("cache check: upstream calls", calls_after_first, "→", calls_after_second, "(재요청 시 증가 없어야 함)")
        if calls_after_second != calls_after_first:
            errors.append("second radar request hit upstream despite cache")

        status, ent = app_get("/api/entities/moms-touch/radar")
        print("entity radar:", status, ent.get("entity", {}).get("name"), "| questions:", len(ent.get("bias", {}).get("questions", [])))
        if status != 200 or ent.get("entity", {}).get("name") != "맘스터치":
            errors.append(f"entity radar failed: {status}")

        status, qd = app_get("/api/categories/places-cafes/question/cafes-best-general")
        print("question detail:", status, qd.get("consensus", {}).get("verdict"))
        if status != 200 or qd.get("consensus", {}).get("verdict") != "만장일치":
            errors.append("question detail failed")

        files = sorted((ROOT / "cache" / "api").glob("*.json"))
        print("cache files:", len(files))
        if len(files) < 5:
            errors.append("cache files were not written")
        for f in files:
            text = f.read_text(encoding="utf-8")
            if API_KEY in text or "Bearer" in text:
                errors.append(f"API key leaked into cache file {f.name}")
            if "grk_" in text:
                errors.append(f"key-like string in cache file {f.name}")

        raw_radar = json.dumps(radar, ensure_ascii=False)
        if API_KEY in raw_radar:
            errors.append("API key leaked into API response")

        # ETag 304 경로: 캐시 TTL을 넘긴 상태를 흉내 내려면 시간이 필요하므로,
        # 저장된 etag 를 가진 캐시를 오래된 것으로 바꿔 재요청한다.
        status, _ = app_get("/api/status")
        for f in files:
            entry = json.loads(f.read_text(encoding="utf-8"))
            if entry.get("path") == "/categories/places-cafes/rankings":
                entry["stored_at"] = 0
                f.write_text(json.dumps(entry, ensure_ascii=False), encoding="utf-8")
                break
        calls_before = len(FakeUpstream.calls)
        status, radar3 = app_get("/api/categories/places-cafes/radar")
        calls_after = len(FakeUpstream.calls)
        print("etag revalidate: status", status, "upstream calls", calls_before, "→", calls_after)
        if status != 200:
            errors.append("revalidate request failed")
        if calls_after - calls_before != 1:
            errors.append("expected exactly one conditional request after TTL expiry")

        t_start = time.time()
        status, slow = app_get("/api/categories/places-cafes/question/cafes-transactional-general")
        print(f"question live: HTTP {status} in {time.time()-t_start:.2f}s verdict={slow.get('consensus',{}).get('verdict')}")
    finally:
        if app_proc is not None:
            app_proc.terminate()
            try:
                app_proc.wait(timeout=5)
            except Exception:  # noqa: BLE001
                app_proc.kill()
        upstream.shutdown()
        upstream.server_close()
        # 테스트 캐시 정리 (키가 없는 테스트 응답이지만 깔끔하게 비움)
        for f in (ROOT / "cache" / "api").glob("*.json"):
            f.unlink()

    if errors:
        print("\nFAILURES:")
        for e in errors:
            print(" -", e)
        return 1
    print("\n실API 모드 통합 흐름 점검 통과 (가짜 업스트림 기준)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
