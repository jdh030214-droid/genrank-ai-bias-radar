"""데모 백엔드 — GenRank API v2 와 같은 경로·응답 모양을 로컬 데이터로 제공.

실제 API 키가 없을 때(데모 모드) GenRankClient 가 이 백엔드를 호출한다.
덕분에 분석·화면 코드는 실API와 데모에서 완전히 동일하게 동작한다.
"""

from __future__ import annotations

import re
from typing import Any, Optional

from . import demo_data as D
from .genrank_api import ApiError

ENTITY_TYPE_DEFAULT = "brand"
MODEL_BY_ID = {m["model_id"]: m for m in D.MODELS}


def _canon(name: str) -> str:
    return D.ALIASES.get(name, name)


def _meta(extra: Optional[dict] = None) -> dict:
    meta = {
        "generated_at": D.EDITION["generated_at"],
        "week_start": D.EDITION["week_start"],
        "methodology_version": D.EDITION["methodology_version"],
        "demo": True,
    }
    if extra:
        meta.update(extra)
    return meta


def _leader(name: str, score: float) -> dict:
    return {"id": D.entity_id(name), "slug": name, "name": name, "score": score}


class DemoBackend:
    def __init__(self, language: str = "ko") -> None:
        self.language = language
        self._registry: Optional[dict[str, dict]] = None
        self._alias_index: Optional[dict[str, str]] = None

    # ------------------------------------------------------------------ utils
    def _build_registry(self) -> None:
        reg: dict[str, dict] = {}

        def add(name: str, primary: Optional[str] = None) -> None:
            name = _canon(name)
            if name in reg:
                if primary and not reg[name].get("primary_category"):
                    reg[name]["primary_category"] = primary
                return
            reg[name] = {
                "name": name,
                "id": D.entity_id(name),
                "slug": name,
                "primary_category": primary,
            }

        for key, cat in D.CATEGORIES.items():
            for name, _score, _prev in cat["ranking"]:
                add(name, key)
            for name in cat["comentions"]:
                add(name, key)
            for name, *_ in cat["source_brand"].get("blog.naver.com", []):
                add(name, key)
        for info in D.QUESTION_RESULTS.values():
            for row in info["overall"]:
                add(row[0])
            for ans in info["answers"].values():
                for name in ans["entities"]:
                    add(name)
        for name in D.DEMO_REGIONS:
            add(name)

        alias_index: dict[str, str] = {}
        for name, info in reg.items():
            alias_index[name] = name
            alias_index[info["id"]] = name
            alias_index[info["id"].lower()] = name
        for raw, canonical in D.ALIASES.items():
            canonical = _canon(canonical)
            if canonical in reg:
                alias_index[raw] = canonical
                alias_index[D.entity_id(canonical)] = canonical
        self._registry = reg
        self._alias_index = alias_index

    @property
    def registry(self) -> dict[str, dict]:
        if self._registry is None:
            self._build_registry()
        return self._registry

    @property
    def alias_index(self) -> dict[str, str]:
        if self._alias_index is None:
            self._build_registry()
        return self._alias_index

    def resolve_entity(self, identifier: str) -> str:
        key = identifier.strip()
        if key in self.alias_index:
            return self.alias_index[key]
        if key in self.registry:
            return key
        from urllib.parse import unquote
        decoded = unquote(key)
        if decoded in self.alias_index:
            return self.alias_index[decoded]
        if decoded in self.registry:
            return decoded
        raise ApiError(404, "NOT_FOUND", f"엔티티를 찾을 수 없습니다: {identifier}")

    def _category(self, key: str) -> dict:
        cat = D.CATEGORIES.get(key)
        if not cat:
            raise ApiError(404, "NOT_FOUND", f"카테고리를 찾을 수 없습니다: {key}")
        return cat

    def _category_object(self, cat: dict) -> dict:
        return {
            "key": cat["key"], "name_ko": cat["name_ko"], "name_en": cat["name_en"],
            "level": cat["level"], "geo_mode": cat["geo_mode"], "parent_key": cat["parent_key"],
        }

    def _category_summary(self, cat: dict) -> dict:
        obj = self._category_object(cat)
        obj.update({
            "questions": cat["questions"],
            "regional_questions": cat["regional_questions"],
            "brands": cat["brands"],
            "leaders": [_leader(n, s) for n, s, _ in cat["ranking"][:3]],
        })
        return obj

    def _rankings(self, cat: dict) -> list[dict]:
        rows = []
        for i, (name, score, prev) in enumerate(cat["ranking"], start=1):
            rows.append({
                "id": D.entity_id(name), "slug": name, "name": name,
                "rank": i, "score": score, "previous_rank": prev,
            })
        return rows

    def _history_lookup(self, cat: dict, name: str) -> list[Optional[int]]:
        if name in cat["history"]:
            return list(cat["history"][name])
        ranking = {n: i for i, (n, _s, _p) in enumerate(cat["ranking"], start=1)}
        cur = ranking.get(name)
        prev = next((p for n, _s, p in cat["ranking"] if n == name), None)
        return [None, None, None, None, None, None, prev, cur]

    def _score_for_week(self, cat: dict, name: str, rank: Optional[int], current_score: float, current_rank: int) -> Optional[float]:
        if rank is None:
            return None
        if rank == current_rank:
            return current_score
        # 순위에 맞춘 완만한 근사 점수 (데모 차트용)
        factor = max(0.35, 1.0 - 0.018 * abs(rank - current_rank))
        return round(current_score * factor, 1)

    # ------------------------------------------------------------- categories
    def list_categories(self, params: dict) -> dict:
        q = (params.get("q") or "").strip()
        limit = int(params.get("limit") or 100)
        offset = int(params.get("offset") or 0)
        items = []
        for key, cat in D.CATEGORIES.items():
            match = None
            if q:
                haystack = " ".join([key, cat["name_ko"], cat["name_en"]] + [t for _, t, _, _ in cat["question_list"]]).lower()
                if q.lower() in haystack:
                    if q.lower() in key.lower() or q.lower() == cat["name_ko"].lower() or q.lower() in cat["name_ko"].lower() or q.lower() in cat["name_en"].lower():
                        match = {"kind": "name", "score": 1.0}
                    else:
                        match = {"kind": "question", "score": 0.8}
            if q and match is None:
                continue
            summary = self._category_summary(cat)
            if match:
                summary["match"] = match
            items.append(summary)
        total = len(items)
        page = items[offset: offset + max(1, min(limit, 1000))]
        return {"meta": _meta(), "total": total, "categories": page}

    def category_detail(self, key: str, params: dict) -> dict:
        cat = self._category(key)
        summary = self._category_summary(cat)
        full = dict(summary)
        full.update({
            "id": cat["key"], "slug": cat["key"], "name": cat["name_ko"], "score": 100.0,
            "ancestors": [{"key": cat["parent_key"], "name_ko": cat["parent_key"], "name_en": cat["parent_key"], "level": 1, "geo_mode": "country"}],
            "children": [],
            "rollup": {"weeks_measured": len([w for w in D.WEEKS if w <= D.EDITION["week_start"]]), "latest_week": D.EDITION["week_start"], "methodology_version": D.EDITION["methodology_version"]},
        })
        # 문서 스키마처럼 category 와 최상위 필드를 함께 둔다
        full.update(summary)
        full["id"] = cat["key"]
        full["slug"] = cat["key"]
        full["name"] = cat["name_ko"]
        full["score"] = 100.0
        return {"meta": _meta(), "category": summary, **{k: v for k, v in full.items() if k != "category"}}

    def category_rankings(self, key: str, params: dict) -> dict:
        cat = self._category(key)
        limit = max(1, min(int(params.get("limit") or 50), 100))
        offset = max(0, int(params.get("offset") or 0))
        rows = self._rankings(cat)
        return {
            "meta": _meta(), "category": self._category_object(cat),
            "week_start": D.EDITION["week_start"], "previous_week": D.EDITION["previous_week"],
            "methodology_version": D.EDITION["methodology_version"],
            "total": cat["brands"], "offset": offset, "rankings": rows[offset: offset + limit],
        }

    def category_history(self, key: str, params: dict) -> dict:
        cat = self._category(key)
        weeks_n = max(1, min(int(params.get("weeks") or 26), 104))
        top = max(1, min(int(params.get("top") or 10), 50))
        entity = params.get("entity")
        weeks = D.WEEKS[-weeks_n:]
        rankings = self._rankings(cat)
        selected = rankings[:top]
        if entity:
            name = self.resolve_entity(entity)
            extra = [r for r in rankings if r["name"] == name]
            for row in extra:
                if row not in selected:
                    selected.append(row)
        entities = []
        for row in selected:
            series = self._history_lookup(cat, row["name"])
            tail = series[-len(D.WEEKS):]
            points = []
            for idx, week in enumerate(D.WEEKS):
                if week not in weeks:
                    continue
                rank = tail[idx] if idx < len(tail) else None
                points.append({
                    "week_start": week, "entity_id": row["id"], "rank": rank,
                    "score": self._score_for_week(cat, row["name"], rank, row["score"], row["rank"]),
                })
            entities.append({
                "id": row["id"], "slug": row["slug"], "name": row["name"],
                "current_rank": row["rank"], "points": points,
            })
        return {
            "meta": _meta(), "category": self._category_object(cat),
            "weeks": [{"week_start": w, "methodology_version": D.EDITION["methodology_version"]} for w in weeks],
            "entities": entities,
        }

    def category_graph(self, key: str, params: dict) -> dict:
        cat = self._category(key)
        limit_nodes = max(5, min(int(params.get("nodes") or 50), 100))
        min_answers = max(1, min(int(params.get("min_answers") or 2), 50))
        limit_domains = max(1, min(int(params.get("domains") or 10), 30))

        ranking_rank = {name: i for i, (name, _s, _p) in enumerate(cat["ranking"], start=1)}
        nodes = []
        for name, (answers, _neighbors) in cat["comentions"].items():
            nodes.append({
                "id": D.entity_id(name), "slug": name, "name": name,
                "rank": ranking_rank.get(name), "answers": answers,
            })
        nodes.sort(key=lambda n: (-n["answers"], n["rank"] or 999))
        nodes = nodes[:limit_nodes]
        node_ids = {n["name"] for n in nodes}

        edge_map: dict[tuple[str, str], int] = {}
        for name, (_answers, neighbors) in cat["comentions"].items():
            for other, count in neighbors:
                if name not in node_ids or other not in node_ids:
                    continue
                if count < min_answers:
                    continue
                pair = tuple(sorted((D.entity_id(name), D.entity_id(other))))
                edge_map[pair] = max(edge_map.get(pair, 0), count)
        edges = []
        for (a, b), count in sorted(edge_map.items(), key=lambda kv: -kv[1]):
            edges.append({"a": a, "b": b, "answers": count, "questions": min(count, 4), "surfaces": min(count, 5)})

        domains = []
        citation_map = {d[0]: d for d in cat["citation_domains"]}
        for domain, pairs in cat["source_brand"].items():
            if len(domains) >= limit_domains:
                break
            info = citation_map.get(domain)
            domain_type = info[1] if info else "other"
            domain_answers = info[2] if info else max((c for _n, c in pairs), default=0)
            ents = []
            links = []
            for name, count in pairs:
                name = _canon(name)
                if name not in self.registry:
                    continue
                rank = ranking_rank.get(name)
                ents.append({"id": D.entity_id(name), "slug": name, "name": name, "rank": rank})
                links.append({"domain": domain, "entity_id": D.entity_id(name), "answers": count})
            domains.append({"domain": domain, "type": domain_type, "answers": domain_answers, "entities": ents, "links": links})

        return {
            "meta": _meta(), "category": self._category_object(cat),
            "window": {"from_week": "2026-11-22", "to_week": D.EDITION["week_start"], "weeks": 4},
            "nodes": nodes, "edges": edges, "sources": {"domains": domains},
        }

    def category_matrix(self, key: str, params: dict) -> dict:
        cat = self._category(key)
        limit = max(1, min(int(params.get("limit") or 15), 50))
        pins = params.get("pin")
        if isinstance(pins, str):
            pins = [pins]
        pins = pins or []
        rankings = self._rankings(cat)
        mentions = cat["mentions"]
        order = [row for row in rankings if row["name"] in mentions]
        # 언급 표 순서(상위 15)대로 정렬하되, 카테고리 순위 기준 유지
        rows = []
        for row in order[:limit]:
            cells = []
            values = mentions[row["name"]]
            for idx, model in enumerate(D.MODELS):
                count = values[idx] if idx < len(values) else 0
                cells.append({"model_id": model["model_id"], "trials": 32, "mentions": count})
            rows.append({
                "id": row["id"], "slug": row["slug"], "name": row["name"], "rank": row["rank"],
                "pinned": False, "cells": cells,
                "total": {"trials": 32 * len(D.MODELS), "mentions": sum(values)},
            })
        for pin in pins:
            name = self.resolve_entity(pin)
            if any(r["name"] == name for r in rows):
                continue
            values = mentions.get(name, [0] * 6)
            matching = next((r for r in rankings if r["name"] == name), None)
            cells = [{"model_id": m["model_id"], "trials": 32, "mentions": values[i] if i < len(values) else 0}
                     for i, m in enumerate(D.MODELS)]
            rows.append({
                "id": D.entity_id(name), "slug": name, "name": name,
                "rank": matching["rank"] if matching else None, "pinned": True,
                "cells": cells, "total": {"trials": 192, "mentions": sum(values)},
            })
        surfaces = [{"model_id": m["model_id"], "name": m["name"], "role": "scored", "weight": m["weight"]} for m in D.MODELS]
        return {
            "meta": _meta(), "category": self._category_object(cat),
            "window": {"from_week": "2026-11-22", "to_week": D.EDITION["week_start"], "weeks": 4},
            "surfaces": surfaces, "rows": rows,
        }

    def category_questions(self, key: str, params: dict) -> dict:
        cat = self._category(key)
        limit = max(1, min(int(params.get("limit") or 100), 200))
        offset = max(0, int(params.get("offset") or 0))
        questions = []
        for idx, (slug, text, intent, topic) in enumerate(cat["question_list"]):
            has_curated = slug in D.QUESTION_RESULTS
            questions.append({
                "id": f"q-{slug}", "slug": slug, "text": text, "intent": intent, "topic": topic,
                "region_id": None, "status": "active", "retired_at": None, "replaced_by": None,
                "rank": {"score": 100 - idx * 7, "search_component": 60 - idx * 4, "estimate_component": 40 - idx * 3,
                         "basis": "combined", "computed_at": D.EDITION["generated_at"]},
                "signals": {"naver_pc": 1200 - idx * 90, "naver_mobile": 4300 - idx * 200, "google": 380 - idx * 25,
                            "fetched_at": D.EDITION["generated_at"]},
                "estimates": [{"model_id": m["model_id"], "rank": idx + 1, "first_measured_week": D.WEEKS[0], "weeks_measured": 8} for m in D.MODELS],
                "gate": {"published": True, "entities": len(self._question_entity_count(cat, slug)), "models_agreeing": 4, "weeks": 8},
                "total": len(self._question_entity_count(cat, slug)),
                "demo_curated": has_curated,
            })
        return {
            "meta": _meta(), "category": self._category_object(cat),
            "priority": "rank", "t": "100", "questions": questions[offset: offset + limit],
        }

    def _question_entity_count(self, cat: dict, slug: str) -> list[str]:
        if slug in D.QUESTION_RESULTS:
            return [row[0] for row in D.QUESTION_RESULTS[slug]["overall"]]
        return [n for n, _s, _p in cat["ranking"][:10]]

    def category_citations(self, key: str, params: dict) -> dict:
        cat = self._category(key)
        limit = max(1, min(int(params.get("limit") or 20), 50))
        urls_per = max(0, min(int(params.get("urls") if params.get("urls") is not None else 3), 10))
        week = params.get("week") or D.EDITION["week_start"]

        answers = []
        for m in D.MODELS:
            asked, ans, cited = cat["citation_answers"].get(m["model_id"], (8, 8, 5))
            answers.append({"model_id": m["model_id"], "asked": asked, "answers": ans, "cited_answers": cited})

        types = []
        for type_name, total in cat["citation_types"]:
            by_model = []
            # 모델별 배분: 답변 수 비율로 나눈 데모 보완값
            remaining = total
            for i, m in enumerate(D.MODELS):
                if i == len(D.MODELS) - 1:
                    val = remaining
                else:
                    weight_share = m["weight"]
                    val = min(remaining, int(round(total * weight_share)))
                remaining -= val
                by_model.append({"model_id": m["model_id"], "responses": max(0, val), "questions": 3, "answers": 8})
            types.append({"type": type_name, "by_model": by_model})

        domains = []
        max_answers_by_model = {a["model_id"]: a["answers"] for a in answers}
        for row in cat["citation_domains"][:limit]:
            domain, dtype, responses, questions, models_n, by_model_counts, urls = row
            urls_out = [{"url": u, "title": t, "responses": r} for (u, t, r) in urls[:urls_per]]
            by_model = [{"model_id": m["model_id"], "responses": by_model_counts[i] if i < len(by_model_counts) else 0,
                         "questions": min(questions, 4), "answers": max_answers_by_model.get(m["model_id"], 8)}
                        for i, m in enumerate(D.MODELS)]
            domains.append({
                "domain": domain, "type": dtype, "responses": responses, "questions": questions,
                "models": models_n, "by_model": by_model, "urls": urls_out,
            })
        return {
            "meta": _meta(), "category": self._category_object(cat),
            "week_start": week, "weeks": list(reversed(D.WEEKS)),
            "answers": answers, "types": types, "domains": domains,
        }

    # ---------------------------------------------------------------- entities
    def entity_search(self, params: dict) -> dict:
        q = (params.get("q") or "").strip()
        domain = (params.get("domain") or "").strip().lower()
        limit = max(1, min(int(params.get("limit") or 10), 20))
        if not q and not domain:
            raise ApiError(400, "VALIDATION_ERROR", "q 또는 domain 파라미터가 필요합니다.")
        results = []
        for name, info in self.registry.items():
            hay = name.lower()
            if domain:
                site = (D.WEBSITES.get(name) or "").lower()
                if domain not in site:
                    continue
            else:
                if len(q) < 2 and q not in name:
                    continue
                if q.lower() not in hay and q not in [a.lower() for a in D.ALIASES if D.ALIASES[a] == name] and q.lower() not in info["id"]:
                    continue
            categories = []
            for cat_key, cat in D.CATEGORIES.items():
                rank = next((i for i, (n, _s, _p) in enumerate(cat["ranking"], start=1) if n == name), None)
                if rank:
                    categories.append({
                        "key": cat_key, "name_ko": cat["name_ko"], "name_en": cat["name_en"],
                        "level": cat["level"], "geo_mode": cat["geo_mode"],
                    })
            kind = "exact" if name.lower() == q.lower() else ("alias" if q in D.ALIASES and D.ALIASES.get(q) == name else ("name" if q.lower() in hay else "semantic"))
            if name.lower() != q.lower() and q in D.ALIASES and D.ALIASES.get(q) == name:
                kind = "exact"
            score_summary = D.ENTITY_FACTS.get(name, {}).get("score_summary") or self._score_summary(name)
            results.append({
                "id": info["id"], "slug": name, "name": name, "type": ENTITY_TYPE_DEFAULT,
                "aliases": [a for a, c in D.ALIASES.items() if c == name],
                "website": D.WEBSITES.get(name), "region_id": None, "parent_entity_id": None,
                "categories": categories,
                "score_summary": score_summary,
                "match": {"kind": kind, "score": 1.0 if kind in ("exact", "alias") else 0.7},
            })
        results.sort(key=lambda r: (0 if r["match"]["kind"] in ("exact", "alias") else 1,
                                    0 if r["name"].lower() == q.lower() else 1,
                                    -(r["score_summary"].get("mentions_4w") or 0)))
        return {"meta": _meta(), "entities": results[:limit]}

    def _score_summary(self, name: str) -> dict:
        mentions = 0
        questions = 0
        trials = 0
        for cat_key, cat in D.CATEGORIES.items():
            ranking = {n: i for i, (n, _s, _p) in enumerate(cat["ranking"], start=1)}
            if name in ranking:
                vals = cat["mentions"].get(name)
                if vals:
                    mentions += sum(vals) // 4 * 4
                questions += sum(1 for slug, *_ in cat["question_list"] if slug in D.QUESTION_RESULTS)
                trials += 24 * max(1, questions)
        if name in D.ENTITY_FACTS:
            return D.ENTITY_FACTS[name]["score_summary"]
        if trials == 0:
            trials = 24
        return {"inclusion_rate_4w": round(min(1.0, mentions / max(1, trials)), 4), "trials_4w": trials,
                "mentions_4w": mentions, "questions": questions}

    def _entity_ranked_categories(self, name: str) -> list[dict]:
        out = []
        for cat_key, cat in D.CATEGORIES.items():
            for i, (n, score, _prev) in enumerate(cat["ranking"], start=1):
                if n == name:
                    out.append({"cat": cat, "key": cat_key, "rank": i, "score": score})
        return out

    def entity_detail(self, identifier: str, params: dict) -> dict:
        name = self.resolve_entity(identifier)
        info = self.registry[name]
        ranked = self._entity_ranked_categories(name)
        primary = ranked[0] if ranked else None
        categories = []
        for item in ranked:
            cat = item["cat"]
            categories.append({
                "key": item["key"], "name_ko": cat["name_ko"], "name_en": cat["name_en"],
                "level": cat["level"], "geo_mode": cat["geo_mode"],
                "description": cat["name_ko"],
            })
        entity = {
            "id": info["id"], "slug": name, "name": name, "type": ENTITY_TYPE_DEFAULT,
            "aliases": [a for a, c in D.ALIASES.items() if c == name],
            "website": D.WEBSITES.get(name), "region_id": None, "parent_entity_id": None,
            "categories": categories, "description": D.DESCRIPTIONS.get(name, ""),
            "region": None, "parent": None,
            "score_summary": D.ENTITY_FACTS.get(name, {}).get("score_summary") or self._score_summary(name),
        }
        # 상세 스키마의 카테고리 순위 목록
        entity["categories"] = [
            {"key": item["key"], "name_ko": item["cat"]["name_ko"], "name_en": item["cat"]["name_en"],
             "level": item["cat"]["level"], "geo_mode": item["cat"]["geo_mode"],
             "rank": item["rank"], "total": item["cat"]["brands"], "score": item["score"],
             "mentions_4w": (D.ENTITY_FACTS.get(name, {}).get("category_mentions", {}).get(item["key"])
                             or (sum(item["cat"]["mentions"].get(name, [])) or 0)),
             "questions": item["cat"]["questions"]}
            for item in ranked
        ]
        _ = primary
        return {"meta": _meta(), "entity": entity}

    def entity_history(self, identifier: str, params: dict) -> dict:
        name = self.resolve_entity(identifier)
        weeks_n = max(1, min(int(params.get("weeks") or 26), 104))
        max_categories = max(1, min(int(params.get("categories") or 8), 30))
        cats = []
        for item in self._entity_ranked_categories(name)[:max_categories]:
            cat = item["cat"]
            series = self._history_lookup(cat, name)
            tail = series[-len(D.WEEKS):]
            points = []
            for idx, week in enumerate(D.WEEKS[-weeks_n:]):
                pos = len(D.WEEKS) - len(D.WEEKS[-weeks_n:]) + idx
                rank = tail[pos] if pos < len(tail) else None
                points.append({"week_start": week, "methodology_version": D.EDITION["methodology_version"],
                               "rank": rank, "total": cat["brands"]})
            cats.append({"category": self._category_object(cat), "points": points})
        return {"meta": _meta(), "entity": {"id": D.entity_id(name), "slug": name, "name": name}, "categories": cats}

    def entity_graph(self, identifier: str, params: dict) -> dict:
        name = self.resolve_entity(identifier)
        limit = max(1, min(int(params.get("limit") or 30), 100))
        co = []
        seen = set()
        for cat in D.CATEGORIES.values():
            if name in cat["comentions"]:
                _answers, neighbors = cat["comentions"][name]
                for other, count in neighbors:
                    other = _canon(other)
                    if other in seen:
                        continue
                    seen.add(other)
                    co.append({"id": D.entity_id(other), "slug": other, "name": other,
                               "answers": count, "questions": 3, "surfaces": 4})
            for other, (answers, neighbors) in cat["comentions"].items():
                for nb, count in neighbors:
                    if _canon(nb) == name and other not in seen:
                        seen.add((other))
                        co.append({"id": D.entity_id(other), "slug": other, "name": other,
                                   "answers": count, "questions": 3, "surfaces": 4})
        co.sort(key=lambda c: -c["answers"])
        sources = []
        for cat in D.CATEGORIES.values():
            for domain, pairs in cat["source_brand"].items():
                for n, count in pairs:
                    if _canon(n) == name:
                        info = next((d for d in cat["citation_domains"] if d[0] == domain), None)
                        sources.append({"domain": domain, "type": info[1] if info else "other",
                                        "answers": count, "questions": min(count, 4), "surfaces": min(count, 5)})
        dedup = {}
        for s in sources:
            if s["domain"] not in dedup or s["answers"] > dedup[s["domain"]]["answers"]:
                dedup[s["domain"]] = s
        sources = sorted(dedup.values(), key=lambda s: -s["answers"])
        return {
            "meta": _meta(), "entity": {"id": D.entity_id(name), "slug": name, "name": name},
            "scope": "national", "window": {"to_week": D.EDITION["week_start"], "weeks": 4},
            "co_mentions": co[:limit], "sources": sources[:limit],
        }

    def entity_overview(self, identifier: str, params: dict) -> dict:
        name = self.resolve_entity(identifier)
        detail = self.entity_detail(name, params)["entity"]
        ranked = self._entity_ranked_categories(name)
        ranking_rank = {}
        for cat in D.CATEGORIES.values():
            for i, (n, _s, _p) in enumerate(cat["ranking"], start=1):
                if n not in ranking_rank:
                    ranking_rank[n] = i

        # 카테고리별 순위
        categories = detail["categories"]

        # 질문별 성적
        questions = []
        for item in ranked:
            cat = item["cat"]
            for slug, text, _intent, _topic in cat["question_list"]:
                stats = self._question_entity_stats(cat, slug, name)
                if stats is None:
                    continue
                questions.append(stats)
        for extra in D.ENTITY_EXTRA_QUESTIONS.get(name, []):
            models = []
            for m in D.MODELS:
                k = extra.get("model_mentions", {}).get(m["model_id"], 0)
                r = extra.get("model_ranks", {}).get(m["model_id"])
                models.append({"model_id": m["model_id"], "trials": 4, "mentions": k, "mean_rank": r, "cited": None})
            questions.append({
                "slug": extra["slug"], "text": extra["text"], "status": "active",
                "from_week": "2026-11-22", "to_week": D.EDITION["week_start"],
                "inclusion_rate_4w": round(extra["inclusion_rate_4w"], 4), "mean_rank": extra["mean_rank"],
                "overall_rank": extra["mean_rank"], "score": extra["score"], "mentioned": extra["mentioned"],
                "answers": extra["answers"], "category_key": extra["category_key"], "models": models,
            })
        questions.sort(key=lambda q: (-(q.get("inclusion_rate_4w") or 0), q.get("mean_rank") or 999))
        questions = questions[:10]

        # 함께 언급된 브랜드
        co_out = []
        seen = set()
        for cat in D.CATEGORIES.values():
            if name in cat["comentions"]:
                _answers, neighbors = cat["comentions"][name]
                for other, count in neighbors:
                    other = _canon(other)
                    if other in seen:
                        continue
                    seen.add(other)
                    co_out.append({"id": D.entity_id(other), "slug": other, "name": other,
                                   "answers": count, "questions": 3, "surfaces": 4})
            for other, (answers, neighbors) in cat["comentions"].items():
                for nb, count in neighbors:
                    if _canon(nb) == name and other not in seen:
                        seen.add(other)
                        co_out.append({"id": D.entity_id(other), "slug": other, "name": other,
                                       "answers": count, "questions": 3, "surfaces": 4})
        co_out.sort(key=lambda c: -c["answers"])

        # 인용 출처
        sources_dedup = {}
        for cat in D.CATEGORIES.values():
            for domain, pairs in cat["source_brand"].items():
                for n, count in pairs:
                    if _canon(n) == name:
                        info = next((d for d in cat["citation_domains"] if d[0] == domain), None)
                        existing = sources_dedup.get(domain)
                        if existing is None or count > existing["answers"]:
                            sources_dedup[domain] = {
                                "domain": domain, "type": info[1] if info else "other",
                                "answers": count, "questions": min(count, 4), "surfaces": min(count, 5),
                            }
        sources = sorted(sources_dedup.values(), key=lambda s: -s["answers"])

        # 4주 추이
        trend = []
        for item in ranked[:3]:
            cat = item["cat"]
            series = self._history_lookup(cat, name)
            tail = series[-len(D.WEEKS):]
            points = []
            for idx, week in enumerate(D.WEEKS[-4:]):
                pos = len(D.WEEKS) - 4 + idx
                rank = tail[pos] if pos < len(tail) else None
                points.append({"week_start": week, "methodology_version": D.EDITION["methodology_version"],
                               "rank": rank, "total": cat["brands"]})
            trend.append({"category": self._category_object(cat), "points": points})

        # 지역 순위 (데모 보완값)
        regions = []
        primary_key = ranked[0]["key"] if ranked else None
        for i, (rid, rname, rank, score) in enumerate(D.DEMO_REGIONS.get(name, [])):
            regions.append({
                "region_id": rid, "region_slug": rid, "region_name": rname, "category_key": primary_key,
                "question_id": f"places-cafes--{rid}" if primary_key == "places-cafes" else f"services-restaurant-brands--{rid}",
                "rank": rank, "score": score, "week_start": D.EDITION["week_start"],
            })

        runs = [{
            "id": "run-demo-2026-51", "week_start": D.EDITION["week_start"], "scope": "national", "language": "ko",
            "trigger_type": "scheduled", "status": "completed", "questions_total": 6530, "questions_completed": 6530,
            "started_at": "2026-12-13T00:05:00+09:00", "completed_at": "2026-12-14T01:40:00+09:00",
            "routes": {"batch": 0, "direct": 0, "openrouter": 0},
        }]

        return {
            "meta": _meta(), "entity": detail, "categories": categories, "questions": questions,
            "co_mentions": co_out, "sources": sources, "regions": regions, "trend": trend,
            "runs": runs, "partial": [],
        }

    def _question_entity_stats(self, cat: dict, slug: str, name: str) -> Optional[dict]:
        results = self._build_question_results(cat, slug)
        overall = results["_overall"]  # 내부 계산용
        match = next((row for row in overall if row["name"] == name), None)
        responses = {r["model_id"]: r for r in results["responses"]}
        models = []
        ranks = []
        mention_any = False
        for m in D.MODELS:
            resp = responses.get(m["model_id"])
            rank = None
            if resp:
                ent = next((e for e in resp["entities"] if e["name"] == name), None)
                if ent:
                    rank = ent["rank"]
                    mention_any = True
                    ranks.append(rank)
            models.append({"model_id": m["model_id"], "trials": 4,
                           "mentions": 4 if rank is not None else 0,
                           "mean_rank": rank, "cited": None})
        if match is None and not mention_any:
            return None
        rank_value = match["rank"] if match else None
        mentioned = match["mentioned"] if match else (4 if mention_any else 0)
        answers = match["answers_total"] if match else 24
        score = match["score"] if match else None
        return {
            "slug": slug, "text": results["question"]["text"], "status": "active",
            "from_week": "2026-11-22", "to_week": D.EDITION["week_start"],
            "inclusion_rate_4w": round(mentioned / answers, 4) if answers else 0,
            "mean_rank": rank_value, "overall_rank": rank_value, "score": score,
            "mentioned": mentioned, "answers": answers, "category_key": cat["key"], "models": models,
        }

    # --------------------------------------------------------------- questions
    def question_results(self, slug: str, params: dict) -> dict:
        info = D.QUESTION_RESULTS.get(slug)
        if info:
            # 어느 카테고리 질문인지 찾기
            cat = next((c for c in D.CATEGORIES.values() if any(q[0] == slug for q in c["question_list"])), None)
            if cat is None:
                raise ApiError(404, "NOT_FOUND", f"질문을 찾을 수 없습니다: {slug}")
            return self._format_question_results(cat, slug)
        for cat in D.CATEGORIES.values():
            if any(q[0] == slug for q in cat["question_list"]):
                return self._format_question_results(cat, slug)
        raise ApiError(404, "NOT_FOUND", f"질문을 찾을 수 없습니다: {slug}")

    def question_history(self, slug: str, params: dict) -> dict:
        results = self.question_results(slug, params)
        entities = []
        for row in results["_overall"][:10]:
            entities.append({
                "id": row["id"], "slug": row["slug"], "name": row["name"],
                "points": [{"week_start": w,
                            "entity_id": row["id"],
                            "model_id": None,
                            "mentioned": (row["rank"] or 99) <= 10,
                            "rank": max(1, (row["rank"] or 5) + (len(D.WEEKS) - 1 - i) % 3 - 1)}
                           for i, w in enumerate(D.WEEKS[-8:])],
            })
        return {"meta": _meta(), "question": {"slug": slug, "status": "active"}, "entities": entities}

    def _build_question_results(self, cat: dict, slug: str) -> dict:
        q_meta = next((q for q in cat["question_list"] if q[0] == slug), None)
        text = q_meta[1] if q_meta else slug
        intent = q_meta[2] if q_meta else "best"
        topic = q_meta[3] if q_meta else ""

        curated = D.QUESTION_RESULTS.get(slug)
        if curated:
            overall = []
            for i, (raw_name, score, mentioned, answers) in enumerate(curated["overall"], start=1):
                name = _canon(raw_name)
                overall.append({"id": D.entity_id(name), "slug": name, "name": name, "rank": i,
                                "score": score, "mentioned": mentioned, "answers_total": answers})
            answers_map = curated["answers"]
            answers_total = curated["answers_total"]
            week_start = curated.get("week_start", D.EDITION["week_start"])
            from_week = "2026-11-22"
        else:
            # 공개 답변이 없는 질문은 AI별 언급 표(4주)로 같은 모양의 답변을 구성한다 (데모)
            mentions = cat["mentions"]
            ranking = [n for n, _s, _p in cat["ranking"]]
            candidates = [n for n in ranking if n in mentions]
            overall = []
            for i, name in enumerate(ranking[:8], start=1):
                score = round(next(s for n, s, _p in cat["ranking"] if n == name) * 0.86, 1)
                vals = mentions.get(name)
                mentioned = min(24, max(2, round(sum(vals) / 4))) if vals else 2
                overall.append({"id": D.entity_id(name), "slug": name, "name": name, "rank": i,
                                "score": score, "mentioned": mentioned, "answers_total": 24})
            answers_map = {}
            for idx, m in enumerate(D.MODELS):
                ordered = sorted(candidates, key=lambda n: (-(mentions[n][idx] if idx < len(mentions[n]) else 0),
                                                             ranking.index(n)))[:6]
                if len(ordered) < 5:
                    for n in ranking:
                        if n not in ordered:
                            ordered.append(n)
                        if len(ordered) >= 5:
                            break
                answers_map[m["model_id"]] = {"entities": ordered, "citations": ["blog.naver.com", "a-ha.io"]}
            answers_total = 24
            week_start = D.EDITION["week_start"]
            from_week = "2026-11-22"

        responses = []
        for m in D.MODELS:
            ans = answers_map.get(m["model_id"])
            if not ans:
                continue
            seen = set()
            entities = []
            for raw in ans["entities"]:
                name = _canon(raw)
                if name in seen:
                    continue
                seen.add(name)
                entities.append({"id": D.entity_id(name), "slug": name, "name": name,
                                 "rank": len(entities) + 1, "role": "answer"})
            citations = []
            for domain in ans.get("citations", []):
                url, title = D.CITATION_INFO.get(domain, (f"https://{domain}/", domain))
                dtype = "other"
                for cat2 in D.CATEGORIES.values():
                    hit = next((d for d in cat2["citation_domains"] if d[0] == domain), None)
                    if hit:
                        dtype = hit[1]
                        break
                citations.append({"url": url, "domain": domain, "title": title, "type": dtype, "status": "ok"})
            responses.append({
                "model_id": m["model_id"], "measured_at": f"{week_start}T09:00:00+09:00",
                "week_start": week_start, "route": "direct", "search_location": None,
                "response_text": self._response_text(entities),
                "entities": entities, "citations": citations, "status": "ok",
            })

        # cells_4w (엔티티별·모델별 4주 셀)
        cell_entities = []
        for row in overall[:10]:
            cells = []
            for m in D.MODELS:
                resp = next((r for r in responses if r["model_id"] == m["model_id"]), None)
                ent = next((e for e in (resp["entities"] if resp else []) if e["name"] == row["name"]), None)
                cells.append({"model_id": m["model_id"], "trials": 4,
                              "mentions": 4 if ent else 0,
                              "mean_rank": ent["rank"] if ent else None, "cited": None})
            cell_entities.append({"id": row["id"], "slug": row["slug"], "name": row["name"], "cells": cells})

        return {
            "question": {
                "id": f"q-{slug}", "slug": slug, "text": text, "status": "active", "replaced_by": None,
                "region_id": None, "intent": intent, "topic": topic, "categories": [cat["key"]],
                "week_start": week_start, "methodology_version": D.EDITION["methodology_version"],
            },
            "week_start": week_start, "methodology_version": D.EDITION["methodology_version"],
            "models": [{"model_id": m["model_id"], "name": m["name"], "provider": m["provider"],
                        "weight": m["weight"], "web_search": m["web_search"], "collection": m["collection"]}
                       for m in D.MODELS],
            "responses": responses,
            "cells_4w": {"from_week": from_week, "to_week": week_start, "cells": [], "entities": cell_entities},
            "meta": _meta(),
            "_overall": overall, "_answers_total": answers_total, "_category_key": cat["key"],
        }

    def _format_question_results(self, cat: dict, slug: str) -> dict:
        payload = self._build_question_results(cat, slug)
        overall = payload.pop("_overall")
        payload.pop("_answers_total", None)
        payload.pop("_category_key", None)
        payload["overall"] = overall  # 레이더가 쓰는 질문별 종합 순위 (실API에서는 cells_4w 로 계산)
        return payload

    @staticmethod
    def _response_text(entities: list[dict]) -> str:
        names = [e["name"] for e in entities]
        if not names:
            return "답변에서 브랜드를 찾지 못했습니다."
        if len(names) == 1:
            return f"{names[0]}를 추천했습니다."
        tail = ", ".join(names[1:5])
        more = f" 등 {len(names)}개 브랜드를 언급했습니다." if len(names) > 5 else " 순으로 언급했습니다."
        return f"{names[0]}를 가장 먼저 추천했습니다. 이어서 {tail}{more}"

    # ------------------------------------------------------------------- meta
    def models(self, params: dict) -> dict:
        return {
            "meta": _meta(),
            "models": [{"model_id": m["model_id"], "name": m["name"], "provider": m["provider"],
                        "weight": m["weight"], "effective_from": "2026-12-06", "web_search": m["web_search"],
                        "collection": m["collection"]} for m in D.MODELS],
            "retired": [],
        }

    def runs(self, params: dict) -> dict:
        weeks_n = max(1, min(int(params.get("weeks") or 4), 26))
        weeks = list(reversed(D.WEEKS))[:weeks_n]
        runs = []
        for w in weeks:
            runs.append({
                "id": f"run-{w}", "week_start": w, "scope": "national", "language": "ko",
                "trigger_type": "scheduled", "status": "completed", "questions_total": 6530,
                "questions_completed": 6530, "started_at": f"{w}T00:05:00+09:00",
                "completed_at": f"{w}T23:40:00+09:00", "routes": {"batch": 0, "direct": 0, "openrouter": 0},
            })
        return {"meta": _meta(), "runs": runs}

    def regions(self, params: dict) -> dict:
        out = []
        for r in D.REGION_MASTER:
            leaves = []
            if r["level"] == "sido":
                leaves.append({"key": "places-cafes", "published": True, "weeks_measured": 8})
                leaves.append({"key": "services-restaurant-brands", "published": True, "weeks_measured": 8})
            out.append({**r, "aliases": [], "leaves": leaves})
        return {"meta": _meta(), "regions": out}

    def methodology(self, params: dict) -> dict:
        return {
            "meta": _meta(),
            "current": {"version": "7.1", "effective_from": "2026-12-13"},
            "next": None,
            "changelog": [{"version": "7.1", "date": "2026-12-06", "summary": "이름 띄어쓰기 차이 매칭 보완", "url": "https://www.genrank.com/methodology"}],
        }

    def sources(self, params: dict) -> dict:
        # 전체 지수 출처 요약 (데모: 외식 프랜차이즈 기준)
        cat = D.CATEGORIES["services-restaurant-brands"]
        citations = self.category_citations(cat["key"], {"limit": 20, "urls": 0})
        return {"meta": _meta(), "scope": "all", "week_start": D.EDITION["week_start"],
                "weeks": list(reversed(D.WEEKS)), "surfaces": citations["answers"],
                "types": citations["types"], "domains": citations["domains"]}

    # ---------------------------------------------------------------- routing
    def get(self, path: str, params: dict) -> Any:
        params = params or {}
        path = "/" + path.strip("/")
        if path == "/categories":
            return self.list_categories(params)
        if path == "/models":
            return self.models(params)
        if path == "/runs":
            return self.runs(params)
        if path == "/regions":
            return self.regions(params)
        if path == "/methodology":
            return self.methodology(params)
        if path == "/sources":
            return self.sources(params)
        if path == "/entities/search":
            return self.entity_search(params)

        m = re.fullmatch(r"/categories/([^/]+)", path)
        if m:
            return self.category_detail(m.group(1), params)
        m = re.fullmatch(r"/categories/([^/]+)/rankings", path)
        if m:
            return self.category_rankings(m.group(1), params)
        m = re.fullmatch(r"/categories/([^/]+)/history", path)
        if m:
            return self.category_history(m.group(1), params)
        m = re.fullmatch(r"/categories/([^/]+)/graph", path)
        if m:
            return self.category_graph(m.group(1), params)
        m = re.fullmatch(r"/categories/([^/]+)/matrix", path)
        if m:
            return self.category_matrix(m.group(1), params)
        m = re.fullmatch(r"/categories/([^/]+)/questions", path)
        if m:
            return self.category_questions(m.group(1), params)
        m = re.fullmatch(r"/categories/([^/]+)/citations", path)
        if m:
            return self.category_citations(m.group(1), params)
        m = re.fullmatch(r"/entities/([^/]+)", path)
        if m:
            return self.entity_detail(m.group(1), params)
        m = re.fullmatch(r"/entities/([^/]+)/overview", path)
        if m:
            return self.entity_overview(m.group(1), params)
        m = re.fullmatch(r"/entities/([^/]+)/history", path)
        if m:
            return self.entity_history(m.group(1), params)
        m = re.fullmatch(r"/entities/([^/]+)/graph", path)
        if m:
            return self.entity_graph(m.group(1), params)
        m = re.fullmatch(r"/questions/([^/]+)/results", path)
        if m:
            return self.question_results(m.group(1), params)
        m = re.fullmatch(r"/questions/([^/]+)/history", path)
        if m:
            return self.question_history(m.group(1), params)
        raise ApiError(404, "NOT_FOUND", f"데모 백엔드에 없는 경로입니다: {path}")
