"""레이더 서비스 계층 — 여러 GenRank API 응답을 엮어 화면용 페이로드를 만든다."""

from __future__ import annotations

from typing import Any, Optional

from . import analytics as A
from . import versus as V
from .client import Fetched, GenRankClient
from .config import Config
from .genrank_api import ApiError

ATTRIBUTION = "출처: GenRank.com"
PREFERRED_FOCUS = {
    "places-cafes": "cafes-transactional-general",
    "services-restaurant-brands": "restaurant-brands-best-general",
}
SAMPLE_CATEGORY_KEYS = ["places-cafes", "services-restaurant-brands"]


class ServiceError(Exception):
    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


def _as_list(value: Any) -> list:
    return value if isinstance(value, list) else []


def _as_dict(value: Any) -> dict:
    return value if isinstance(value, dict) else {}


class RadarService:
    def __init__(self, client: GenRankClient, config: Config) -> None:
        self.client = client
        self.config = config

    # ------------------------------------------------------------------ util
    def _safe_fetch(self, path: str, params: Optional[dict] = None,
                    partial: Optional[list] = None, section: str = "") -> Optional[Fetched]:
        try:
            fetched = self.client.fetch(path, params)
            if fetched.stale and partial is not None:
                partial.append({
                    "section": section or path,
                    "message": (fetched.stale_reason or "상류 API가 응답하지 않아 이전 캐시를 표시합니다.")
                               + " (이전 응답 캐시)",
                    "stale": True,
                })
            return fetched
        except ApiError as exc:
            if partial is not None:
                partial.append({
                    "section": section or path,
                    "message": exc.user_message(),
                    "code": exc.code,
                    "status": exc.status,
                    "stale": False,
                })
            return None
        except Exception as exc:  # noqa: BLE001 - 섹션 하나가 실패해도 화면 전체는 살린다
            if partial is not None:
                partial.append({"section": section or path, "message": f"데이터를 읽지 못했습니다: {exc}", "stale": False})
            return None

    def _models_list(self, partial: Optional[list] = None, section: str = "models") -> list[dict]:
        fetched = self._safe_fetch("/models", partial=partial, section=section)
        models = _as_list(_as_dict(fetched.body).get("models") if fetched else None)
        out = []
        for m in models:
            if not isinstance(m, dict):
                continue
            out.append({
                "model_id": m.get("model_id"), "name": m.get("name") or m.get("model_id"),
                "provider": m.get("provider") or "", "weight": A.safe_float(m.get("weight"), 0.0) or 0.0,
                "web_search": m.get("web_search"), "collection": m.get("collection"),
            })
        out = [m for m in out if m["model_id"]]
        if out:
            out.sort(key=lambda m: -(m["weight"] or 0))
        return out

    def _edition_info(self, week_start: Optional[str], previous_week: Optional[str],
                      methodology_version: Optional[str]) -> dict:
        week_start = week_start or ""
        return {
            "week_start": week_start,
            "week_label": A.week_label_from_start(week_start) if week_start else "",
            "previous_week": previous_week or "",
            "previous_week_label": A.week_label_from_start(previous_week) if previous_week else "",
            "methodology_version": methodology_version or "",
        }

    @staticmethod
    def _category_dict(detail: dict) -> dict:
        cat = _as_dict(detail.get("category")) or detail
        return {
            "key": cat.get("key") or detail.get("key"),
            "name_ko": cat.get("name_ko") or detail.get("name_ko") or cat.get("name") or "",
            "name_en": cat.get("name_en") or detail.get("name_en") or "",
            "level": cat.get("level") or detail.get("level"),
            "geo_mode": cat.get("geo_mode") or detail.get("geo_mode"),
            "parent_key": cat.get("parent_key") or detail.get("parent_key"),
            "questions": cat.get("questions") or detail.get("questions"),
            "regional_questions": cat.get("regional_questions") or detail.get("regional_questions") or 0,
            "brands": cat.get("brands") or detail.get("brands"),
            "leaders": cat.get("leaders") or detail.get("leaders") or [],
        }

    # ---------------------------------------------------------------- status
    def status(self) -> dict:
        return {
            "ok": True,
            "app": "GenRank 경쟁사 AI 공략 워크벤치 (Weekly Rival Action Workbench)",
            "mode": self.config.mode,
            "demo": self.config.demo_mode,
            "language": self.config.language,
            "attribution": ATTRIBUTION,
            "cache_dir": "cache/api",
            "stats": dict(self.client.stats),
            "note": ("GENRANK_API_KEY가 없어 2026-51주 공개 데이터 기반 데모 모드로 동작합니다."
                     if self.config.demo_mode else "GENRANK_API_KEY로 실시간 API를 호출합니다."),
        }

    # ------------------------------------------------------------------ home
    def home(self) -> dict:
        partial: list[dict] = []
        runs_fetched = self._safe_fetch("/runs", {"weeks": 2}, partial, "runs")
        runs = _as_list(_as_dict(runs_fetched.body).get("runs") if runs_fetched else None)
        models = self._models_list(partial, "models")
        cats_fetched = self._safe_fetch("/categories", {"limit": 1}, partial, "categories")
        total_categories = _as_dict(cats_fetched.body).get("total") if cats_fetched else None

        latest_run = next((r for r in runs if isinstance(r, dict)), {})
        week_start = latest_run.get("week_start") or ""
        run_status = latest_run.get("status") or ""

        samples = []
        for key in SAMPLE_CATEGORY_KEYS:
            fetched = self._safe_fetch(f"/categories/{key}", partial=partial, section=f"category:{key}")
            if not fetched:
                continue
            cat = self._category_dict(_as_dict(fetched.body))
            leaders = []
            for leader in _as_list(cat.get("leaders"))[:3]:
                if isinstance(leader, dict):
                    leaders.append({"id": leader.get("id"), "slug": leader.get("slug"),
                                    "name": leader.get("name"), "score": leader.get("score")})
            if not cat.get("name_ko"):
                continue
            samples.append({
                "key": cat.get("key") or key, "name_ko": cat.get("name_ko") or key,
                "name_en": cat.get("name_en") or "", "brands": cat.get("brands"),
                "questions": cat.get("questions"), "regional_questions": cat.get("regional_questions") or 0,
                "leaders": leaders,
            })
        if not samples:
            # 실API에서 기본 키가 없으면 검색으로 대체
            for q in ("카페", "외식"):
                fetched = self._safe_fetch("/categories", {"q": q, "limit": 3}, partial, f"categories:{q}")
                for c in _as_list(_as_dict(fetched.body).get("categories") if fetched else None)[:1]:
                    if isinstance(c, dict) and c.get("key"):
                        leaders = [{"id": l.get("id"), "slug": l.get("slug"), "name": l.get("name"), "score": l.get("score")}
                                   for l in _as_list(c.get("leaders"))[:3] if isinstance(l, dict)]
                        samples.append({"key": c.get("key"), "name_ko": c.get("name_ko") or c.get("key"),
                                        "name_en": c.get("name_en") or "", "brands": c.get("brands"),
                                        "questions": c.get("questions"), "regional_questions": c.get("regional_questions") or 0,
                                        "leaders": leaders})

        sample_brands = []
        for s in samples:
            for leader in s["leaders"][:3]:
                if leader.get("name") and leader.get("id"):
                    sample_brands.append({"id": leader.get("id"), "slug": leader.get("slug"),
                                          "name": leader.get("name"), "category_key": s["key"],
                                          "category_name": s["name_ko"]})

        size = {"models": len(models), "categories_total": total_categories}
        if self.config.demo_mode:
            # GenRank.com 공개 지수 규모(공모전 페이지 기준) + 데모에 담긴 카테고리 수
            size.update({"questions_total": 6530, "answers_total": 39006,
                         "categories_total": 561, "categories_in_demo": total_categories})

        # 2차 개선: 홈 상단 '이번 주 변화 하이라이트 TOP 3' (직전 주차 대비 순위·합의도 변화)
        try:
            highlights = self.highlights(top_n=3)
        except Exception as exc:  # noqa: BLE001 - 하이라이트 실패가 홈 전체를 막지 않게
            highlights = {"ok": False, "items": [], "consensus_shifts": [],
                          "week": self._edition_info(week_start, "", ""),
                          "note": f"주간 변화 하이라이트를 만들지 못했습니다: {exc}"}

        return {
            "ok": True,
            "mode": self.config.mode,
            "demo": self.config.demo_mode,
            "attribution": ATTRIBUTION,
            "week": {
                "week_start": week_start,
                "week_label": A.week_label_from_start(week_start) if week_start else "",
                "run_status": run_status,
                "methodology_version": latest_run.get("methodology_version") or (highlights.get("week") or {}).get("methodology_version") or "",
                "previous_week": latest_run.get("previous_week") or (highlights.get("week") or {}).get("previous_week") or "",
                "previous_week_label": A.week_label_from_start(latest_run.get("previous_week") or (highlights.get("week") or {}).get("previous_week") or "") if (latest_run.get("previous_week") or (highlights.get("week") or {}).get("previous_week")) else "",
            },
            "panel": [{"model_id": m["model_id"], "name": m["name"], "weight": m["weight"]} for m in models],
            "size": size,
            "samples": {"categories": samples, "brands": sample_brands},
            "highlights": highlights,
            "how": [
                {"step": "1", "title": "AI 합의 vs 편향", "text": "같은 질문에 AI 6곳이 같은 1순위를 골랐는지, 브랜드마다 어느 AI에서 강하고 약한지 봅니다."},
                {"step": "2", "title": "인용 출처 역추적", "text": "그 추천이 어떤 사이트·커뮤니티 인용에서 나왔는지 브랜드별로 거슬러 올라갑니다."},
                {"step": "3", "title": "4주 모멘텀 & 경쟁 지도", "text": "최근 4주 순위 변화와 함께 자주 언급된 경쟁 브랜드를 한 화면에 봅니다."},
                {"step": "4", "title": "이번 주 실행 플레이북", "text": "진단을 처방으로: 약점 AI·부족한 출처·1순위 합의를 겨냥한 실행 3가지와 FAQ 문구를 자동 생성해 복사·저장합니다."},
            ],
            "partial": partial,
        }

    # ------------------------------------------------------------ highlights
    def highlights(self, top_n: int = 3) -> dict:
        """직전 주차 대비 이번 주 순위·1순위 합의 변화가 큰 브랜드 TOP N (주간 재방문 이유)."""
        partial: list[dict] = []
        runs_f = self._safe_fetch("/runs", {"weeks": 2}, partial, "runs")
        runs = _as_list(_as_dict(runs_f.body).get("runs") if runs_f else None)
        latest_run = next((r for r in runs if isinstance(r, dict)), {})
        week_meta = {
            "week_start": latest_run.get("week_start") or "",
            "week_label": A.week_label_from_start(latest_run.get("week_start") or "") if latest_run.get("week_start") else "",
            "previous_week": latest_run.get("previous_week") or "",
            "previous_week_label": "",
            "methodology_version": latest_run.get("methodology_version") or "",
            "run_status": latest_run.get("status") or "",
        }
        inputs: list[dict] = []
        for key in SAMPLE_CATEGORY_KEYS:
            rf = self._safe_fetch(f"/categories/{key}/rankings", {"limit": 50}, partial, f"rankings:{key}")
            if not rf:
                continue
            rb = _as_dict(rf.body)
            cat_obj = _as_dict(rb.get("category"))
            prev_ws = rb.get("previous_week") or week_meta["previous_week"]
            if rb.get("week_start"):
                week_meta["week_start"] = rb.get("week_start")
            if prev_ws:
                week_meta["previous_week"] = prev_ws
            if rb.get("methodology_version"):
                week_meta["methodology_version"] = rb.get("methodology_version")
            rankings = []
            for r in _as_list(rb.get("rankings")):
                if isinstance(r, dict):
                    rankings.append({"id": r.get("id"), "slug": r.get("slug"), "name": r.get("name"),
                                     "rank": r.get("rank"), "score": r.get("score"),
                                     "previous_rank": r.get("previous_rank")})
            slug = PREFERRED_FOCUS.get(key)
            if not slug:
                qs_f = self._safe_fetch(f"/categories/{key}/questions", {"limit": 20}, partial, f"questions:{key}")
                for q in _as_list(_as_dict(qs_f.body).get("questions") if qs_f else None):
                    if isinstance(q, dict) and q.get("slug") and (q.get("status") or "active") != "retired":
                        slug = q.get("slug")
                        break
            focus = None
            prev_focus = None
            if slug:
                cur_f = self._safe_fetch(f"/questions/{slug}/results", {}, partial, f"question:{slug}")
                if cur_f:
                    payload = self._question_payload(_as_dict(cur_f.body))
                    focus = {"slug": slug, "question": payload["question"].get("text") or "",
                             "consensus": payload["consensus"]}
                if prev_ws:
                    # 직전 주차 응답은 없을 수 있으므로 실패해도 partial 에 남기지 않는다
                    prev_f = self._safe_fetch(f"/questions/{slug}/results", {"week": prev_ws}, None, f"question:{slug}:prev")
                    if prev_f:
                        ppayload = self._question_payload(_as_dict(prev_f.body))
                        prev_focus = {"slug": slug, "question": ppayload["question"].get("text") or "",
                                      "consensus": ppayload["consensus"]}
            inputs.append({"category": {"key": cat_obj.get("key") or key, "name_ko": cat_obj.get("name_ko") or key},
                           "rankings": rankings, "focus_question": focus, "previous_focus_question": prev_focus})
        result = A.weekly_highlights(inputs, top_n=top_n)
        week_meta["week_label"] = A.week_label_from_start(week_meta["week_start"]) if week_meta["week_start"] else ""
        week_meta["previous_week_label"] = A.week_label_from_start(week_meta["previous_week"]) if week_meta["previous_week"] else ""
        return {
            "ok": True,
            "mode": self.config.mode,
            "demo": self.config.demo_mode,
            "attribution": ATTRIBUTION,
            "week": week_meta,
            "items": result["items"],
            "consensus_shifts": result["consensus_shifts"],
            "considered_brands": result["considered_brands"],
            "formula": "변화 점수 = |1주 순위 변화|×1.5 + |1순위 가중치 변화|×8 + 1순위 전환 AI 수×0.5 + 합의 판정 변화 보정 1.5",
            "partial": partial,
        }

    # --------------------------------------------------------------- search
    def category_search(self, q: str) -> dict:
        params = {"limit": 12}
        if q:
            params["q"] = q
        fetched = self.client.fetch("/categories", params)
        body = _as_dict(fetched.body)
        items = []
        for c in _as_list(body.get("categories"))[:12]:
            if not isinstance(c, dict):
                continue
            leaders = [l.get("name") for l in _as_list(c.get("leaders"))[:3] if isinstance(l, dict)]
            items.append({"key": c.get("key"), "name_ko": c.get("name_ko") or c.get("name") or c.get("key"),
                          "name_en": c.get("name_en") or "", "brands": c.get("brands"),
                          "questions": c.get("questions"), "leaders": leaders,
                          "parent_key": c.get("parent_key"), "level": c.get("level")})
        return {"ok": True, "total": body.get("total"), "categories": items,
                "mode": self.config.mode, "attribution": ATTRIBUTION}

    def entity_search(self, q: str) -> dict:
        q = (q or "").strip()
        if len(q) < 1:
            raise ServiceError(400, "VALIDATION_ERROR", "검색어를 2글자 이상 입력해 주세요.")
        fetched = self.client.fetch("/entities/search", {"q": q, "limit": 8})
        body = _as_dict(fetched.body)
        items = []
        for e in _as_list(body.get("entities")):
            if not isinstance(e, dict):
                continue
            cats = [{"key": c.get("key"), "name_ko": c.get("name_ko"), "name_en": c.get("name_en")}
                    for c in _as_list(e.get("categories"))[:3] if isinstance(c, dict)]
            summary = _as_dict(e.get("score_summary"))
            items.append({
                "id": e.get("id") or e.get("slug"), "slug": e.get("slug") or e.get("name"),
                "name": e.get("name"), "type": e.get("type"), "website": e.get("website"),
                "categories": cats,
                "mentions_4w": summary.get("mentions_4w"), "trials_4w": summary.get("trials_4w"),
                "inclusion_rate_4w": summary.get("inclusion_rate_4w"),
                "match": e.get("match"),
            })
        return {"ok": True, "entities": items, "mode": self.config.mode, "attribution": ATTRIBUTION}

    # ------------------------------------------------------- question detail
    def _question_payload(self, raw: dict) -> dict:
        consensus = A.consensus_analysis(raw)
        models_in = {m.get("model_id"): m for m in _as_list(raw.get("models")) if isinstance(m, dict)}
        model_meta = models_in
        answers = []
        domain_counter: dict[str, dict] = {}
        for resp in _as_list(raw.get("responses")):
            if not isinstance(resp, dict):
                continue
            model_id = resp.get("model_id")
            meta = model_meta.get(model_id, {})
            entities = [{"id": e.get("id"), "slug": e.get("slug"), "name": e.get("name"), "rank": e.get("rank")}
                        for e in A._ordered_unique_by_rank(A._entity_list(resp))]
            citations = []
            for c in _as_list(resp.get("citations")):
                if not isinstance(c, dict):
                    continue
                citations.append({"url": c.get("url"), "domain": c.get("domain"), "title": c.get("title"),
                                  "type": c.get("type")})
                if c.get("domain"):
                    entry = domain_counter.setdefault(c["domain"], {"domain": c["domain"], "models": [], "answers": 0,
                                                                    "type": c.get("type"), "urls": []})
                    if meta.get("name") and meta.get("name") not in entry["models"]:
                        entry["models"].append(meta.get("name"))
                    if c.get("url") and len(entry["urls"]) < 2 and c.get("url") not in entry["urls"]:
                        entry["urls"].append(c.get("url"))
            is_ok = (resp.get("status") or "ok") == "ok"
            if citations and is_ok:
                for dom in {c["domain"] for c in citations if c.get("domain")}:
                    domain_counter[dom]["answers"] += 1
            text = resp.get("response_text") or ""
            answers.append({
                "model_id": model_id,
                "name": meta.get("name") or model_id,
                "provider": meta.get("provider") or "",
                "weight": A.safe_float(meta.get("weight"), 0.0) or 0.0,
                "status": resp.get("status") or "ok",
                "measured_at": resp.get("measured_at"),
                "entities": entities[:10],
                "citations": citations,
                "response_text": text[:2400],
                "first_pick": entities[0]["name"] if entities else None,
            })
        q_sources = sorted(domain_counter.values(), key=lambda d: (-d["answers"], d["domain"]))
        for d in q_sources:
            d["urls"] = d["urls"][:1]
        question = _as_dict(raw.get("question"))
        return {
            "question": {
                "id": question.get("id"), "slug": question.get("slug"), "text": question.get("text") or "",
                "intent": question.get("intent"), "topic": question.get("topic"),
                "week_start": raw.get("week_start") or question.get("week_start") or "",
                "methodology_version": raw.get("methodology_version") or "",
            },
            "week_start": raw.get("week_start") or question.get("week_start") or "",
            "week_label": A.week_label_from_start(raw.get("week_start") or question.get("week_start") or ""),
            "methodology_version": raw.get("methodology_version") or "",
            "consensus": consensus,
            "answers": answers,
            "question_sources": q_sources,
        }

    def question_detail(self, key: str, slug: str) -> dict:
        fetched = self.client.fetch(f"/questions/{slug}/results", {})
        raw = _as_dict(fetched.body)
        payload = self._question_payload(raw)
        if not self.config.demo_mode:
            payload["question"]["source_url"] = f"https://www.genrank.com/ko-kr/q/{slug}"
        payload.update({"ok": True, "mode": self.config.mode, "attribution": ATTRIBUTION,
                        "category_key": key})
        return payload

    # ------------------------------------------------------- category radar
    def category_radar(self, key: str) -> dict:
        partial: list[dict] = []
        try:
            detail_f = self.client.fetch(f"/categories/{key}", {})
        except ApiError as exc:
            if exc.status == 404:
                raise ServiceError(404, "NOT_FOUND", exc.user_message())
            raise ServiceError(exc.status if exc.status >= 400 else 502, exc.code, exc.user_message())

        detail_body = _as_dict(detail_f.body)
        cat = self._category_dict(detail_body)
        cat["key"] = cat.get("key") or key

        rank_f = self._safe_fetch(f"/categories/{key}/rankings", {"limit": 50}, partial, "rankings")
        hist_f = self._safe_fetch(f"/categories/{key}/history", {"weeks": 8, "top": 10}, partial, "history")
        matrix_f = self._safe_fetch(f"/categories/{key}/matrix", {"limit": 15}, partial, "matrix")
        graph_f = self._safe_fetch(f"/categories/{key}/graph", {"nodes": 40, "min_answers": 2, "domains": 12}, partial, "graph")
        cit_f = self._safe_fetch(f"/categories/{key}/citations", {"limit": 12, "urls": 2}, partial, "citations")
        qs_f = self._safe_fetch(f"/categories/{key}/questions", {"limit": 20}, partial, "questions")
        models = self._models_list(partial, "models")

        rankings_body = _as_dict(rank_f.body) if rank_f else {}
        week_start = rankings_body.get("week_start") or ""
        previous_week = rankings_body.get("previous_week") or ""
        methodology = rankings_body.get("methodology_version") or ""
        if not week_start:
            # 히스토리·질문 응답에서 보완
            weeks = _as_list(_as_dict(hist_f.body).get("weeks") if hist_f else None)
            if weeks and isinstance(weeks[-1], dict):
                week_start = weeks[-1].get("week_start") or ""
                methodology = methodology or weeks[-1].get("methodology_version") or ""

        rankings = []
        for r in _as_list(rankings_body.get("rankings")):
            if not isinstance(r, dict):
                continue
            prev = r.get("previous_rank")
            rank = r.get("rank")
            rankings.append({
                "id": r.get("id"), "slug": r.get("slug"), "name": r.get("name"),
                "rank": rank, "score": r.get("score"), "previous_rank": prev,
                "delta_1w": (prev - rank) if isinstance(prev, (int, float)) and isinstance(rank, (int, float)) else None,
            })
        rankings.sort(key=lambda r: r["rank"] if isinstance(r["rank"], (int, float)) else 9999)

        history = _as_dict(hist_f.body) if hist_f else None
        momentum = A.momentum_analysis(rankings, history, top_n=10)
        mentions = A.mentions_analysis(_as_dict(matrix_f.body) if matrix_f else None)
        trace = A.source_trace(_as_dict(cit_f.body) if cit_f else None,
                               _as_dict(graph_f.body) if graph_f else None)
        comentions = A.comention_analysis(_as_dict(graph_f.body) if graph_f else None)

        questions = []
        for q in _as_list(_as_dict(qs_f.body).get("questions") if qs_f else None):
            if not isinstance(q, dict):
                continue
            questions.append({
                "id": q.get("id"), "slug": q.get("slug"), "text": q.get("text"),
                "intent": q.get("intent"), "topic": q.get("topic"), "status": q.get("status") or "active",
                "total": q.get("total"), "gate": q.get("gate"),
                "rank_score": (q.get("rank") or {}).get("score") if isinstance(q.get("rank"), dict) else q.get("rank"),
            })
        active_questions = [q for q in questions if q.get("status") != "retired" and q.get("slug")]

        focus_slug = None
        preferred = PREFERRED_FOCUS.get(key)
        if preferred and any(q["slug"] == preferred for q in active_questions):
            focus_slug = preferred
        elif active_questions:
            focus_slug = active_questions[0]["slug"]

        focus_question = None
        if focus_slug:
            q_fetched = self._safe_fetch(f"/questions/{focus_slug}/results", {}, partial, "question_results")
            if q_fetched:
                focus_question = self._question_payload(_as_dict(q_fetched.body))
                if not self.config.demo_mode:
                    focus_question["question"]["source_url"] = f"https://www.genrank.com/ko-kr/q/{focus_slug}"

        insights = A.summarize_insights(
            category_name=cat.get("name_ko") or key, focus_question=focus_question,
            momentum=momentum, mentions=mentions, trace=trace,
            core={"description": f"{cat.get('name_ko') or key} 카테고리 · 브랜드 {cat.get('brands')}개 · 질문 {cat.get('questions')}개"},
        )

        result = {
            "ok": True,
            "mode": self.config.mode,
            "demo": self.config.demo_mode,
            "attribution": ATTRIBUTION,
            "category": {"key": cat.get("key") or key, "name_ko": cat.get("name_ko") or key,
                         "name_en": cat.get("name_en") or "", "brands": cat.get("brands"),
                         "questions": cat.get("questions"), "regional_questions": cat.get("regional_questions") or 0,
                         "geo_mode": cat.get("geo_mode"), "level": cat.get("level")},
            "edition": self._edition_info(week_start, previous_week, methodology),
            "models": models,
            "rankings": rankings,
            "momentum": momentum,
            "mentions": mentions,
            "questions": active_questions,
            "focus_slug": focus_slug,
            "focus_question": focus_question,
            "source_trace": trace,
            "comentions": comentions,
            "insights": insights,
            "partial": partial,
            "fetched_at": (focus_question or {}).get("question", {}).get("week_start") or week_start,
        }
        # 2차 개선: 카테고리 레이더 응답에 기본 브랜드(1순위) 기준 실행 플레이북을 함께 싣는다.
        try:
            result["playbook"] = A.build_action_playbook(result)
        except Exception as exc:  # noqa: BLE001 - 플레이북 실패가 레이더 전체를 막지 않게
            result["playbook"] = {"available": False, "ok": False, "brands": [], "prescriptions": [],
                                  "snippets": [], "markdown": "", "note": f"실행 플레이북을 만들지 못했습니다: {exc}"}
        # 경쟁사 1:1 공략 워크벤치 기본값(1순위 vs 2순위)을 함께 싣는다.
        try:
            result["versus"] = V.build_rival_simulator(result)
        except Exception as exc:  # noqa: BLE001 - 시뮬레이터 실패가 레이더 전체를 막지 않게
            result["versus"] = {"available": False, "ok": False, "brands": [], "checklist": [],
                                 "snippets": [], "markdown": "", "note": f"1:1 시뮬레이터를 만들지 못했습니다: {exc}"}
        return result

    # ------------------------------------------------------------- playbook
    def category_playbook(self, key: str, brand: Optional[str] = None) -> dict:
        """카테고리 레이더 진단을 실행 처방(3가지)·FAQ 문구·마크다운 리포트로 변환한다."""
        radar = self.category_radar(key)
        try:
            playbook = A.build_action_playbook(radar, brand)
        except LookupError:
            raise ServiceError(404, "NOT_FOUND",
                               f"'{brand}' 브랜드를 이 카테고리에서 찾을 수 없습니다. 플레이북의 브랜드 목록에서 선택해 주세요.")
        playbook = dict(playbook)
        playbook["ok"] = bool(playbook.get("available"))
        playbook["mode"] = self.config.mode
        playbook["demo"] = self.config.demo_mode
        playbook["attribution"] = ATTRIBUTION
        playbook["category_key"] = key
        playbook["partial"] = radar.get("partial") or []
        return playbook

    # ------------------------------------------------------------ versus
    def category_versus(self, key: str, brand: Optional[str] = None, rival: Optional[str] = None) -> dict:
        """내 브랜드 vs 목표 경쟁사 1:1 공략 워크벤치(처방·체크리스트·브리프) 데이터."""
        radar = self.category_radar(key)
        try:
            payload = V.build_rival_simulator(radar, brand, rival)
        except LookupError:
            ref = brand if brand else rival
            raise ServiceError(404, "NOT_FOUND",
                               f"'{ref}' 브랜드를 이 카테고리의 1:1 비교에서 찾을 수 없습니다. 브랜드 목록에서 선택해 주세요.")
        payload = dict(payload)
        payload.setdefault("ok", bool(payload.get("available")))
        payload["mode"] = self.config.mode
        payload["demo"] = self.config.demo_mode
        payload["attribution"] = ATTRIBUTION
        payload["category_key"] = key
        payload["partial"] = radar.get("partial") or []
        return payload

    # ------------------------------------------------------------ verify
    def category_verify(self, key: str, brand: Optional[str] = None, rival: Optional[str] = None) -> dict:
        """화면 수치 ↔ GenRank API v2 원문 응답 필드 대조 검증 페이로드."""
        radar = self.category_radar(key)
        raw: dict[str, Any] = {}
        partial: list[dict] = []
        paths = {
            "rankings": (f"/categories/{key}/rankings", {"limit": 50}),
            "matrix": (f"/categories/{key}/matrix", {"limit": 15}),
            "citations": (f"/categories/{key}/citations", {"limit": 12, "urls": 2}),
            "graph": (f"/categories/{key}/graph", {"nodes": 40, "min_answers": 2, "domains": 12}),
        }
        for name, (path, params) in paths.items():
            fetched = self._safe_fetch(path, params, partial, name)
            raw[name] = _as_dict(fetched.body) if fetched else {}
        focus_slug = radar.get("focus_slug")
        if focus_slug:
            qf = self._safe_fetch(f"/questions/{focus_slug}/results", {}, partial, "question")
            raw["question"] = _as_dict(qf.body) if qf else {}
        else:
            raw["question"] = {}
        payload = V.build_verify_checks(radar, raw, brand, rival)
        payload["category_key"] = key
        payload["mode"] = self.config.mode
        payload["demo"] = self.config.demo_mode
        payload["attribution"] = ATTRIBUTION
        payload["partial"] = partial
        return payload

    # --------------------------------------------------------- entity radar
    def entity_radar(self, identifier: str) -> dict:
        partial: list[dict] = []
        try:
            ov_f = self.client.fetch(f"/entities/{identifier}/overview", {})
        except ApiError as exc:
            if exc.status == 404:
                raise ServiceError(404, "NOT_FOUND", exc.user_message())
            if exc.status == 410:
                raise ServiceError(410, "GONE", exc.user_message())
            raise ServiceError(exc.status if exc.status >= 400 else 502, exc.code, exc.user_message())

        body = _as_dict(ov_f.body)
        entity = _as_dict(body.get("entity"))
        models = self._models_list(partial, "models")
        if not models:
            # 질문 응답 모델 목록으로 보완
            models = [{"model_id": m.get("model_id"), "name": m.get("name") or m.get("model_id"),
                       "weight": m.get("weight") or 0} for m in _as_list(entity.get("models"))]

        # 지역 이름 매핑
        region_names = {}
        regions_f = self._safe_fetch("/regions", partial=partial, section="regions")
        for region in _as_list(_as_dict(regions_f.body).get("regions") if regions_f else None):
            if isinstance(region, dict):
                region_names[region.get("id")] = region.get("name_ko") or region.get("slug")

        categories = []
        for c in _as_list(body.get("categories") or entity.get("categories")):
            if not isinstance(c, dict):
                continue
            categories.append({
                "key": c.get("key"), "name_ko": c.get("name_ko"), "name_en": c.get("name_en"),
                "rank": c.get("rank"), "total": c.get("total"), "score": c.get("score"),
                "mentions_4w": c.get("mentions_4w"), "questions": c.get("questions"),
            })
        categories.sort(key=lambda c: (c["rank"] is None, c["rank"] or 9999))

        questions_raw = [q for q in _as_list(body.get("questions")) if isinstance(q, dict)]
        bias = A.entity_bias_analysis(questions_raw, models)

        co_mentions = []
        for c in _as_list(body.get("co_mentions"))[:10]:
            if isinstance(c, dict):
                co_mentions.append({"id": c.get("id"), "slug": c.get("slug"), "name": c.get("name"),
                                    "answers": c.get("answers"), "questions": c.get("questions"),
                                    "surfaces": c.get("surfaces")})

        sources_raw = [s for s in _as_list(body.get("sources")) if isinstance(s, dict)]
        total_source_answers = sum(A.safe_float(s.get("answers"), 0.0) or 0.0 for s in sources_raw) or 1.0
        sources = []
        for s in sources_raw:
            answers = A.safe_float(s.get("answers"), 0.0) or 0.0
            sources.append({"domain": s.get("domain"), "type": s.get("type"),
                            "type_label": A.TYPE_LABELS.get(s.get("type") or "other", "그 외"),
                            "answers": int(answers) if answers == int(answers) else answers,
                            "share": round(answers / total_source_answers, 4),
                            "questions": s.get("questions"), "surfaces": s.get("surfaces")})

        trend = []
        for t in _as_list(body.get("trend")):
            if not isinstance(t, dict):
                continue
            cat_obj = _as_dict(t.get("category"))
            points = []
            for p in _as_list(t.get("points")):
                if isinstance(p, dict):
                    points.append({"week_start": p.get("week_start"),
                                   "week_label": A.week_label_from_start(p.get("week_start") or ""),
                                   "rank": p.get("rank"), "total": p.get("total")})
            trend.append({"category": {"key": cat_obj.get("key"), "name_ko": cat_obj.get("name_ko")},
                          "points": points})

        regions = []
        for r in _as_list(body.get("regions")):
            if not isinstance(r, dict):
                continue
            rid = r.get("region_id")
            regions.append({"region_id": rid, "region_slug": r.get("region_slug"),
                            "name": r.get("region_name") or region_names.get(rid) or r.get("region_slug") or rid,
                            "category_key": r.get("category_key"), "rank": r.get("rank"), "score": r.get("score"),
                            "week_start": r.get("week_start")})

        meta = _as_dict(body.get("meta"))
        runs = _as_list(body.get("runs"))
        latest_run = next((r for r in runs if isinstance(r, dict)), {})
        week_start = meta.get("week_start") or latest_run.get("week_start") or ""
        edition = self._edition_info(week_start, "", meta.get("methodology_version") or "")

        # 브랜드 인사이트 문장
        insights = []
        top_q = questions_raw[0] if questions_raw else None
        if top_q:
            mentions_q = top_q.get("mentions")
            trials_q = top_q.get("trials")
            rate = (mentions_q / trials_q) if (mentions_q is not None and trials_q) else top_q.get("inclusion_rate_4w")
            if rate is not None:
                insights.append({"label": "핵심 질문 언급률", "value": f"{round(float(rate) * 100)}%",
                                 "text": f"'{top_q.get('text')}' 답변에서 이 브랜드가 언급된 비율입니다."})
        if bias.get("most_polarized"):
            mp = bias["most_polarized"]
            insights.append({"label": "AI별 순위 편차", "value": f"{mp['min']}~{mp['max']}위",
                             "text": f"'{mp['text']}' 질문에서 AI 서비스별 순위 격차가 {mp['spread']}계단입니다."})
        if categories:
            insights.append({"label": "최고 카테고리 순위", "value": f"{categories[0]['rank']}위",
                             "text": f"{categories[0]['name_ko']} · {categories[0]['total']}개 브랜드 중"})
        if regions:
            best_region = min(regions, key=lambda r: r["rank"] if isinstance(r["rank"], (int, float)) else 9999)
            insights.append({"label": "지역 순위", "value": f"{best_region['name']} {best_region['rank']}위",
                             "text": "지역별 질문에서의 순위입니다. (데모 모드에서는 예시 값)" if self.config.demo_mode else "지역별 질문에서의 순위입니다."})

        return {
            "ok": True,
            "mode": self.config.mode,
            "demo": self.config.demo_mode,
            "attribution": ATTRIBUTION,
            "entity": {
                "id": entity.get("id"), "slug": entity.get("slug"), "name": entity.get("name") or identifier,
                "type": entity.get("type"), "description": entity.get("description") or "",
                "website": entity.get("website"), "aliases": entity.get("aliases") or [],
                "score_summary": entity.get("score_summary") or {},
            },
            "edition": edition,
            "models": models,
            "categories": categories,
            "bias": bias,
            "questions": questions_raw[:10],
            "co_mentions": co_mentions,
            "sources": sources,
            "trend": trend,
            "regions": regions,
            "insights": insights,
            "partial": partial,
            "demo_regions": self.config.demo_mode,
        }
