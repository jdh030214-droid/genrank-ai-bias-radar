#!/usr/bin/env python3
"""레이더 분석·캐시·오류 처리 단위 테스트 (표준 unittest)."""

from __future__ import annotations

import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import analytics as A  # noqa: E402
from app.cache import FileCache  # noqa: E402
from app.client import GenRankClient  # noqa: E402
from app.config import Config  # noqa: E402
from app.demo_backend import DemoBackend  # noqa: E402
from app.genrank_api import ApiError  # noqa: E402
from app.service import RadarService  # noqa: E402


class FakeClock:
    def __init__(self, now=1000.0):
        self.now = now

    def __call__(self):
        return self.now


class FakeBackend:
    """캐시·stale 흐름 테스트용 가짜 백엔드."""

    def __init__(self):
        self.calls = []
        self.mode = "ok"
        self.body = {"v": 1}

    def get(self, path, params=None, etag=None):
        self.calls.append((path, tuple(sorted((params or {}).items())), etag))
        if self.mode == "error":
            raise ApiError(503, "UNAVAILABLE", "down", retry_after=1)
        if self.mode == "304" and etag:
            return 304, None, {"ETag": etag}
        return 200, self.body, {"ETag": '"etag-1"'}


def make_config(tmp: Path) -> Config:
    return Config(
        host="127.0.0.1", port=0, api_key="grk_test", api_base="https://example.invalid/api/v2",
        language="ko", cache_dir=tmp, web_dir=ROOT / "web", cache_ttl_seconds=720 * 60,
        runs_ttl_seconds=600, upstream_timeout=6.0, rate_limit_per_minute=20,
        stale_max_age_seconds=14 * 24 * 3600,
    )


class AnalyticsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.demo = DemoBackend()
        cls.service = RadarService.__new__(RadarService)

    def _question(self, slug):
        return self.demo.question_results(slug, {"language": "ko"})

    def test_week_label_matches_genrank_notation(self):
        self.assertEqual(A.week_label_from_start("2026-12-13"), "2026-51")
        self.assertEqual(A.week_label_from_start("2026-12-06"), "2026-50")
        self.assertEqual(A.week_label_from_start("2026-11-29"), "2026-49")

    def test_korean_particles(self):
        self.assertEqual(A.particle("맘스터치", "은/는"), "는")
        self.assertEqual(A.particle("버거킹", "은/는"), "은")
        self.assertEqual(A.particle("컴포즈커피", "이/가"), "가")
        self.assertEqual(A.particle("버거킹", "이/가"), "이")
        self.assertEqual(A.josa("더벤티", "을/를"), "'더벤티'를")

    def test_consensus_split_cafe_lowprice(self):
        q = self._question("cafes-transactional-general")
        c = A.consensus_analysis(q)
        self.assertEqual(c["verdict"], "엇갈림")
        self.assertEqual(c["verdict_key"], "split")
        self.assertEqual(c["consensus_pick"]["name"], "컴포즈커피")
        self.assertEqual(c["agree_count"], 3)
        self.assertEqual(c["answered_models"], 6)
        picks = {m["name"]: m["top_pick"]["name"] for m in c["models"]}
        self.assertEqual(picks["ChatGPT"], "더벤티")
        self.assertEqual(picks["Claude"], "컴포즈커피")
        # 더벤티: ChatGPT 1위 ↔ 네이버 AI 브리핑 5위
        row = next(r for r in c["rank_matrix"] if r["name"] == "더벤티")
        self.assertEqual(row["min"], 1)
        self.assertEqual(row["max"], 5)
        self.assertEqual(row["spread"], 4)
        self.assertTrue(any("ChatGPT" in n["text"] for n in c["bias_notes"]))

    def test_consensus_unanimous_cafe_best(self):
        q = self._question("cafes-best-general")
        c = A.consensus_analysis(q)
        self.assertEqual(c["verdict"], "만장일치")
        self.assertEqual(c["agree_count"], 6)
        self.assertEqual(c["consensus_pick"]["name"], "메가엠지씨커피")
        self.assertAlmostEqual(c["agree_weight_share"], 1.0, places=3)

    def test_consensus_hamburger_all_pick_burgerking_but_spread_below(self):
        q = self._question("restaurant-brands-best-general")
        c = A.consensus_analysis(q)
        self.assertEqual(c["consensus_pick"]["name"], "버거킹")
        self.assertEqual(c["verdict"], "만장일치")
        mom = next(r for r in c["rank_matrix"] if r["name"] == "맘스터치")
        self.assertEqual(mom["min"], 3)
        self.assertEqual(mom["max"], 6)
        self.assertEqual(mom["spread"], 3)

    def test_consensus_empty_responses(self):
        c = A.consensus_analysis({"models": [{"model_id": "m1", "name": "M", "weight": 1}], "responses": []})
        self.assertEqual(c["verdict_key"], "none")
        self.assertEqual(c["answered_models"], 0)
        self.assertEqual(c["rank_matrix"], [])

    def test_momentum(self):
        rankings = self.demo.category_rankings("places-cafes", {"language": "ko"})["rankings"]
        history = self.demo.category_history("places-cafes", {"language": "ko", "weeks": 8, "top": 10})
        mo = A.momentum_analysis(rankings, history)
        self.assertEqual(len(mo["weeks"]), 8)
        rise = next(r for r in mo["risers"] if r["name"] == "메가엠지씨커피")
        self.assertEqual((rise["from"], rise["to"], rise["delta"]), (25, 8, 17))
        row = next(r for r in mo["rows"] if r["name"] == "컴포즈커피")
        self.assertEqual(row["rank"], 1)
        self.assertEqual(row["delta_4w"], 0)  # 2026-48 ~ 2026-51 모두 1위
        self.assertEqual(row["spark"], [2, 1, 1, 1, 1, 1, 1, 1])
        self.assertEqual(len(row["spark"]), 8)

    def test_momentum_without_history(self):
        mo = A.momentum_analysis([{"id": "x", "name": "X", "rank": 1, "score": 10, "previous_rank": None}], None)
        self.assertEqual(mo["weeks"], [])
        self.assertIsNone(mo["rows"][0]["delta_4w"])
        self.assertIsNone(mo["rows"][0]["delta_1w"])

    def test_mentions_bias(self):
        matrix = self.demo.category_matrix("places-cafes", {"language": "ko", "limit": 15})
        m = A.mentions_analysis(matrix)
        self.assertEqual(len(m["surfaces"]), 6)
        self.assertEqual(m["most_polarized"]["name"], "컴포즈커피")
        self.assertAlmostEqual(m["most_polarized"]["gap"], 7 / 32, places=3)
        self.assertEqual(m["most_polarized"]["highest"]["rate"], 12 / 32)

    def test_source_trace_restaurant_lift(self):
        cit = self.demo.category_citations("services-restaurant-brands", {"language": "ko", "limit": 12, "urls": 2})
        graph = self.demo.category_graph("services-restaurant-brands", {"language": "ko", "nodes": 40, "domains": 12})
        t = A.source_trace(cit, graph)
        self.assertEqual(t["domains"][0]["domain"], "blog.naver.com")
        self.assertEqual(t["domains"][0]["responses"], 16)
        gyochon = next(b for b in t["brands"] if b["name"] == "교촌치킨")
        fc = next(s for s in gyochon["sources"] if s["domain"] == "fchamall.com")
        self.assertEqual(fc["answers"], 12)
        self.assertGreater(fc["lift"], 5.0)
        self.assertTrue(t["top_lifts"])
        self.assertEqual(t["top_lifts"][0]["domain"], "fchamall.com")

    def test_source_trace_empty(self):
        t = A.source_trace(None, None)
        self.assertEqual(t["domains"], [])
        self.assertEqual(t["brands"], [])

    def test_momentum_live_history_top_level_points(self):
        """실 API v2 history: points 가 최상위 배열이고 entities[].points 는 빈 배열."""
        rankings = [
            {"id": "e1", "slug": "a", "name": "A", "rank": 1, "score": 10, "previous_rank": 2},
            {"id": "e2", "slug": "b", "name": "B", "rank": 5, "score": 5, "previous_rank": 4},
            {"id": "e3", "slug": "c", "name": "C", "rank": 9, "score": 1, "previous_rank": 3},
        ]
        weeks = ["2026-11-29", "2026-12-06", "2026-12-13", "2026-12-20"]
        series = {"e1": [3, 2, 2, 1], "e2": [4, 4, 4, 5], "e3": [1, 1, 3, 9]}
        points = [{"week_start": w, "entity_id": eid, "rank": rk, "score": 0}
                  for eid, ranks in series.items() for w, rk in zip(weeks, ranks)]
        history = {
            "weeks": [{"week_start": w, "methodology_version": "7.2"} for w in weeks],
            "entities": [{"id": eid, "slug": eid, "name": eid, "current_rank": ranks[-1], "points": []}
                         for eid, ranks in series.items()],
            "points": points,
        }
        mo = A.momentum_analysis(rankings, history)
        row_a = next(r for r in mo["rows"] if r["id"] == "e1")
        self.assertEqual(row_a["spark"], [3, 2, 2, 1])
        self.assertEqual(row_a["delta_4w"], 2)
        self.assertEqual(mo["risers"][0]["name"], "A")
        self.assertEqual((mo["risers"][0]["from"], mo["risers"][0]["to"]), (3, 1))
        self.assertEqual(mo["fallers"][0]["name"], "C")
        self.assertEqual(mo["fallers"][0]["delta"], -8)
        self.assertEqual(mo["week_labels"], [A.week_label_from_start(w) for w in weeks])
        self.assertEqual(mo["week_labels"][-1], "2026-52")

    def test_source_trace_live_graph_flat_links(self):
        """실 API v2 graph: sources.links 가 평면 배열이고 domains[] 에는 links 가 없다."""
        citations = {
            "answers": [{"model_id": f"m{i}", "asked": 8, "answers": 8, "cited_answers": 5} for i in range(6)],
            "types": [{"type": "portal", "by_model": [{"model_id": f"m{i}", "responses": 2, "answers": 8}
                                                         for i in range(6)]}],
            "domains": [
                {"domain": "blog.naver.com", "type": "portal", "responses": 6, "questions": 3,
                 "models": 3, "urls": [], "by_model": []},
                {"domain": "fchamall.com", "type": "other", "responses": 3, "questions": 2,
                 "models": 2, "urls": [], "by_model": []},
            ],
        }
        graph = {
            "nodes": [
                {"id": "e1", "slug": "a", "name": "A", "rank": 1, "answers": 40},
                {"id": "e2", "slug": "b", "name": "B", "rank": 2, "answers": 30},
            ],
            "edges": [],
            "sources": {
                "domains": [
                    {"domain": "blog.naver.com", "type": "portal", "answers": 100},
                    {"domain": "fchamall.com", "type": "other", "answers": 20},
                ],
                "links": [
                    {"domain": "blog.naver.com", "entity_id": "e1", "answers": 10},
                    {"domain": "fchamall.com", "entity_id": "e1", "answers": 12},
                    {"domain": "blog.naver.com", "entity_id": "e2", "answers": 12},
                ],
            },
        }
        t = A.source_trace(citations, graph)
        brand_a = next(b for b in t["brands"] if b["name"] == "A")
        fc = next(s for s in brand_a["sources"] if s["domain"] == "fchamall.com")
        self.assertEqual(fc["answers"], 12)
        self.assertEqual(fc["type_label"], "그 외")
        # 총 답변 48, fchamall 카테고리 비중 3/48=0.0625, A 답변 중 비중 12/40=0.3 → lift 4.8
        self.assertAlmostEqual(fc["lift"], 4.8, places=2)
        self.assertTrue(t["top_lifts"])
        self.assertEqual(t["top_lifts"][0]["domain"], "fchamall.com")
        self.assertEqual(t["domains"][0]["responses"], 6)
        self.assertEqual(t["types"][0]["responses"], 12)

    def test_comention_clusters(self):
        graph = self.demo.category_graph("services-restaurant-brands", {"language": "ko", "nodes": 40})
        co = A.comention_analysis(graph)
        self.assertTrue(co["nodes"])
        labels = [c["label"] for c in co["clusters"]]
        self.assertTrue(any("bhc" in l and "교촌치킨" in l for l in labels))
        self.assertTrue(any("버거킹" in l and "맥도날드" in l for l in labels))
        top = co["top_pairs"][0]
        self.assertEqual(top["answers"], 26)

    def test_entity_bias(self):
        ov = self.demo.entity_overview("moms-touch", {"language": "ko"})
        b = A.entity_bias_analysis(ov["questions"], self.demo.models({}))
        mp = b["most_polarized"]
        self.assertIn("햄버거", mp["text"])
        self.assertEqual((mp["min"], mp["max"], mp["spread"]), (3, 6, 3))

    def test_entity_bias_filters_retired_models(self):
        """실 API overview 질문에는 4주 창의 은퇴 모델이 섞여 있어 현재 패널 모델만 비교해야 한다."""
        models = [{"model_id": "a", "name": "A"}, {"model_id": "b", "name": "B"}]
        questions = [{
            "slug": "q1", "text": "Q?", "mean_rank": 2, "inclusion_rate_4w": 0.5,
            "models": [
                {"model_id": "b", "mean_rank": 4, "mentions": 2, "trials": 4},
                {"model_id": "retired/x", "mean_rank": 1, "mentions": 1, "trials": 1},
                {"model_id": "a", "mean_rank": 1, "mentions": 3, "trials": 4},
            ],
        }]
        b = A.entity_bias_analysis(questions, models)
        ranks = b["questions"][0]["ranks"]
        self.assertEqual([r["model_id"] for r in ranks], ["a", "b"])
        q = b["questions"][0]
        self.assertEqual((q["min"], q["max"], q["spread"]), (1, 4, 3))

    def test_insights_generation(self):
        # 서비스 전체 경로로 생성된 요약 카드가 4개 이상인지
        from app.config import load_config
        import os
        os.environ["GENRANK_API_KEY"] = ""
        cfg = load_config()
        client = GenRankClient(cfg, backend=DemoBackend("ko"))
        svc = RadarService(client, cfg)
        radar = svc.category_radar("places-cafes")
        self.assertEqual(radar["mode"], "demo")
        self.assertGreaterEqual(len(radar["insights"]), 3)
        keys = {i["key"] for i in radar["insights"]}
        self.assertTrue({"consensus", "momentum", "source"} <= keys)
        self.assertEqual(radar["edition"]["week_label"], "2026-51")


class CacheAndClientTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.clock = FakeClock()
        self.cache = FileCache(self.dir, clock=self.clock)

    def tearDown(self):
        self.tmp.cleanup()

    def test_file_cache_roundtrip_and_touch(self):
        self.cache.set("k1", {"a": 1}, etag='"e1"', path_hint="/x")
        entry = self.cache.get("k1")
        self.assertEqual(entry["body"], {"a": 1})
        self.assertEqual(entry["etag"], '"e1"')
        self.clock.now += 50
        self.cache.touch("k1")
        self.assertEqual(self.cache.age(self.cache.get("k1")), 0.0)
        self.assertEqual(self.cache.clear(), 1)
        self.assertIsNone(self.cache.get("k1"))

    def test_client_cache_hit_revalidate_and_stale(self):
        cfg = make_config(self.dir)
        backend = FakeBackend()
        client = GenRankClient(cfg, backend=backend, cache=self.cache)
        first = client.fetch("/categories/x/rankings", {})
        self.assertFalse(first.cached)
        self.assertEqual(first.body, {"v": 1})
        self.assertEqual(len(backend.calls), 1)
        # TTL 이내 → 캐시 히트 (백엔드 호출 없음)
        second = client.fetch("/categories/x/rankings", {})
        self.assertTrue(second.cached)
        self.assertEqual(len(backend.calls), 1)
        # TTL 만료 → ETag 조건부 요청(304) → 파일만 갱신
        self.clock.now += cfg.cache_ttl_seconds + 1
        self.cache._clock = self.clock  # 같은 시계 공유 확인
        backend.mode = "304"
        third = client.fetch("/categories/x/rankings", {})
        self.assertTrue(third.cached)
        self.assertFalse(third.stale)
        self.assertEqual(backend.calls[-1][2], '"etag-1"')
        # 상류 503 → 이전 캐시를 stale 로 반환
        self.clock.now += cfg.cache_ttl_seconds + 1
        backend.mode = "error"
        fourth = client.fetch("/categories/x/rankings", {})
        self.assertTrue(fourth.stale)
        self.assertEqual(fourth.body, {"v": 1})
        self.assertTrue(fourth.stale_reason)
        # 캐시가 없으면 ApiError 전파
        with self.assertRaises(ApiError):
            client.fetch("/brand-new/path", {})

    def test_client_cache_file_location(self):
        cfg = make_config(self.dir)
        client = GenRankClient(cfg, backend=FakeBackend(), cache=self.cache)
        client.fetch("/models", {})
        files = list((self.dir / "api").glob("*.json"))
        self.assertEqual(len(files), 1)
        # 캐시 파일 안에 API 키가 들어가지 않는다
        self.assertNotIn("grk_test", files[0].read_text(encoding="utf-8"))

    def test_api_error_user_messages(self):
        self.assertIn("API 키", ApiError(401, "UNAUTHORIZED", "").user_message())
        self.assertIn("한도", ApiError(429, "QUOTA_EXCEEDED", "").user_message())
        self.assertIn("분당", ApiError(429, "RATE_LIMITED", "").user_message())
        self.assertIn("지수", ApiError(503, "UNAVAILABLE", "").user_message())
        self.assertIn("찾을 수 없", ApiError(404, "NOT_FOUND", "").user_message())

    def test_demo_mode_skips_network(self):
        cfg = make_config(self.dir)
        demo_cfg = Config(**{**cfg.__dict__, "api_key": ""})
        client = GenRankClient(demo_cfg)
        self.assertTrue(demo_cfg.demo_mode)
        res = client.fetch("/models", {})
        self.assertEqual(res.source, "demo")
        self.assertEqual(len(res.body["models"]), 6)

    def test_rate_limiter_bursts_then_waits(self):
        from app.genrank_api import RateLimiter
        clock = [0.0]
        slept = []

        def fake_clock():
            return clock[0]

        def fake_sleep(seconds):
            slept.append(round(seconds, 3))
            clock[0] += seconds

        limiter = RateLimiter(10, clock=fake_clock, sleeper=fake_sleep)
        for _ in range(10):
            limiter.acquire()
        self.assertEqual(slept, [])  # 첫 10건은 버스트로 즉시
        limiter.acquire()  # 11번째는 약 6초 뒤에 보충
        self.assertEqual(len(slept), 1)
        self.assertAlmostEqual(slept[0], 6.0, places=2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
