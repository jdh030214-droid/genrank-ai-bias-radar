"""캐시 + 실API/데모 백엔드를 묶은 GenRank 데이터 클라이언트."""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from typing import Any, Optional

from .cache import FileCache
from .config import Config
from .genrank_api import ApiError, LiveBackend, NotModified


@dataclass
class Fetched:
    body: Any
    cached: bool = False
    stale: bool = False
    stale_reason: str = ""
    stored_at: Optional[float] = None
    source: str = field(default="live")  # live | demo


class GenRankClient:
    def __init__(self, config: Config, backend=None, cache: Optional[FileCache] = None) -> None:
        self.config = config
        self.demo_mode = config.demo_mode
        self.cache = cache or FileCache(config.cache_dir)
        if backend is not None:
            self.backend = backend
        elif self.demo_mode:
            from .demo_backend import DemoBackend
            self.backend = DemoBackend(language=config.language)
        else:
            self.backend = LiveBackend(
                api_key=config.api_key,
                api_base=config.api_base,
                language=config.language,
                timeout=config.upstream_timeout,
                rate_limit_per_minute=config.rate_limit_per_minute,
            )
        self._locks: dict[str, threading.Lock] = {}
        self._locks_guard = threading.Lock()
        self.stats = {"hits": 0, "misses": 0, "stale": 0, "errors": 0, "demo": 0}

    def _key_lock(self, key: str) -> threading.Lock:
        with self._locks_guard:
            lock = self._locks.get(key)
            if lock is None:
                lock = threading.Lock()
                self._locks[key] = lock
            return lock

    @staticmethod
    def cache_key(path: str, params: Optional[dict]) -> str:
        items = sorted((params or {}).items())
        query = "&".join(f"{k}={v}" for k, v in items)
        return f"{path}|{query}"

    def _ttl_for(self, path: str) -> int:
        if path == "/runs":
            return self.config.runs_ttl_seconds
        if path == "/categories":
            return max(self.config.cache_ttl_seconds, 24 * 3600)
        return self.config.cache_ttl_seconds

    def fetch(self, path: str, params: Optional[dict] = None, allow_stale: bool = True) -> Fetched:
        params = dict(params or {})
        params.setdefault("language", self.config.language)

        if self.demo_mode:
            self.stats["demo"] += 1
            body = self.backend.get(path, params)
            return Fetched(body=body, cached=False, stale=False, source="demo")

        key = self.cache_key(path, params)
        lock = self._key_lock(key)
        with lock:
            entry = self.cache.get(key)
            now = time.time()
            ttl = self._ttl_for(path)

            if entry is not None and self.cache.age(entry) <= ttl:
                self.stats["hits"] += 1
                return Fetched(body=entry["body"], cached=True, stored_at=entry.get("stored_at"), source="live")

            etag = entry.get("etag") if entry else None
            try:
                status, body, headers = self.backend.get(path, params, etag=etag)
                if status == 304 and entry is not None:
                    updated = self.cache.touch(key, etag=headers.get("ETag") or etag)
                    self.stats["hits"] += 1
                    return Fetched(body=(updated or entry)["body"], cached=True,
                                   stored_at=(updated or entry).get("stored_at"), source="live")
                if status == 304:
                    raise ApiError(304, "NOT_MODIFIED", "캐시 본문이 없습니다.")
                self.stats["misses"] += 1
                saved = self.cache.set(key, body, etag=headers.get("ETag"), path_hint=path)
                return Fetched(body=saved["body"], cached=False, stored_at=saved.get("stored_at"), source="live")
            except ApiError as exc:
                self.stats["errors"] += 1
                if entry is not None and allow_stale and self.cache.age(entry) <= self.config.stale_max_age_seconds:
                    self.stats["stale"] += 1
                    return Fetched(body=entry["body"], cached=True, stale=True,
                                   stale_reason=exc.user_message(), stored_at=entry.get("stored_at"), source="live")
                raise
