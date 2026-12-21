"""환경 설정 로더.

민감한 값(GENRANK_API_KEY)은 환경변수 또는 로컬 .env 파일에서만 읽는다.
코드·저장소·브라우저 응답 어디에도 키 값을 노출하지 않는다.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
WEB_DIR = BASE_DIR / "web"
CACHE_DIR = BASE_DIR / "cache"


def load_dotenv(path: Path) -> None:
    """아주 단순한 .env 파서. 이미 설정된 환경변수는 덮어쓰지 않는다."""
    if not path.exists():
        return
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return
    for raw in lines:
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def _int_env(name: str, default: int, minimum: int = 0, maximum: int = 10**9) -> int:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    try:
        value = int(float(raw))
    except ValueError:
        return default
    return max(minimum, min(maximum, value))


def _float_env(name: str, default: float, minimum: float = 0.5, maximum: float = 60.0) -> float:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    try:
        value = float(raw)
    except ValueError:
        return default
    return max(minimum, min(maximum, value))


@dataclass(frozen=True)
class Config:
    host: str
    port: int
    api_key: str
    api_base: str
    language: str
    cache_dir: Path
    web_dir: Path
    cache_ttl_seconds: int
    runs_ttl_seconds: int
    upstream_timeout: float
    rate_limit_per_minute: int
    stale_max_age_seconds: int

    @property
    def demo_mode(self) -> bool:
        return not self.api_key

    @property
    def mode(self) -> str:
        return "demo" if self.demo_mode else "live"


def load_config() -> Config:
    load_dotenv(BASE_DIR / ".env")

    api_key = os.environ.get("GENRANK_API_KEY", "").strip()
    if api_key.lower() in {"none", "null", "your_key_here", "changeme"}:
        api_key = ""

    ttl_minutes = _int_env("CACHE_TTL_MINUTES", 720, minimum=1, maximum=60 * 24 * 7)
    runs_ttl = _int_env("RUNS_CACHE_TTL_SECONDS", 600, minimum=10, maximum=3600)

    return Config(
        host=os.environ.get("HOST", "0.0.0.0").strip() or "0.0.0.0",
        port=_int_env("PORT", 8787, minimum=1, maximum=65535),
        api_key=api_key,
        api_base=os.environ.get("GENRANK_API_BASE", "https://www.genrank.com/api/v2").rstrip("/"),
        language=os.environ.get("GENRANK_LANGUAGE", "ko").strip() or "ko",
        cache_dir=CACHE_DIR,
        web_dir=WEB_DIR,
        cache_ttl_seconds=ttl_minutes * 60,
        runs_ttl_seconds=runs_ttl,
        upstream_timeout=_float_env("UPSTREAM_TIMEOUT_SECONDS", 6.0, minimum=1.0, maximum=30.0),
        rate_limit_per_minute=_int_env("GENRANK_RATE_LIMIT_PER_MINUTE", 20, minimum=1, maximum=120),
        stale_max_age_seconds=_int_env("STALE_MAX_AGE_HOURS", 24 * 14, minimum=1, maximum=24 * 60) * 3600,
    )
