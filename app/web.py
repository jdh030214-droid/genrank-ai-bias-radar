"""HTTP 서버 — 정적 프론트엔드와 JSON API 라우팅 (표준 라이브러리)."""

from __future__ import annotations

import gzip
import json
import re
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Optional
from urllib.parse import parse_qs, unquote, urlparse

from .genrank_api import ApiError
from .service import RadarService, ServiceError

STATIC_FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/styles.css": ("styles.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "application/javascript; charset=utf-8"),
    "/charts.js": ("charts.js", "application/javascript; charset=utf-8"),
    "/favicon.svg": ("favicon.svg", "image/svg+xml"),
}

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "same-origin",
    "X-Frame-Options": "SAMEORIGIN",
    "Content-Security-Policy": ("default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
                                "script-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'self'"),
}


class RadarHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, address, service: RadarService, web_dir):
        super().__init__(address, RadarHandler)
        self.service = service
        self.web_dir = web_dir


class RadarHandler(BaseHTTPRequestHandler):
    server_version = "GenRankRadar/0.1"
    protocol_version = "HTTP/1.1"

    # ------------------------------------------------------------- logging
    def log_message(self, fmt: str, *args: Any) -> None:  # noqa: A003
        if self.path.startswith("/api/"):
            print(f"[{time.strftime('%H:%M:%S')}] {self.command} {self.path} — {fmt % args}", flush=True)

    # ------------------------------------------------------------- helpers
    def _send_bytes(self, status: int, body: bytes, content_type: str, extra: Optional[dict] = None) -> None:
        headers = dict(SECURITY_HEADERS)
        headers["Content-Type"] = content_type
        headers["Content-Length"] = str(len(body))
        headers["Cache-Control"] = (extra or {}).pop("Cache-Control", "no-store")
        if extra:
            headers.update(extra)
        accept_encoding = (self.headers.get("Accept-Encoding") or "").lower()
        if "gzip" in accept_encoding and len(body) > 1024 and content_type.startswith(("application/json", "text/", "application/javascript")):
            compressed = gzip.compress(body, compresslevel=5)
            headers["Content-Encoding"] = "gzip"
            headers["Content-Length"] = str(len(compressed))
            body = compressed
        self.send_response(status)
        for key, value in headers.items():
            self.send_header(key, value)
        self.end_headers()
        if self.command != "HEAD":
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass

    def _send_json(self, status: int, payload: Any, cache_control: str = "no-store") -> None:
        body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        self._send_bytes(status, body, "application/json; charset=utf-8", {"Cache-Control": cache_control})

    def _error(self, status: int, code: str, message: str) -> None:
        self._send_json(status, {"ok": False, "error": {"code": code, "message": message, "status": status}})

    # ------------------------------------------------------------- routing
    def do_HEAD(self) -> None:  # noqa: N802
        self.do_GET()

    def _method_not_allowed(self) -> None:
        self._send_json(405, {"ok": False, "error": {"code": "METHOD_NOT_ALLOWED", "message": "이 API는 GET 요청만 지원합니다.", "status": 405}},
                        cache_control="no-store")

    def do_POST(self) -> None:  # noqa: N802
        self._method_not_allowed()

    def do_PUT(self) -> None:  # noqa: N802
        self._method_not_allowed()

    def do_DELETE(self) -> None:  # noqa: N802
        self._method_not_allowed()

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        query = {k: (v[0] if len(v) == 1 else v) for k, v in parse_qs(parsed.query, keep_blank_values=True).items()}
        service: RadarService = self.server.service

        try:
            if path in STATIC_FILES:
                return self._serve_static(path)
            if path == "/api/health":
                return self._send_json(200, {"ok": True, "mode": service.config.mode})
            if path == "/api/status":
                return self._send_json(200, service.status())
            if path == "/api/home":
                return self._send_json(200, service.home())
            if path == "/api/highlights":
                return self._send_json(200, service.highlights())
            if path == "/api/categories":
                return self._send_json(200, service.category_search(str(query.get("q") or "")))
            m = re.fullmatch(r"/api/categories/([^/]+)/radar", path)
            if m:
                return self._send_json(200, service.category_radar(m.group(1)))
            m = re.fullmatch(r"/api/categories/([^/]+)/playbook", path)
            if m:
                brand = str(query.get("brand") or "").strip() or None
                return self._send_json(200, service.category_playbook(m.group(1), brand))
            m = re.fullmatch(r"/api/categories/([^/]+)/versus", path)
            if m:
                brand = str(query.get("brand") or "").strip() or None
                rival = str(query.get("rival") or "").strip() or None
                return self._send_json(200, service.category_versus(m.group(1), brand, rival))
            m = re.fullmatch(r"/api/categories/([^/]+)/verify", path)
            if m:
                brand = str(query.get("brand") or "").strip() or None
                rival = str(query.get("rival") or "").strip() or None
                return self._send_json(200, service.category_verify(m.group(1), brand, rival))
            m = re.fullmatch(r"/api/categories/([^/]+)/question/([^/]+)", path)
            if m:
                return self._send_json(200, service.question_detail(m.group(1), m.group(2)))
            if path == "/api/entities/search":
                return self._send_json(200, service.entity_search(str(query.get("q") or "")))
            m = re.fullmatch(r"/api/entities/([^/]+)/radar", path)
            if m:
                return self._send_json(200, service.entity_radar(m.group(1)))
            if path.startswith("/api/"):
                return self._error(404, "NOT_FOUND", "요청한 API 경로를 찾을 수 없습니다.")
            # SPA: 알 수 없는 화면 경로는 index.html 로 (해시 라우팅을 쓰므로 보통 오지 않음)
            if "." not in path.rsplit("/", 1)[-1]:
                return self._serve_static("/")
            return self._error(404, "NOT_FOUND", "파일을 찾을 수 없습니다.")
        except ServiceError as exc:
            return self._error(exc.status, exc.code, exc.message)
        except ApiError as exc:
            status = exc.status if 400 <= exc.status < 600 else 502
            return self._error(status, exc.code, exc.user_message())
        except (BrokenPipeError, ConnectionResetError):
            return
        except Exception as exc:  # noqa: BLE001
            print(f"[error] {self.path}: {type(exc).__name__}: {exc}", flush=True)
            return self._error(500, "INTERNAL_ERROR", "서버에서 요청을 처리하지 못했습니다. 잠시 뒤 다시 시도해 주세요.")

    def _serve_static(self, path: str) -> None:
        filename, content_type = STATIC_FILES[path]
        file_path = self.server.web_dir / filename
        if not file_path.exists():
            return self._error(404, "NOT_FOUND", "정적 파일이 없습니다.")
        body = file_path.read_bytes()
        self._send_bytes(200, body, content_type, {"Cache-Control": "no-cache"})
