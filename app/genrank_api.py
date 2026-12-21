"""GenRank.com API v2 실서버 클라이언트 (표준 라이브러리만 사용).

문서: https://www.genrank.com/api/v2/docs.md
- 모든 요청에 Authorization: Bearer <GENRANK_API_KEY> 와 language=ko 를 붙인다.
- 분당 한도(기본 20건, 참가 키)를 넘지 않도록 요청 간격을 조절한다.
- 429(RATE_LIMITED) / 503(UNAVAILABLE) 은 Retry-After를 존중해 한 번만 재시도한다.
"""

from __future__ import annotations

import json
import socket
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Optional


@dataclass
class ApiError(Exception):
    status: int
    code: str
    message: str
    retry_after: Optional[int] = None

    def __str__(self) -> str:  # pragma: no cover - 로그용
        return f"GenRank API error {self.status} {self.code}: {self.message}"

    def user_message(self) -> str:
        """화면에 보여 줄 한국어 안내."""
        if self.status == 401:
            return "GenRank API 키가 없거나 만료되었습니다. 서버의 GENRANK_API_KEY 환경변수를 확인해 주세요."
        if self.status == 403:
            return "이 API 키로는 요청할 수 없는 경로입니다."
        if self.status == 404:
            return "요청한 항목을 GenRank.com 한국어 지수에서 찾을 수 없습니다."
        if self.status == 410:
            return "이 항목은 GenRank.com 지수에서 삭제되었습니다."
        if self.status == 429 and self.code == "QUOTA_EXCEEDED":
            return "오늘 또는 이번 달 API 호출 한도를 모두 사용했습니다. 저장된 캐시가 있으면 캐시를 보여 줍니다."
        if self.status == 429:
            return "GenRank API 분당 호출 한도에 걸렸습니다. 잠시 뒤 다시 시도해 주세요."
        if self.status == 503:
            return "GenRank.com 지수가 잠시 응답하지 않습니다. 저장된 캐시가 있으면 캐시를 보여 줍니다."
        if self.status == 400:
            return f"요청 값이 올바르지 않습니다. ({self.message})"
        return "GenRank.com API를 불러오지 못했습니다. 잠시 뒤 다시 시도해 주세요."


class NotModified(Exception):
    """304 Not Modified — 저장된 캐시 본문을 그대로 쓰면 된다."""

    def __init__(self, etag: Optional[str] = None) -> None:
        super().__init__("not modified")
        self.etag = etag


class RateLimiter:
    """분당 한도를 지키는 토큰 버킷. 한도 안의 짧은 버스트는 바로 보내고,
    토큰이 떨어지면 보충될 때까지 기다린다. (프로세스 안에서만 동작)"""

    def __init__(self, per_minute: int, clock=time.monotonic, sleeper=time.sleep) -> None:
        self.capacity = float(max(1, per_minute))
        self.refill_rate = self.capacity / 60.0  # 초당 토큰
        self._tokens = self.capacity
        self._last: Optional[float] = None
        self._clock = clock
        self._sleep = sleeper
        self._lock = threading.Lock()

    def acquire(self) -> None:
        with self._lock:
            now = self._clock()
            if self._last is None:
                self._last = now
            elapsed = max(0.0, now - self._last)
            self._tokens = min(self.capacity, self._tokens + elapsed * self.refill_rate)
            self._last = now
            if self._tokens < 1.0:
                wait = (1.0 - self._tokens) / self.refill_rate
                self._sleep(wait)
                now = self._clock()
                self._last = now
                self._tokens = min(self.capacity, self._tokens + wait * self.refill_rate)
            self._tokens -= 1.0


class LiveBackend:
    """실제 GenRank.com API v2 호출."""

    USER_AGENT = "GenRank-Radar/0.1 (GenRank.com contest entry; server-side)"

    def __init__(self, api_key: str, api_base: str, language: str, timeout: float,
                 rate_limit_per_minute: int, sleeper=time.sleep) -> None:
        self.api_key = api_key
        self.api_base = api_base.rstrip("/")
        self.language = language
        self.timeout = timeout
        self.limiter = RateLimiter(rate_limit_per_minute, sleeper=sleeper)
        self._sleep = sleeper

    def build_url(self, path: str, params: Optional[dict] = None) -> str:
        params = dict(params or {})
        params.setdefault("language", self.language)
        clean = {k: v for k, v in params.items() if v is not None and v != ""}
        query = urllib.parse.urlencode(clean, doseq=True)
        return f"{self.api_base}{path}?{query}" if query else f"{self.api_base}{path}"

    def get(self, path: str, params: Optional[dict] = None, etag: Optional[str] = None):
        """GET 요청. (status, body_or_None, headers)를 돌려준다.

        - 304면 (304, None, headers)
        - 실패는 ApiError
        """
        url = self.build_url(path, params)
        last_error: Optional[ApiError] = None

        for attempt in range(2):
            self.limiter.acquire()
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Accept": "application/json",
                "User-Agent": self.USER_AGENT,
            }
            if etag:
                headers["If-None-Match"] = etag

            request = urllib.request.Request(url, headers=headers, method="GET")
            try:
                with urllib.request.urlopen(request, timeout=self.timeout) as resp:
                    raw = resp.read()
                    body = json.loads(raw.decode("utf-8")) if raw else {}
                    return resp.status, body, dict(resp.headers)
            except urllib.error.HTTPError as exc:
                if exc.code == 304:
                    return 304, None, dict(exc.headers or {})
                body = None
                try:
                    raw = exc.read()
                    body = json.loads(raw.decode("utf-8")) if raw else None
                except (ValueError, OSError):
                    body = None
                code = ""
                message = ""
                if isinstance(body, dict):
                    code = str(body.get("code") or "")
                    message = str(body.get("error") or "")
                retry_after = None
                try:
                    header_val = exc.headers.get("Retry-After") if exc.headers else None
                    if header_val is not None:
                        retry_after = int(float(header_val))
                except (TypeError, ValueError):
                    retry_after = None
                error = ApiError(exc.code, code or f"HTTP_{exc.code}", message or "요청 실패", retry_after)
                last_error = error
                retryable = exc.code == 503 or (exc.code == 429 and code != "QUOTA_EXCEEDED")
                if attempt == 0 and retryable:
                    delay = retry_after if retry_after is not None else (1 if exc.code == 503 else 2)
                    self._sleep(min(max(delay, 0.5), 4.0))
                    continue
                raise error
            except (socket.timeout, TimeoutError):
                last_error = ApiError(504, "TIMEOUT", "GenRank.com 응답이 느립니다.")
                if attempt == 0:
                    self._sleep(0.5)
                    continue
                raise last_error
            except urllib.error.URLError as exc:
                reason = getattr(exc, "reason", exc)
                if isinstance(reason, (socket.timeout, TimeoutError)):
                    last_error = ApiError(504, "TIMEOUT", "GenRank.com 응답이 느립니다.")
                else:
                    last_error = ApiError(502, "NETWORK", f"GenRank.com에 연결하지 못했습니다: {reason}")
                if attempt == 0:
                    self._sleep(0.5)
                    continue
                raise last_error
            except ValueError:
                raise ApiError(502, "BAD_RESPONSE", "GenRank.com 응답을 해석하지 못했습니다.")

        if last_error:
            raise last_error
        raise ApiError(500, "UNKNOWN", "알 수 없는 오류")
