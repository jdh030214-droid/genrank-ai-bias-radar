#!/usr/bin/env python3
"""GenRank 경쟁사 AI 공략 워크벤치 (Weekly Rival Action Workbench) — 로컬 실행 진입점.

실행:
    python3 server.py
환경변수:
    GENRANK_API_KEY   GenRank.com API v2 키 (없으면 2026-51주 공개 데이터 기반 데모 모드)
    PORT              기본 8787
표준 라이브러리만 사용하므로 별도 설치가 필요 없습니다.
"""

from __future__ import annotations

import os
import signal
import sys
import threading

from app.client import GenRankClient
from app.config import load_config
from app.service import RadarService
from app.web import RadarHTTPServer


def main() -> int:
    config = load_config()
    client = GenRankClient(config)
    service = RadarService(client, config)
    server = RadarHTTPServer((config.host, config.port), service, config.web_dir)

    def _shutdown(signum, _frame):
        print("\n서버를 종료합니다.", flush=True)
        threading.Thread(target=server.shutdown, daemon=True).start()

    signal.signal(signal.SIGTERM, _shutdown)
    signal.signal(signal.SIGINT, _shutdown)

    mode_label = "데모 모드 (GENRANK_API_KEY 미설정)" if config.demo_mode else "실API 모드 (GENRANK_API_KEY 사용)"
    print("=" * 62)
    print("  GenRank 경쟁사 AI 공략 워크벤치 (Weekly Rival Action Workbench)")
    print(f"  모드   : {mode_label}")
    print(f"  주소   : http://localhost:{config.port}")
    print(f"  캐시   : {config.cache_dir / 'api'}")
    print(f"  한도   : 분당 {config.rate_limit_per_minute}건 · 캐시 TTL {config.cache_ttl_seconds // 60}분")
    print("=" * 62, flush=True)

    try:
        server.serve_forever(poll_interval=0.25)
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
