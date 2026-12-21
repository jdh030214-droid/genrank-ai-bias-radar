"""파일 기반 응답 캐시.

GenRank.com API 호출 한도(분당 10/20건, 하루 100/1,000건, 한 달 1,000/10,000건)를
아끼기 위해 모든 API 응답을 cache/api/ 아래 JSON 파일로 저장한다.

- 신선한 캐시(TTL 이내)는 그대로 사용
- TTL이 지나면 ETag(If-None-Match)로 조건부 요청 → 304면 파일만 갱신
- 상류 API 오류(429/503/타임아웃) 시 보관 중인 이전 응답을 'stale' 표시와 함께 반환
"""

from __future__ import annotations

import hashlib
import json
import os
import threading
import time
from pathlib import Path
from typing import Any, Callable, Optional


class FileCache:
    def __init__(self, cache_dir: Path, clock: Callable[[], float] = time.time) -> None:
        self.api_dir = Path(cache_dir) / "api"
        self.api_dir.mkdir(parents=True, exist_ok=True)
        self._clock = clock
        self._lock = threading.Lock()

    @staticmethod
    def _key_hash(key: str) -> str:
        return hashlib.sha256(key.encode("utf-8")).hexdigest()[:32]

    def path_for(self, key: str) -> Path:
        return self.api_dir / f"{self._key_hash(key)}.json"

    def get(self, key: str) -> Optional[dict]:
        path = self.path_for(key)
        if not path.exists():
            return None
        try:
            with path.open("r", encoding="utf-8") as fh:
                entry = json.load(fh)
        except (OSError, ValueError):
            return None
        if not isinstance(entry, dict) or "body" not in entry:
            return None
        if entry.get("key") != key:
            return None
        return entry

    def set(self, key: str, body: Any, etag: Optional[str] = None, path_hint: str = "") -> dict:
        entry = {
            "key": key,
            "path": path_hint,
            "etag": etag,
            "stored_at": self._clock(),
            "body": body,
        }
        self._write(key, entry)
        return entry

    def touch(self, key: str, etag: Optional[str] = None) -> Optional[dict]:
        """304 Not Modified 응답 시 저장 시각만 갱신한다."""
        with self._lock:
            entry = self.get(key)
            if entry is None:
                return None
            entry["stored_at"] = self._clock()
            if etag:
                entry["etag"] = etag
            self._write(key, entry)
            return entry

    def age(self, entry: dict) -> float:
        try:
            return max(0.0, self._clock() - float(entry.get("stored_at", 0)))
        except (TypeError, ValueError):
            return float("inf")

    def clear(self) -> int:
        removed = 0
        for path in self.api_dir.glob("*.json"):
            try:
                path.unlink()
                removed += 1
            except OSError:
                pass
        return removed

    def _write(self, key: str, entry: dict) -> None:
        path = self.path_for(key)
        tmp = path.with_suffix(f".{os.getpid()}.{threading.get_ident()}.tmp")
        tmp.write_text(json.dumps(entry, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, path)
