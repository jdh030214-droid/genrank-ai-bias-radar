"""레이더 자체 분석 지표 (순수 함수 모음).

GenRank.com API는 카운트(답변 수·언급 수·시험 수)를 공개한다.
이 모듈은 그 카운트를 그대로 보여 주는 데서 멈추지 않고, 사용자가 혼자서는
만들기 어려운 판단(합의도, 모델 편향, 4주 모멘텀, 출처 쏠림, 경쟁 구도)을
계산한다. 계산식은 화면과 README에 공개하며, 결과는 '레이더 자체 분석'으로
명시해 GenRank.com 공식 수치와 구분한다.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date, timedelta
from typing import Any, Iterable, Optional

TYPE_LABELS = {
    "portal": "포털", "social": "소셜", "community": "커뮤니티", "directory": "리뷰·중개 플랫폼",
    "shopping": "쇼핑", "media": "언론", "reference": "레퍼런스", "public": "공공", "other": "그 외",
}


def particle(word: str, pair: str) -> str:
    """한국어 조사 선택. pair는 '은/는', '을/를', '이/가' 형태."""
    with_b, without_b = pair.split("/")
    text = (word or "").strip()
    if not text:
        return without_b
    last = text[-1]
    if "가" <= last <= "힣":
        has_batchim = (ord(last) - 0xAC00) % 28 != 0
    elif last.isdigit():
        has_batchim = last in "013678"
    else:
        has_batchim = False
    return with_b if has_batchim else without_b


def josa(word: str, pair: str) -> str:
    """'단어' + 조사 (따옴표 포함)"""
    return f"'{word}'{particle(word, pair)}"


def week_label_from_start(week_start: str) -> str:
    """GenRank 주(일요일 시작)를 'YYYY-WW' 라벨로. 주의 토요일의 ISO 주차를 쓴다.

    2026-12-13(일)~12-19(토) → ISO 2026-W51 → '2026-51' (GenRank 표기와 일치)
    """
    try:
        day = date.fromisoformat(week_start) + timedelta(days=6)
        iso = day.isocalendar()
        return f"{iso.year}-{iso.week:02d}"
    except (ValueError, TypeError):
        return str(week_start or "")


def safe_float(value: Any, default: Optional[float] = None) -> Optional[float]:
    try:
        if value is None or value == "":
            return default
        number = float(value)
        if number != number:  # NaN
            return default
        return number
    except (TypeError, ValueError):
        return default


def _entity_list(response: dict) -> list[dict]:
    entities = response.get("entities") or []
    cleaned = []
    for e in entities:
        if not isinstance(e, dict):
            continue
        if e.get("role") not in (None, "answer"):
            continue
        cleaned.append({
            "id": e.get("id") or e.get("slug") or e.get("name"),
            "slug": e.get("slug") or e.get("name"),
            "name": e.get("name") or e.get("slug") or "",
            "rank": e.get("rank"),
        })
    cleaned.sort(key=lambda e: (e["rank"] if isinstance(e["rank"], (int, float)) else 9999))
    # 같은 순위가 겹칠 때(동률)를 표시하기 위해 순번을 다시 매기지 않고 원래 rank를 유지한다.
    return cleaned


def _ordered_unique_by_rank(entities: list[dict]) -> list[dict]:
    seen = set()
    out = []
    for e in entities:
        key = e.get("id") or e["name"]
        if key in seen:
            continue
        seen.add(key)
        out.append(e)
    return out


def consensus_analysis(question_results: dict) -> dict:
    """질문 하나에 대한 AI 서비스 6곳의 합의 vs 편향 진단."""
    models_in = question_results.get("models") or []
    responses = {r.get("model_id"): r for r in (question_results.get("responses") or []) if isinstance(r, dict)}

    model_order = []
    for m in models_in:
        if isinstance(m, dict) and m.get("model_id"):
            model_order.append({
                "model_id": m["model_id"], "name": m.get("name") or m["model_id"],
                "provider": m.get("provider") or "", "weight": safe_float(m.get("weight"), 0.0) or 0.0,
            })
    if not model_order:
        for model_id in responses:
            model_order.append({"model_id": model_id, "name": model_id, "provider": "", "weight": 1.0})

    model_rows = []
    top_pick_counter: Counter = Counter()
    top_pick_weight: defaultdict = defaultdict(float)
    total_weight = 0.0
    answered = 0

    for m in model_order:
        resp = responses.get(m["model_id"]) or {}
        status = resp.get("status") or ("ok" if resp else "empty")
        entities = _ordered_unique_by_rank(_entity_list(resp)) if resp else []
        top_pick = entities[0] if entities else None
        ties = [e for e in entities if top_pick and e.get("rank") == top_pick.get("rank")]
        citations = resp.get("citations") or []
        row = {
            "model_id": m["model_id"], "name": m["name"], "provider": m["provider"], "weight": m["weight"],
            "status": status,
            "top_pick": {"id": top_pick["id"], "name": top_pick["name"]} if top_pick else None,
            "top_ties": [{"id": t["id"], "name": t["name"]} for t in ties[1:3]] if len(ties) > 1 else [],
            "top_entities": [{"id": e["id"], "name": e["name"], "rank": e["rank"]} for e in entities[:6]],
            "citations_count": len(citations),
            "citation_domains": sorted({c.get("domain") for c in citations if isinstance(c, dict) and c.get("domain")}),
            "agrees": False,
        }
        if status == "ok" and top_pick:
            answered += 1
            total_weight += m["weight"] or 0.0
            top_pick_counter[top_pick["name"]] += 1
            top_pick_weight[top_pick["name"]] += (m["weight"] or 0.0)
        model_rows.append(row)

    consensus_name = None
    if top_pick_counter:
        consensus_name = max(top_pick_counter.items(), key=lambda kv: (kv[1], round(top_pick_weight[kv[0]], 4)))[0]
    agree_rows = [r for r in model_rows if r["top_pick"] and r["top_pick"]["name"] == consensus_name]
    agree_count = len(agree_rows)
    agree_weight_share = round(sum(r["weight"] for r in agree_rows) / total_weight, 4) if total_weight > 0 else 0.0
    for r in model_rows:
        r["agrees"] = bool(r["top_pick"] and r["top_pick"]["name"] == consensus_name)

    if answered == 0:
        verdict, verdict_key = "응답 없음", "none"
    elif agree_count == answered:
        verdict, verdict_key = "만장일치", "unanimous"
    elif agree_weight_share >= 0.666:
        verdict, verdict_key = "강한 합의", "strong"
    elif agree_count * 2 > answered:
        verdict, verdict_key = "약한 합의", "lean"
    else:
        verdict, verdict_key = "엇갈림", "split"

    # 브랜드별 모델 순위 매트릭스
    overall_map = {}
    for i, row in enumerate(question_results.get("overall") or [], start=1):
        if isinstance(row, dict) and row.get("name"):
            overall_map[row["name"]] = {"rank": row.get("rank") or i, "score": safe_float(row.get("score")),
                                        "mentioned": row.get("mentioned"), "answers_total": row.get("answers_total")}

    name_to_id = {}
    all_names = []
    per_model_ranks: dict[str, dict[str, Optional[int]]] = defaultdict(dict)
    # 전체 엔티티 목록: overall + 모든 응답
    if overall_map:
        all_names.extend(overall_map.keys())
    for r in model_rows:
        resp = responses.get(r["model_id"]) or {}
        ents = _ordered_unique_by_rank(_entity_list(resp)) if resp else []
        for e in ents:
            name_to_id[e["name"]] = e["id"]
            if e["name"] not in all_names:
                all_names.append(e["name"])
    # 응답에서 잘린 뒤쪽 순위도 cells_4w 엔티티로 보완
    for ent in ((question_results.get("cells_4w") or {}).get("entities") or []):
        if isinstance(ent, dict) and ent.get("name"):
            name_to_id.setdefault(ent["name"], ent.get("id") or ent.get("slug"))
            if ent["name"] not in all_names:
                all_names.append(ent["name"])

    for name in all_names:
        ranks = {}
        for r in model_rows:
            resp = responses.get(r["model_id"]) or {}
            ents = _ordered_unique_by_rank(_entity_list(resp)) if resp else []
            ent = next((e for e in ents if e["name"] == name), None)
            ranks[r["model_id"]] = ent["rank"] if ent else None
        per_model_ranks[name] = ranks

    def weighted_rank(name: str) -> Optional[float]:
        nums = []
        for r in model_rows:
            rk = per_model_ranks[name].get(r["model_id"])
            if rk is not None and r["weight"] > 0:
                nums.append((rk, r["weight"]))
        if not nums:
            return None
        return round(sum(rk * w for rk, w in nums) / sum(w for _rk, w in nums), 2)

    rank_matrix = []
    for name in all_names:
        ranks = per_model_ranks[name]
        present = [x for x in ranks.values() if isinstance(x, int)]
        base = overall_map.get(name, {})
        overall_rank = base.get("rank")
        if overall_rank is None:
            wr = weighted_rank(name)
            overall_rank = wr
        rank_matrix.append({
            "id": name_to_id.get(name) or name,
            "name": name,
            "overall_rank": overall_rank,
            "overall_from_api": base.get("rank") is not None,
            "score": base.get("score"),
            "mentioned": base.get("mentioned"),
            "answers_total": base.get("answers_total"),
            "ranks": ranks,
            "min": min(present) if present else None,
            "max": max(present) if present else None,
            "spread": (max(present) - min(present)) if len(present) >= 2 else None,
            "mentioned_models": len(present),
            "missing_models": answered - len(present),
        })
    rank_matrix.sort(key=lambda r: (r["overall_rank"] is None,
                                    r["overall_rank"] if r["overall_rank"] is not None else 9999,
                                    -r["mentioned_models"]))
    rank_matrix = rank_matrix[:10]

    # 편향 메모
    bias_notes = []
    for r in model_rows:
        if r["status"] == "ok" and r["top_pick"] and not r["agrees"] and consensus_name:
            bias_notes.append({
                "kind": "divergent_first",
                "model": r["name"],
                "text": f"{r['name']}{particle(r['name'], '은/는')} {josa(r['top_pick']['name'], '을/를')} 1순위로 꼽아 합의된 1순위 {josa(consensus_name, '과/와')} 갈렸습니다.",
            })
    biggest = max((r for r in rank_matrix if r["spread"] is not None), key=lambda r: r["spread"], default=None)
    if biggest and biggest["spread"] >= 2:
        hi_model = next((r["name"] for r in model_rows if r["model_id"] in
                         [k for k, v in biggest["ranks"].items() if v == biggest["min"]]), "")
        lo_model = next((r["name"] for r in model_rows if r["model_id"] in
                         [k for k, v in biggest["ranks"].items() if v == biggest["max"]]), "")
        bias_notes.append({
            "kind": "rank_spread",
            "model": hi_model,
            "text": f"{josa(biggest['name'], '은/는')} {hi_model} {biggest['min']}위 ↔ {lo_model} {biggest['max']}위로 AI별 격차가 {biggest['spread']}계단입니다.",
        })
    missing_note = next((r for r in rank_matrix[:5] if r["missing_models"] > 0 and r["mentioned_models"] > 0), None)
    if missing_note:
        absent = [mr["name"] for mr in model_rows if missing_note["ranks"].get(mr["model_id"]) is None]
        if absent:
            bias_notes.append({
                "kind": "missing",
                "model": absent[0],
                "text": f"{josa(missing_note['name'], '은/는')} 다른 AI에서는 언급됐지만 {', '.join(absent)} 답변에는 없었습니다.",
            })

    if consensus_name and answered:
        if verdict_key == "unanimous":
            headline = f"AI {answered}곳 모두 {josa(consensus_name, '을/를')} 1순위로 꼽았습니다."
        elif verdict_key in ("strong", "lean"):
            headline = f"AI {answered}곳 중 {agree_count}곳이 {josa(consensus_name, '을/를')} 1순위로 꼽았습니다."
        else:
            picks = []
            for name, _cnt in top_pick_counter.most_common():
                picks.append(f"'{name}' {top_pick_counter[name]}곳")
            headline = f"1순위가 갈렸습니다 — {', '.join(picks[:3])}."
    else:
        headline = "이 질문에는 표시할 AI 응답이 없습니다."

    return {
        "answered_models": answered,
        "model_count": len(model_rows),
        "consensus_pick": {"name": consensus_name} if consensus_name else None,
        "agree_count": agree_count,
        "agree_weight_share": agree_weight_share,
        "verdict": verdict,
        "verdict_key": verdict_key,
        "headline": headline,
        "models": model_rows,
        "rank_matrix": rank_matrix,
        "bias_notes": bias_notes,
    }


def momentum_analysis(rankings: list[dict], history: Optional[dict], top_n: int = 10) -> dict:
    """4주 모멘텀: 카테고리 순위 행 + 최근 4주(가능하면 8주) 추이."""
    rankings = [r for r in (rankings or []) if isinstance(r, dict)]
    hist_entities: dict[str, dict] = {}
    weeks: list[str] = []
    if history:
        weeks = [w.get("week_start") for w in (history.get("weeks") or []) if isinstance(w, dict) and w.get("week_start")]
        # 1) 엔티티 안의 points (데모 백엔드·문서의 예시 모양)
        for ent in history.get("entities") or []:
            if not isinstance(ent, dict):
                continue
            key = ent.get("id") or ent.get("slug") or ent.get("name")
            for p in ent.get("points") or []:
                if isinstance(p, dict) and p.get("week_start"):
                    hist_entities.setdefault(key, {})[p["week_start"]] = p.get("rank")
        # 2) 최상위 points 배열 (실 API v2는 points를 최상위에 두고 entities[].points 는 빈 배열)
        for p in history.get("points") or []:
            if not isinstance(p, dict) or not p.get("week_start"):
                continue
            key = p.get("entity_id") or p.get("id") or p.get("slug") or p.get("name")
            if key:
                hist_entities.setdefault(key, {})[p["week_start"]] = p.get("rank")

    rows = []
    for r in rankings[:top_n]:
        key = r.get("id") or r.get("slug") or r.get("name")
        series_map = hist_entities.get(key) or hist_entities.get(r.get("name")) or {}
        spark = [series_map.get(w) for w in weeks]
        latest_index = len(weeks) - 1 if weeks else None
        baseline = None
        baseline_week = None
        if latest_index is not None and latest_index >= 0:
            # 최근 4주 창(기본 4개 주)의 시작 주와 비교한다. 없으면 가까운 이전 주로 대체.
            for back in (3, 2, 1):
                idx = latest_index - back
                if idx >= 0 and spark[idx] is not None:
                    baseline = spark[idx]
                    baseline_week = weeks[idx]
                    break
        latest_rank = r.get("rank")
        delta_4w = (baseline - latest_rank) if (baseline is not None and latest_rank is not None) else None
        prev = r.get("previous_rank")
        delta_1w = (prev - latest_rank) if (prev is not None and latest_rank is not None) else None
        rows.append({
            "id": r.get("id"), "slug": r.get("slug"), "name": r.get("name"),
            "rank": latest_rank, "score": r.get("score"), "previous_rank": prev,
            "delta_1w": delta_1w, "delta_4w": delta_4w,
            "baseline_rank": baseline, "baseline_week": baseline_week,
            "spark": spark,
            "best_week": min((x for x in spark if x is not None), default=None),
        })

    ranked = [r for r in rows if r["rank"] is not None]
    risers = sorted([r for r in ranked if r["delta_4w"] is not None and r["delta_4w"] > 0],
                    key=lambda r: (-r["delta_4w"], r["rank"]))[:3]
    fallers = sorted([r for r in ranked if r["delta_4w"] is not None and r["delta_4w"] < 0],
                     key=lambda r: (r["delta_4w"], r["rank"]))[:3]

    chart_series = []
    for r in rows[:5]:
        chart_series.append({"id": r["id"], "name": r["name"], "ranks": r["spark"]})

    return {
        "weeks": weeks,
        "week_labels": [week_label_from_start(w) for w in weeks],
        "rows": rows,
        "risers": [{"name": r["name"], "delta": r["delta_4w"], "from": r["baseline_rank"], "to": r["rank"]} for r in risers],
        "fallers": [{"name": r["name"], "delta": r["delta_4w"], "from": r["baseline_rank"], "to": r["rank"]} for r in fallers],
        "series": chart_series,
        "leader": next(({"name": r["name"], "rank": r["rank"], "delta_4w": r["delta_4w"]} for r in ranked if r["rank"] == 1), None),
    }


def mentions_analysis(matrix: Optional[dict]) -> dict:
    """AI 서비스별 언급 표 → 브랜드별 언급률·편차(편향 신호)."""
    if not matrix:
        return {"surfaces": [], "rows": [], "most_polarized": None}
    surfaces = []
    for s in matrix.get("surfaces") or []:
        surfaces.append({"model_id": s.get("model_id"), "name": s.get("name") or s.get("model_id"),
                         "weight": safe_float(s.get("weight"), 0.0), "role": s.get("role") or "scored"})
    rows = []
    for row in matrix.get("rows") or []:
        cells_raw = {c.get("model_id"): c for c in (row.get("cells") or []) if isinstance(c, dict)}
        cells = []
        rates = []
        for s in surfaces:
            c = cells_raw.get(s["model_id"]) or {}
            trials = safe_float(c.get("trials"), 0.0) or 0.0
            mentions = safe_float(c.get("mentions"), 0.0) or 0.0
            rate = round(mentions / trials, 4) if trials > 0 else None
            cells.append({"model_id": s["model_id"], "mentions": int(mentions) if mentions == int(mentions) else mentions,
                          "trials": int(trials) if trials == int(trials) else trials, "rate": rate})
            if rate is not None:
                rates.append((s["model_id"], rate))
        highest = max(rates, key=lambda kv: kv[1]) if rates else None
        lowest = min(rates, key=lambda kv: kv[1]) if rates else None
        name_by_id = {s["model_id"]: s["name"] for s in surfaces}
        gap = round(highest[1] - lowest[1], 4) if rates else None
        rows.append({
            "id": row.get("id"), "slug": row.get("slug"), "name": row.get("name"),
            "rank": row.get("rank"), "pinned": bool(row.get("pinned")),
            "cells": cells,
            "total_mentions": (row.get("total") or {}).get("mentions"),
            "gap": gap,
            "highest": {"model_id": highest[0], "name": name_by_id.get(highest[0]), "rate": highest[1]} if highest else None,
            "lowest": {"model_id": lowest[0], "name": name_by_id.get(lowest[0]), "rate": lowest[1]} if lowest else None,
        })
    ranked_rows = [r for r in rows if r.get("rank") and r.get("gap") is not None]
    most = max(ranked_rows, key=lambda r: r["gap"], default=None)
    return {"surfaces": surfaces, "rows": rows[:15], "most_polarized": most}


def source_trace(citations: Optional[dict], graph: Optional[dict], max_brands: int = 8) -> dict:
    """인용 출처 영향력 역추적: 카테고리 출처 지형 + 브랜드별 출처 쏠림(lift)."""
    citations = citations or {}
    answers = citations.get("answers") or []
    total_answers = sum(safe_float(a.get("answers"), 0.0) or 0.0 for a in answers if isinstance(a, dict))
    total_answers = total_answers or 1.0

    cat_domains = []
    domain_share_map = {}
    for d in citations.get("domains") or []:
        if not isinstance(d, dict):
            continue
        responses = safe_float(d.get("responses"), 0.0) or 0.0
        share = round(responses / total_answers, 4)
        domain_share_map[d.get("domain")] = share
        cat_domains.append({
            "domain": d.get("domain"), "type": d.get("type") or "other",
            "type_label": TYPE_LABELS.get(d.get("type") or "other", "그 외"),
            "responses": int(responses) if responses == int(responses) else responses,
            "questions": d.get("questions"), "models": d.get("models"),
            "share": share,
            "urls": (d.get("urls") or [])[:2],
            "by_model": d.get("by_model") or [],
        })

    types = []
    type_total = 0.0
    for t in citations.get("types") or []:
        if not isinstance(t, dict):
            continue
        by_model = t.get("by_model") or []
        responses = sum(safe_float(x.get("responses"), 0.0) or 0.0 for x in by_model if isinstance(x, dict))
        type_total += responses
        types.append({"type": t.get("type") or "other",
                      "label": TYPE_LABELS.get(t.get("type") or "other", "그 외"),
                      "responses": int(responses) if responses == int(responses) else round(responses, 1)})
    for t in types:
        t["share"] = round(t["responses"] / type_total, 4) if type_total > 0 else 0

    graph = graph or {}
    nodes = graph.get("nodes") or []
    node_by_id = {n.get("id"): n for n in nodes if isinstance(n, dict)}
    sources_obj = graph.get("sources") or {}
    source_domains = sources_obj.get("domains") or []

    # 두 가지 모양을 모두 받는다.
    #  - 데모 백엔드: sources.domains[].links[] 안에 링크가 중첩
    #  - 실 API v2:  sources.links[] 가 평면 배열(domain, entity_id, answers)이고 domains[] 에는 링크가 없음
    domain_type_map: dict[str, str] = {}
    raw_links: list[dict] = []
    for d in source_domains:
        if not isinstance(d, dict):
            continue
        domain = d.get("domain")
        dtype = d.get("type") or "other"
        if domain:
            domain_type_map[domain] = dtype
        for link in d.get("links") or []:
            if isinstance(link, dict):
                raw_links.append({"domain": domain, "type": dtype,
                                  "entity_id": link.get("entity_id"), "answers": link.get("answers")})
    for link in sources_obj.get("links") or []:
        if not isinstance(link, dict):
            continue
        domain = link.get("domain")
        raw_links.append({"domain": domain,
                          "type": link.get("type") or domain_type_map.get(domain, "other"),
                          "entity_id": link.get("entity_id"), "answers": link.get("answers")})

    brand_sources: dict[str, dict[str, dict]] = {}
    for link in raw_links:
        domain = link.get("domain")
        ent_id = link.get("entity_id")
        if not domain or not ent_id:
            continue
        dtype = link.get("type") or "other"
        answers = safe_float(link.get("answers"), 0.0) or 0.0
        bucket = brand_sources.setdefault(ent_id, {})
        existing = bucket.get(domain)
        if existing is None or answers > existing["answers"]:
            bucket[domain] = {
                "domain": domain, "type": dtype,
                "type_label": TYPE_LABELS.get(dtype, "그 외"),
                "answers": answers,
            }

    brands = []
    ranked_nodes = [n for n in nodes if isinstance(n, dict) and n.get("rank") is not None]
    ranked_nodes.sort(key=lambda n: n["rank"])
    for node in ranked_nodes[:max_brands]:
        ent_id = node.get("id")
        node_answers = safe_float(node.get("answers"), 0.0) or 0.0
        entries = sorted((brand_sources.get(ent_id) or {}).values(), key=lambda x: -x["answers"])
        sources = []
        for s in entries[:6]:
            brand_share = round(s["answers"] / node_answers, 4) if node_answers > 0 else 0
            cat_share = domain_share_map.get(s["domain"], 0.0)
            lift = round(brand_share / cat_share, 2) if cat_share > 0 else None
            sources.append({
                "domain": s["domain"], "type": s["type"], "type_label": s["type_label"],
                "answers": int(s["answers"]) if s["answers"] == int(s["answers"]) else s["answers"],
                "brand_share": brand_share, "category_share": cat_share, "lift": lift,
            })
        top_share = sum(x["brand_share"] for x in sources[:3])
        brands.append({
            "id": ent_id, "name": node.get("name"), "rank": node.get("rank"),
            "answers": int(node_answers) if node_answers == int(node_answers) else node_answers,
            "sources": sources,
            "top3_share": round(top_share, 4),
        })

    # 출처 쏠림이 가장 큰 브랜드-도메인 조합
    lifted = []
    for b in brands:
        for s in b["sources"]:
            if s["lift"] is not None and s["answers"] >= 3:
                lifted.append({"brand": b["name"], "domain": s["domain"], "lift": s["lift"],
                               "answers": s["answers"], "brand_share": s["brand_share"],
                               "category_share": s["category_share"]})
    lifted.sort(key=lambda x: (-x["lift"], -x["answers"]))
    return {
        "total_answers_per_week": total_answers,
        "types": sorted(types, key=lambda t: -t["responses"]),
        "domains": cat_domains,
        "brands": brands,
        "top_lifts": lifted[:5],
    }


def comention_analysis(graph: Optional[dict]) -> dict:
    """동시 언급(Co-mention) 경쟁 구도와 클러스터."""
    if not graph:
        return {"window": None, "nodes": [], "edges": [], "clusters": [], "top_pairs": []}
    nodes_raw = [n for n in (graph.get("nodes") or []) if isinstance(n, dict)]
    edges_raw = [e for e in (graph.get("edges") or []) if isinstance(e, dict)]
    nodes = {n.get("id"): {"id": n.get("id"), "slug": n.get("slug"), "name": n.get("name"),
                           "rank": n.get("rank"), "answers": safe_float(n.get("answers"), 0.0) or 0.0,
                           "group": 0} for n in nodes_raw}

    edges = []
    adjacency: dict[str, list[tuple[str, float]]] = defaultdict(list)
    for e in edges_raw:
        a, b, ans = e.get("a"), e.get("b"), safe_float(e.get("answers"), 0.0) or 0.0
        if a in nodes and b in nodes and a != b:
            edges.append({"a": a, "b": b, "answers": ans})
            adjacency[a].append((b, ans))
            adjacency[b].append((a, ans))
    edges.sort(key=lambda x: -x["answers"])

    # 간단한 그리디 클러스터: 언급이 많은 노드부터 이웃과 묶는다
    assigned: dict[str, int] = {}
    group_id = 0
    order = sorted(nodes.values(), key=lambda n: -n["answers"])
    for node in order:
        nid = node["id"]
        if nid in assigned:
            continue
        group_id += 1
        assigned[nid] = group_id
        frontier = [nid]
        while frontier and len([x for x, g in assigned.items() if g == group_id]) < 6:
            cur = frontier.pop(0)
            neighbors = sorted(adjacency.get(cur, []), key=lambda kv: -kv[1])
            for nb, weight in neighbors:
                if nb not in assigned and weight >= 2:
                    assigned[nb] = group_id
                    frontier.append(nb)
                    break
    for node in nodes.values():
        node["group"] = assigned.get(node["id"], 0)

    clusters_map: dict[int, dict] = {}
    for node in nodes.values():
        g = node["group"]
        c = clusters_map.setdefault(g, {"id": g, "members": [], "answers": 0, "names": []})
        c["members"].append(node["id"])
        c["answers"] += node["answers"]
        c["names"].append(node["name"])
    clusters = []
    for c in clusters_map.values():
        names = sorted(c["names"], key=lambda n: -nodes_by_name(nodes, n)["answers"])
        label = " · ".join(names[:3])
        if len(names) > 3:
            label += f" 외 {len(names) - 3}개"
        clusters.append({"id": c["id"], "label": label, "members": c["members"], "size": len(c["members"]),
                         "answers": int(c["answers"])})

    top_pairs = []
    for e in edges[:5]:
        a_name, b_name = nodes[e["a"]]["name"], nodes[e["b"]]["name"]
        top_pairs.append({"a": a_name, "b": b_name, "answers": e["answers"]})
    return {
        "window": graph.get("window"),
        "nodes": sorted(nodes.values(), key=lambda n: (n["rank"] is None, n["rank"] or 999, -n["answers"])),
        "edges": edges[:120],
        "clusters": sorted([c for c in clusters if c["size"] > 1], key=lambda c: -c["answers"]),
        "top_pairs": top_pairs,
    }


def nodes_by_name(nodes: dict, name: str) -> dict:
    for n in nodes.values():
        if n["name"] == name:
            return n
    return {"answers": 0}


def entity_bias_analysis(questions: list[dict], models) -> dict:
    """브랜드 프로필의 질문별 AI 서비스 순위에서 편차가 가장 큰 질문 찾기."""
    if isinstance(models, dict):
        models = models.get("models") or []
    model_list = [m for m in (models or []) if isinstance(m, dict) and m.get("model_id")]
    model_names = {m.get("model_id"): m.get("name") or m.get("model_id") for m in model_list}
    model_order = {m.get("model_id"): i for i, m in enumerate(model_list)}
    out = []
    for q in questions or []:
        if not isinstance(q, dict):
            continue
        ranks = []
        for cell in q.get("models") or []:
            if not isinstance(cell, dict):
                continue
            mid = cell.get("model_id")
            # 실 API의 4주 창에는 이미 은퇴한 과거 AI 서비스가 섞여 있다. 현재 패널( /models )에 있는 AI만 비교한다.
            if model_order and mid not in model_order:
                continue
            r = safe_float(cell.get("mean_rank"))
            if r is not None:
                ranks.append({"model_id": mid,
                              "name": model_names.get(mid, mid),
                              "rank": round(r, 2) if r != int(r) else int(r),
                              "mentions": cell.get("mentions"), "trials": cell.get("trials")})
        if model_order:
            ranks.sort(key=lambda x: model_order.get(x["model_id"], 999))
        vals = [x["rank"] for x in ranks]
        spread = (max(vals) - min(vals)) if len(vals) >= 2 else None
        out.append({
            "slug": q.get("slug"), "text": q.get("text"), "mean_rank": q.get("mean_rank"),
            "inclusion_rate_4w": q.get("inclusion_rate_4w"),
            "ranks": ranks, "min": min(vals) if vals else None, "max": max(vals) if vals else None,
            "spread": round(spread, 2) if spread is not None else None,
        })
    biggest = max((x for x in out if x["spread"] is not None), key=lambda x: x["spread"], default=None)
    return {"questions": out, "most_polarized": biggest}


def summarize_insights(category_name: str, focus_question: Optional[dict],
                       momentum: dict, mentions: dict, trace: dict, core: dict) -> list[dict]:
    """화면 상단 요약 카드용 한국어 인사이트."""
    insights = []
    if focus_question and focus_question.get("consensus"):
        c = focus_question["consensus"]
        insights.append({
            "key": "consensus", "label": "AI 합의 진단", "badge": c["verdict"],
            "title": c["headline"],
            "detail": (c["bias_notes"][0]["text"] if c["bias_notes"] else
                       f"가중치 기준 합의 비율 {round(c['agree_weight_share'] * 100)}%."),
            "anchor": "#section-consensus",
        })
    most_pol = mentions.get("most_polarized")
    if most_pol and most_pol.get("gap") and most_pol["gap"] >= 0.03:
        insights.append({
            "key": "bias", "label": "AI별 편차", "badge": f"{round(most_pol['gap'] * 100)}%p",
            "title": f"{josa(most_pol['name'], '이/가')} AI 서비스에 따라 가장 갈립니다",
            "detail": f"{most_pol['highest']['name']} {round(most_pol['highest']['rate'] * 100)}% ↔ "
                      f"{most_pol['lowest']['name']} {round(most_pol['lowest']['rate'] * 100)}% (4주 언급률).",
            "anchor": "#section-bias",
        })
    if momentum.get("risers"):
        top = momentum["risers"][0]
        insights.append({
            "key": "momentum", "label": "4주 모멘텀", "badge": f"▲{top['delta']}",
            "title": f"{josa(top['name'], '이/가')} 4주 만에 {top['from']}위 → {top['to']}위",
            "detail": (f"하락은 {josa(momentum['fallers'][0]['name'], '이/가')} {momentum['fallers'][0]['from']}위 → "
                       f"{momentum['fallers'][0]['to']}위.") if momentum.get("fallers") else "최근 4주 추이 기준.",
            "anchor": "#section-momentum",
        })
    if trace.get("top_lifts"):
        lift = trace["top_lifts"][0]
        insights.append({
            "key": "source", "label": "출처 쏠림", "badge": f"x{lift['lift']}",
            "title": f"{josa(lift['brand'], '은/는')} '{lift['domain']}' 인용에 가장 집중됩니다",
            "detail": f"브랜드 답변 인용 비중 {round(lift['brand_share'] * 100)}% vs 카테고리 평균 "
                      f"{round(lift['category_share'] * 100)}% (평균의 {lift['lift']}배).",
            "anchor": "#section-sources",
        })
    if not insights and core.get("description"):
        insights.append({"key": "info", "label": "카테고리", "badge": "개요",
                         "title": core["description"], "detail": "", "anchor": "#section-bias"})
    return insights
