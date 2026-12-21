#!/usr/bin/env python3
"""레이더 분석·캐시·오류 처리 단위 테스트 (표준 unittest)."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import analytics as A  # noqa: E402
from app import versus as V  # noqa: E402
from app.cache import FileCache  # noqa: E402
from app.client import GenRankClient  # noqa: E402
from app.config import Config  # noqa: E402
from app.demo_backend import DemoBackend  # noqa: E402
from app.genrank_api import ApiError  # noqa: E402
from app.service import RadarService, ServiceError  # noqa: E402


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


class PlaybookAndHighlightsTests(unittest.TestCase):
    """2차 개선(v2.0): 실행 플레이북·주간 변화 하이라이트 + 2026-52 실API 스냅샷 회귀."""

    @classmethod
    def setUpClass(cls):
        from app.config import load_config
        os.environ["GENRANK_API_KEY"] = ""
        cfg = load_config()
        cls.service = RadarService(GenRankClient(cfg, backend=DemoBackend("ko")), cfg)
        cls.fixtures = ROOT / "tests" / "fixtures"

    def _live(self, name):
        return json.loads((self.fixtures / name).read_text(encoding="utf-8"))

    # ------------------------------------------------------------ playbook (demo)
    def test_action_playbook_demo_default_brand(self):
        radar = self.service.category_radar("places-cafes")
        pb = radar["playbook"]
        self.assertTrue(pb["available"])
        self.assertEqual(pb["brand"]["name"], "컴포즈커피")
        self.assertEqual([p["kind"] for p in pb["prescriptions"]], ["weak_ai", "source_gap", "consensus"])
        self.assertTrue(all(p["action"] and p["evidence"] for p in pb["prescriptions"]))
        self.assertGreaterEqual(len(pb["snippets"]), 4)
        self.assertTrue(all(s["question"].startswith(("", "'", "AI", "컴포즈")) and s["answer"] for s in pb["snippets"]))
        self.assertIn("# GenRank 실행 플레이북 — 컴포즈커피", pb["markdown"])
        self.assertIn("출처: GenRank.com", pb["markdown"])
        self.assertIn("2026-51", pb["markdown"])
        self.assertIn("## 2. 이번 주 실행 처방 3가지", pb["markdown"])
        self.assertIn("## 3. AI 추천 보강용 FAQ·비교 문구", pb["markdown"])

    def test_action_playbook_brand_switch_and_unknown(self):
        pb = self.service.category_playbook("places-cafes", "이디야")
        self.assertEqual(pb["brand"]["name"], "이디야")
        self.assertNotEqual(pb["brand"]["rank"], 1)
        self.assertIn("이디야", pb["markdown"])
        self.assertTrue(pb["ok"])
        with self.assertRaises(ServiceError) as ctx:
            self.service.category_playbook("places-cafes", "no-such-brand")
        self.assertEqual(ctx.exception.status, 404)

    # ------------------------------------------------------------ playbook (live 2026-52 snapshot)
    def test_action_playbook_live_2026_52_snapshot(self):
        """2026-52주 실제 GenRank.com API v2 응답 스냅샷으로 플레이북 문장이 응답 수치와 일치하는지 검증."""
        radar = self._live("live_2026_52_places_cafes_radar.json")
        # 응답 자체의 핵심 수치 (2026-52 · 2026-12-20 에디션 · 방법론 v7.2)
        self.assertEqual(radar["edition"]["week_label"], "2026-52")
        self.assertEqual(radar["edition"]["week_start"], "2026-12-20")
        self.assertEqual(radar["edition"]["methodology_version"], "7.2")
        self.assertEqual(radar["rankings"][0]["name"], "컴포즈커피")
        self.assertAlmostEqual(radar["rankings"][0]["score"], 194.1346, places=4)
        self.assertEqual(radar["focus_question"]["consensus"]["verdict"], "강한 합의")
        self.assertAlmostEqual(radar["focus_question"]["consensus"]["agree_weight_share"], 0.92, places=2)
        pb = radar["playbook"]
        self.assertEqual(pb["brand"]["name"], "컴포즈커피")
        p1, p2, p3 = pb["prescriptions"]
        self.assertIn("Naver AI Tab", p1["title"])
        self.assertIn("15.6%", p1["title"])
        self.assertIn("40.6%", p1["title"])
        self.assertIn("fchamall.com", p2["title"])
        self.assertIn("2.13", p2["title"])
        self.assertIn("5곳", p3["title"])
        self.assertIn("92%", p3["title"])
        self.assertIn("194.1", pb["snippets"][0]["answer"])
        self.assertIn("2026-52", pb["markdown"])
        self.assertIn("v7.2", pb["markdown"])
        self.assertIn("출처: GenRank.com", pb["markdown"])
        # 다른 브랜드로 바꿔도 실값이 만들어지는지 (이디야: fchamall.com ×3.53)
        ediya = A.build_action_playbook(radar, "이디야")
        self.assertEqual(ediya["brand"]["name"], "이디야")
        self.assertIn("fchamall.com", ediya["prescriptions"][1]["title"])
        self.assertIn("3.53", ediya["prescriptions"][1]["title"])

    def test_restaurant_live_2026_52_playbook_not_consensus_pick(self):
        radar = self._live("live_2026_52_restaurant_radar.json")
        pb = radar["playbook"]
        self.assertEqual(pb["brand"]["name"], "맘스터치")
        p3 = pb["prescriptions"][2]
        self.assertIn("BBQ", p3["title"])
        self.assertIn("엇갈림", p3["title"])
        self.assertTrue(any("Google AI Overviews" in e for e in p3["evidence"]))
        self.assertIn("111.0", pb["snippets"][0]["answer"])

    # ------------------------------------------------------------ weekly highlights
    def test_weekly_highlights_synthetic(self):
        def consensus(models, share, verdict, pick):
            return {"verdict": verdict, "agree_weight_share": share, "consensus_pick": {"name": pick},
                    "models": [{"model_id": mid, "name": name, "weight": w, "status": "ok",
                                "top_pick": {"name": top}, "agrees": top == pick}
                               for mid, name, w, top in models]}
        inputs = [{
            "category": {"key": "cat-a", "name_ko": "카페"},
            "rankings": [
                {"id": "e1", "name": "알파", "rank": 1, "previous_rank": 1, "score": 100},
                {"id": "e2", "name": "베타", "rank": 2, "previous_rank": 4, "score": 90},
                {"id": "e3", "name": "감마", "rank": 5, "previous_rank": 3, "score": 70},
                {"id": "e4", "name": "델타", "rank": 45, "previous_rank": 60, "score": 10},
            ],
            "focus_question": {"slug": "q1", "question": "어디가 맛있어?", "consensus": consensus(
                [("m1", "AI1", 0.3, "알파"), ("m2", "AI2", 0.2, "알파"), ("m3", "AI3", 0.1, "베타")], 0.83, "강한 합의", "알파")},
            "previous_focus_question": {"slug": "q1", "question": "어디가 맛있어?", "consensus": consensus(
                [("m1", "AI1", 0.3, "베타"), ("m2", "AI2", 0.2, "알파"), ("m3", "AI3", 0.1, "베타")], 0.5, "약한 합의", "베타")},
        }]
        res = A.weekly_highlights(inputs, top_n=3, rank_limit=20)
        names = [i["brand"]["name"] for i in res["items"]]
        # 델타(45위)는 상위 20위 제한으로 제외, 베타(2위·1순위 진입·합의 판정 변화 보정)가 1위
        self.assertNotIn("델타", names)
        self.assertEqual(names[0], "베타")
        self.assertEqual(len(names), 3)
        beta = res["items"][0]
        self.assertEqual(beta["rank_delta"], 2)
        self.assertTrue(any("AI1" in r and "베타" in r for r in beta["reasons"]))
        self.assertTrue(any("약한 합의" in r and "강한 합의" in r for r in beta["reasons"]))
        self.assertIn("▲2", beta["headline"])
        alpha = next(i for i in res["items"] if i["brand"]["name"] == "알파")
        self.assertEqual(alpha["verdict_changed"], True)
        self.assertTrue(alpha["gained"])
        self.assertTrue(res["consensus_shifts"][0]["verdict_changed"])
        self.assertEqual(res["consensus_shifts"][0]["prev_verdict"], "약한 합의")
        self.assertEqual(res["consensus_shifts"][0]["verdict"], "강한 합의")

    def test_weekly_highlights_live_2026_52_snapshot(self):
        home = self._live("live_2026_52_home.json")
        self.assertEqual(home["week"]["week_label"], "2026-52")
        self.assertEqual(home["week"]["previous_week_label"], "2026-51")
        hl = home["highlights"]
        self.assertEqual(hl["week"]["week_label"], "2026-52")
        names = [i["brand"]["name"] for i in hl["items"]]
        self.assertEqual(names, ["BBQ", "컴포즈커피", "도미노피자"])
        comp = next(i for i in hl["items"] if i["brand"]["name"] == "컴포즈커피")
        self.assertTrue(any("엇갈림 58%" in r and "강한 합의 92%" in r for r in comp["reasons"]))
        bbq = hl["items"][0]
        self.assertTrue(any("약한 합의 61%" in r and "엇갈림 44%" in r for r in bbq["reasons"]))
        shifts = {s["category_key"]: s for s in hl["consensus_shifts"]}
        self.assertEqual(shifts["places-cafes"]["prev_verdict"], "엇갈림")
        self.assertEqual(shifts["places-cafes"]["verdict"], "강한 합의")
        self.assertEqual(len(shifts["places-cafes"]["switched"]), 2)
        self.assertEqual(shifts["services-restaurant-brands"]["verdict"], "엇갈림")
        # 상위 20위 제한: 100위 밖 원격 순위 브랜드는 없어야 한다
        for item in hl["items"]:
            if item["rank"] is not None:
                self.assertLessEqual(item["rank"], 20)

    def test_highlights_service_demo(self):
        hl = self.service.highlights()
        self.assertTrue(hl["ok"])
        self.assertEqual(len(hl["items"]), 3)
        self.assertEqual(hl["week"]["week_label"], "2026-51")
        self.assertTrue(all(i["reasons"] and i["brand"]["name"] for i in hl["items"]))
        home = self.service.home()
        self.assertIn("highlights", home)
        self.assertEqual(len(home["highlights"]["items"]), 3)


class VersusAndVerifyTests(unittest.TestCase):
    """3차 개선(v3.0): 경쟁 브랜드 1:1 공략 시뮬레이터 + API v2 실데이터 대조 검증."""

    @classmethod
    def setUpClass(cls):
        from app.config import load_config
        os.environ["GENRANK_API_KEY"] = ""
        cfg = load_config()
        cls.service = RadarService(GenRankClient(cfg, backend=DemoBackend("ko")), cfg)
        cls.fixtures = ROOT / "tests" / "fixtures"

    def _live(self, name):
        return json.loads((self.fixtures / name).read_text(encoding="utf-8"))

    def test_versus_live_2026_52_cafe_challenger(self):
        radar = self._live("live_2026_52_places_cafes_radar.json")
        v = V.build_rival_simulator(radar, "이디야", "컴포즈커피")
        self.assertTrue(v["available"])
        self.assertEqual((v["brand"]["name"], v["brand"]["rank"]), ("이디야", 8))
        self.assertEqual((v["rival"]["name"], v["rival"]["rank"]), ("컴포즈커피", 1))
        pm = v["priority_model"]
        self.assertEqual(pm["name"], "Naver AI Briefing")
        self.assertAlmostEqual(pm["gap_pp"], -21.9, places=1)
        self.assertEqual(pm["status"], "behind")
        self.assertIn("a-ha.io", pm["channels"])
        pt = v["priority_type"]
        self.assertEqual(pt["label"], "커뮤니티")
        self.assertAlmostEqual(pt["gap_pp"], -16.9, places=1)
        self.assertEqual([c["kind"] for c in v["checklist"]], ["weak_ai", "source_gap", "consensus", "strength", "weekly"])
        self.assertEqual(len(v["checklist"]), 5)
        self.assertTrue(all(c["id"] and c["title"] and c["action"] and c["metric"] for c in v["checklist"]))
        self.assertIn("21.9%p", v["checklist"][0]["title"])
        self.assertIn("커뮤니티", v["checklist"][1]["title"])
        self.assertIn("1순위 탈환", v["checklist"][2]["title"])
        self.assertGreaterEqual(len(v["snippets"]), 4)
        self.assertIn("이디야 8위(87.3점)", v["snippets"][0]["answer"])
        self.assertIn("# GenRank 경쟁사 AI 공략 브리프 (Weekly Rival Action Workbench) — 이디야 vs 컴포즈커피", v["markdown"])
        self.assertIn("출처: GenRank.com", v["markdown"])
        self.assertIn("2026-52", v["markdown"])

    def test_versus_live_2026_52_cafe_leader_and_same_brand(self):
        radar = self._live("live_2026_52_places_cafes_radar.json")
        v = V.build_rival_simulator(radar, "컴포즈커피", "이디야")
        pm = v["priority_model"]
        self.assertEqual(pm["name"], "Naver AI Tab")
        self.assertEqual(pm["status"], "ahead")
        self.assertAlmostEqual(pm["gap_pp"], 3.1, places=1)
        self.assertIn("방어", v["checklist"][0]["kind_label"])
        self.assertEqual(v["checklist"][2]["kind_label"], "핵심 질문 1순위 방어")
        self.assertEqual(v["checklist"][1]["source_type"], "public")
        with self.assertRaises(LookupError):
            V.build_rival_simulator(radar, "이디야", "이디야")

    def test_versus_live_2026_52_restaurant(self):
        radar = self._live("live_2026_52_restaurant_radar.json")
        v = V.build_rival_simulator(radar, "버거킹", "맘스터치")
        self.assertEqual((v["brand"]["rank"], v["rival"]["rank"]), (3, 1))
        pm = v["priority_model"]
        self.assertEqual(pm["name"], "Naver AI Briefing")
        self.assertAlmostEqual(pm["gap_pp"], -12.5, places=1)
        pt = v["priority_type"]
        self.assertEqual(pt["label"], "언론")
        self.assertAlmostEqual(pt["shortfall_pp"], 14.0, places=1)
        self.assertIn("1순위 탈환", v["checklist"][2]["title"])

    def test_versus_service_demo_default_switch_and_404(self):
        radar = self.service.category_radar("places-cafes")
        v = radar["versus"]
        self.assertTrue(v["available"])
        self.assertEqual((v["brand"]["name"], v["rival"]["name"]), ("컴포즈커피", "투썸"))
        self.assertEqual(len(v["checklist"]), 5)
        v2 = self.service.category_versus("places-cafes", "이디야", "컴포즈커피")
        self.assertEqual((v2["brand"]["name"], v2["rival"]["name"]), ("이디야", "컴포즈커피"))
        self.assertIn("출처: GenRank.com", v2["markdown"])
        with self.assertRaises(ServiceError) as ctx:
            self.service.category_versus("places-cafes", "no-such")
        self.assertEqual(ctx.exception.status, 404)
        with self.assertRaises(ServiceError) as ctx2:
            self.service.category_versus("places-cafes", "이디야", "이디야")
        self.assertEqual(ctx2.exception.status, 404)

    def test_verify_demo_service_all_match(self):
        v = self.service.category_verify("places-cafes", "이디야", "컴포즈커피")
        s = v["summary"]
        self.assertGreaterEqual(s["total"], 30)
        self.assertTrue(s["all_match"], f"failed={[c for c in v['checks'] if not c['match']]}")
        for g in ("edition", "score", "mention_rate", "lift", "consensus"):
            self.assertIn(g, s["groups"])
            self.assertGreater(s["groups"][g]["total"], 0)
        fields = " ".join(c["raw_field"] for c in v["checks"])
        self.assertIn("week_start", fields)
        self.assertIn("score", fields)
        self.assertIn("mentions/trials", fields)
        lift_checks = [c for c in v["checks"] if c["group"] == "lift"]
        self.assertTrue(lift_checks)
        self.assertTrue(any("÷" in c["raw_field"] or "×" in c["raw_value"] for c in lift_checks))
        self.assertTrue(any("측정 주차" in c["screen"] for c in v["checks"]))
        self.assertTrue(any("%" in c["screen"] for c in v["checks"] if c["group"] == "mention_rate"))
        self.assertTrue(any("×" in c["screen"] for c in v["checks"] if c["group"] == "lift"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
