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
    elif last.isascii() and last.isalpha():
        # 영어 이름의 마지막 자음 소리(b·k·l·m·n·p·r)는 받침이 있는 것으로 본다. (Tab→은, .com→은)
        has_batchim = last.lower() in "bklmnprg"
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


# ---------------------------------------------------------------------------
# 2차 개선(v2.0): 실행 플레이북(Action Playbook) · 주간 변화 하이라이트
# ---------------------------------------------------------------------------

def _pct(value: Any, digits: int = 0) -> str:
    v = safe_float(value)
    if v is None:
        return "—"
    return f"{v * 100:.{digits}f}%"


def _signed(value: Any, digits: int = 1) -> str:
    v = safe_float(value)
    if v is None:
        return "—"
    return f"{v:+.{digits}f}"


def _count_text(value: Any) -> str:
    """답변 수 같은 카운트는 정수로 보이게(50.0 → 50)."""
    v = safe_float(value)
    if v is None:
        return "—"
    return str(int(v)) if v == int(v) else f"{v:.1f}"


def _delta_badge_text(value: Any, unit: str = "계단") -> str:
    v = safe_float(value)
    if v is None:
        return "신규/변화 없음"
    n = int(v)
    if n > 0:
        return f"▲{n}{unit}"
    if n < 0:
        return f"▼{abs(n)}{unit}"
    return "유지"


def resolve_playbook_brand(radar: dict, brand_ref: Optional[str] = None) -> Optional[dict]:
    """카테고리 레이더 페이로드에서 플레이북 대상 브랜드를 찾는다.

    brand_ref가 없으면 언급 지형(mentions) 1순위 브랜드(없으면 순위 1위)를 고른다.
    brand_ref가 주어졌는데 목록에 없으면 None을 돌려준다(호출부에서 404로 변환).
    """
    mentions_rows = (radar.get("mentions") or {}).get("rows") or []
    candidates: list[dict] = []
    seen = set()
    for r in mentions_rows:
        if isinstance(r, dict) and r.get("name"):
            key = r.get("id") or r.get("name")
            seen.add(key)
            candidates.append({"id": r.get("id"), "name": r.get("name"), "slug": r.get("slug"), "rank": r.get("rank")})
    for r in radar.get("rankings") or []:
        if isinstance(r, dict) and r.get("name"):
            key = r.get("id") or r.get("name")
            if key not in seen:
                seen.add(key)
                candidates.append({"id": r.get("id"), "name": r.get("name"), "slug": r.get("slug"), "rank": r.get("rank")})
    if not candidates:
        return None
    ref = (brand_ref or "").strip()
    if not ref:
        return candidates[0]
    low = ref.lower()
    for c in candidates:
        if low in {str(c.get("id") or "").lower(), str(c.get("name") or "").lower(), str(c.get("slug") or "").lower()}:
            return c
    return None


def _find_by_brand(items: Optional[list], brand: dict) -> Optional[dict]:
    if not items:
        return None
    bid = str(brand.get("id") or "")
    name = str(brand.get("name") or "")
    for item in items:
        if not isinstance(item, dict):
            continue
        if bid and str(item.get("id") or "") == bid:
            return item
        if name and str(item.get("name") or "") == name:
            return item
    return None


def build_action_playbook(radar: dict, brand_ref: Optional[str] = None) -> dict:
    """진단 결과를 '이번 주 바로 실행할 처방 3가지 + FAQ/비교 문구 + 마크다운 리포트'로 바꾼다.

    - 브랜드를 찾을 수 없으면 LookupError (호출부에서 404).
    - 브랜드가 하나도 없는 빈 카테고리면 {"available": False, ...}.

    입력은 category_radar() 페이로드 그대로이며(실API·데모 공통), 모든 숫자는 그 페이로드에서만
    가져온다. 결과 문장에는 항상 측정 주차와 출처(GenRank.com)를 남긴다.
    """
    radar = radar or {}
    category = radar.get("category") or {}
    edition = radar.get("edition") or {}
    mentions = radar.get("mentions") or {}
    trace = radar.get("source_trace") or {}
    momentum = radar.get("momentum") or {}
    rankings = [r for r in (radar.get("rankings") or []) if isinstance(r, dict)]
    focus_question = radar.get("focus_question") or {}
    consensus = focus_question.get("consensus") or {}
    comentions = radar.get("comentions") or {}
    attribution = radar.get("attribution") or "출처: GenRank.com"

    brand = resolve_playbook_brand(radar, brand_ref)
    if brand is None:
        if (brand_ref or "").strip():
            raise LookupError(brand_ref)
        return {"available": False, "category": category, "edition": edition, "attribution": attribution,
                "brands": [], "prescriptions": [], "snippets": [], "markdown": "",
                "note": "이 카테고리에는 아직 브랜드 순위 데이터가 없어 플레이북을 만들 수 없습니다."}

    cat_name = category.get("name_ko") or category.get("key") or ""
    cat_key = category.get("key") or ""
    week_label = edition.get("week_label") or ""
    week_start = edition.get("week_start") or ""
    methodology = edition.get("methodology_version") or ""
    mode_label = "실시간 API v2 응답" if radar.get("mode") == "live" else "데모 모드(2026-51 공개 입력)"
    brand_name = brand.get("name") or ""
    brand_id = brand.get("id")

    rank_row = _find_by_brand(rankings, brand)
    mention_row = _find_by_brand(mentions.get("rows"), brand)
    source_brand = _find_by_brand(trace.get("brands"), brand)
    rank_matrix_row = _find_by_brand(consensus.get("rank_matrix"), brand)
    surfaces = [s for s in (mentions.get("surfaces") or []) if isinstance(s, dict)]
    model_names = {s.get("model_id"): s.get("name") for s in surfaces}

    brand_rank = (rank_row or {}).get("rank")
    brand_score = (rank_row or {}).get("score")
    prev_rank = (rank_row or {}).get("previous_rank")
    delta_1w = (rank_row or {}).get("delta_1w")
    if delta_1w is None and isinstance(prev_rank, (int, float)) and isinstance(brand_rank, (int, float)):
        delta_1w = prev_rank - brand_rank
    momentum_row = _find_by_brand(momentum.get("rows"), brand) or {}
    delta_4w = momentum_row.get("delta_4w")
    baseline_rank = momentum_row.get("baseline_rank")

    q_text = ((focus_question.get("question") or {}).get("text")) or ""
    q_slug = ((focus_question.get("question") or {}).get("slug")) or focus_question.get("slug") or radar.get("focus_slug") or ""
    q_source_url = ((focus_question.get("question") or {}).get("source_url")) or ""
    verdict = consensus.get("verdict") or ""
    agree_share = safe_float(consensus.get("agree_weight_share")) or 0.0
    consensus_pick_name = ((consensus.get("consensus_pick") or {}).get("name")) or ""
    answered = consensus.get("answered_models") or 0
    agree_count = consensus.get("agree_count") or 0
    cons_models = [m for m in (consensus.get("models") or []) if isinstance(m, dict)]

    # ------------------------------------------------------------- 브랜드 진단 요약
    bias = None
    if mention_row and mention_row.get("highest") and mention_row.get("lowest"):
        hi = mention_row["highest"]
        lo = mention_row["lowest"]
        cells = mention_row.get("cells") or []
        idx_by_model = {s.get("model_id"): i for i, s in enumerate(surfaces)}
        def _cell(model_id):
            i = idx_by_model.get(model_id)
            if i is not None and i < len(cells):
                return cells[i] or {}
            return {}
        hi_cell = _cell(hi.get("model_id")); lo_cell = _cell(lo.get("model_id"))
        bias = {
            "highest": {"model_id": hi.get("model_id"), "name": hi.get("name"), "rate": hi.get("rate"),
                        "mentions": hi_cell.get("mentions"), "trials": hi_cell.get("trials")},
            "lowest": {"model_id": lo.get("model_id"), "name": lo.get("name"), "rate": lo.get("rate"),
                       "mentions": lo_cell.get("mentions"), "trials": lo_cell.get("trials")},
            "gap": mention_row.get("gap"),
            "cells": [{"model_id": s.get("model_id"), "name": s.get("name"),
                       "mentions": _cell(s.get("model_id")).get("mentions"),
                       "trials": _cell(s.get("model_id")).get("trials"),
                       "rate": _cell(s.get("model_id")).get("rate")} for s in surfaces],
        }
    brand_sources = list((source_brand or {}).get("sources") or [])
    top3_share = (source_brand or {}).get("top3_share")
    source_answers = (source_brand or {}).get("answers")
    cat_domains = [d for d in (trace.get("domains") or []) if isinstance(d, dict)]
    cat_types = [t for t in (trace.get("types") or []) if isinstance(t, dict)]

    brand_type_answers: dict[str, float] = {}
    for s in brand_sources:
        t = s.get("type") or "other"
        brand_type_answers[t] = brand_type_answers.get(t, 0.0) + (safe_float(s.get("answers")) or 0.0)
    brand_type_total = sum(brand_type_answers.values()) or 0.0

    # ------------------------------------------------------------- 처방 ① 약점 AI 공략
    p1_channels: list[str] = []
    if bias:
        hi, lo = bias["highest"], bias["lowest"]
        weak_model = next((m for m in cons_models if m.get("model_id") == lo.get("model_id")), None)
        weak_pick = ((weak_model or {}).get("top_pick") or {}).get("name")
        weak_domains = [d for d in ((weak_model or {}).get("citation_domains") or []) if d][:3]
        p1_channels = weak_domains or [d.get("domain") for d in cat_domains[:3] if d.get("domain")]
        weak_q_rank = None
        if rank_matrix_row and lo.get("model_id"):
            weak_q_rank = (rank_matrix_row.get("ranks") or {}).get(lo.get("model_id"))
        gap_pp = round(((safe_float(hi.get("rate")) or 0.0) - (safe_float(lo.get("rate")) or 0.0)) * 100, 1)
        p1_title = f"{lo.get('name')}에서 언급률 {_pct(lo.get('rate'), 1)} — 최강 {hi.get('name')}({_pct(hi.get('rate'), 1)}) 대비 {gap_pp}%p 낮음"
        p1_evidence = [
            f"최근 4주 답변 {lo.get('trials') or '—'}개 중 {lo.get('name')} 언급 {lo.get('mentions') or 0}회({_pct(lo.get('rate'), 1)}) ↔ {hi.get('name')} {hi.get('mentions') or 0}회({_pct(hi.get('rate'), 1)})",
        ]
        if q_text:
            if weak_q_rank is None:
                p1_evidence.append(f"'{q_text}' 질문의 {lo.get('name')} 답변에는 {brand_name}{particle(brand_name, '이/가')} 없었습니다.")
            elif isinstance(weak_q_rank, (int, float)):
                p1_evidence.append(f"'{q_text}' 질문에서 {lo.get('name')}의 {brand_name} 순위는 {weak_q_rank}위입니다.")
        if weak_pick and weak_pick != brand_name:
            p1_evidence.append(f"{lo.get('name')}{particle(lo.get('name'), '은/는')} 이 질문에서 {josa(weak_pick, '을/를')} 1순위로 꼽았습니다.")
        channel_text = ", ".join(p1_channels) if p1_channels else "포털·커뮤니티 상위 출처"
        p1_action = (f"{lo.get('name')}{particle(lo.get('name'), '이/가')} 자주 인용하는 {channel_text}에 '{q_text}' 질문에 바로 답이 되는 "
                     f"{brand_name} 비교표·FAQ·가격/메뉴 요약을 이번 주 안에 게시하세요. 순위 목록과 이유 3가지 형식으로 쓰고, "
                     f"{lo.get('name')} 답변에 빠진 {brand_name}의 차별점을 첫 문단에 배치하는 것이 좋습니다.")
        p1_metric = f"다음 주 측정에서 {lo.get('name')}의 {brand_name} 언급률(현재 {_pct(lo.get('rate'), 1)})과 '{q_text}' 질문 순위"
    else:
        p1_title = "AI 서비스별 언급 지형 데이터가 없어 약점 AI를 계산하지 못했습니다"
        p1_evidence = ["언급 지형(matrix) 응답을 불러오지 못했습니다."]
        p1_channels = [d.get("domain") for d in cat_domains[:3] if d.get("domain")]
        p1_action = f"카테고리 상위 출처({', '.join(p1_channels) or '없음'})에 {brand_name}의 최신 정보를 정리해 두고, 다음 주 측정 후 다시 확인하세요."
        p1_metric = "다음 주 AI별 언급률"
    prescriptions = [{
        "rank": 1, "kind": "weak_ai", "kind_label": "약점 AI 공략",
        "title": p1_title,
        "target": bias["lowest"]["name"] if bias else "AI별 언급 지형",
        "evidence": p1_evidence,
        "action": p1_action,
        "channels": p1_channels,
        "metric": p1_metric,
    }]

    # ------------------------------------------------------------- 처방 ② 출처·채널 보강
    lifts = [s for s in brand_sources if s.get("lift") is not None and (safe_float(s.get("answers")) or 0) >= 3]
    lifts.sort(key=lambda s: (-(safe_float(s.get("lift")) or 0.0), -(safe_float(s.get("answers")) or 0.0)))
    best_lift = lifts[0] if lifts else None
    # lift가 1을 조금이라도 넘는(카테고리 평균보다 유독 쏠린) 출처만 '쏠림 채널'로 본다.
    top_lift = best_lift if (best_lift and (safe_float(best_lift.get("lift")) or 0.0) > 1.0) else None
    brand_sources_by_answers = sorted(brand_sources, key=lambda s: -(safe_float(s.get("answers")) or 0.0))
    # 부족한 출처 유형: 카테고리 인용 비중 대비 브랜드 답변 인용 비중이 가장 낮은 유형
    gap_type = None
    gap_info = None
    for t in cat_types:
        ttype = t.get("type") or "other"
        if ttype == "other":
            continue
        cat_share = safe_float(t.get("share")) or 0.0
        if cat_share <= 0:
            continue
        b_share = (brand_type_answers.get(ttype, 0.0) / brand_type_total) if brand_type_total > 0 else 0.0
        shortfall = cat_share - b_share
        if shortfall > 0 and (gap_info is None or shortfall > gap_info["shortfall"]):
            gap_info = {"type": ttype, "label": t.get("label") or TYPE_LABELS.get(ttype, "그 외"),
                        "cat_share": cat_share, "brand_share": b_share, "shortfall": shortfall,
                        "responses": t.get("responses")}
            gap_type = ttype
    gap_channels = []
    if gap_type:
        gap_channels = [d.get("domain") for d in cat_domains if (d.get("type") or "other") == gap_type and d.get("domain")][:2]
    p2_channels = []
    if top_lift and top_lift.get("domain"):
        p2_channels.append(top_lift["domain"])
    for ch in gap_channels:
        if ch not in p2_channels:
            p2_channels.append(ch)
    p2_title_parts = []
    if top_lift and top_lift.get("lift"):
        p2_title_parts.append(f"{top_lift.get('domain')}({top_lift.get('type_label')}) 인용 비중 평균의 ×{top_lift.get('lift')}")
    if gap_info:
        p2_title_parts.append(f"부족한 출처 유형 '{gap_info['label']}'")
    if not p2_title_parts and brand_sources_by_answers:
        p2_title_parts.append(f"상위 인용 출처 {brand_sources_by_answers[0].get('domain')} 중심 · 뚜렷한 쏠림 없음")
    p2_title = " · ".join(p2_title_parts) or "인용 출처를 강화할 채널을 찾지 못했습니다"
    p2_evidence = []
    if top_lift and top_lift.get("domain"):
        p2_evidence.append(
            f"{brand_name} 언급 답변 {source_answers if source_answers is not None else '—'}개 중 {top_lift.get('domain')} 인용 {top_lift.get('answers')}회 — "
            f"브랜드 답변 인용 비중 {_pct(top_lift.get('brand_share'), 1)} vs 카테고리 평균 {_pct(top_lift.get('category_share'), 1)} (lift ×{top_lift.get('lift')})"
        )
    elif best_lift and best_lift.get("domain"):
        p2_evidence.append(
            f"{brand_name} 언급 답변 {source_answers if source_answers is not None else '—'}개 중 인용 1위는 {brand_sources_by_answers[0].get('domain')}({brand_sources_by_answers[0].get('answers')}회)이고, "
            f"lift 최대는 {best_lift.get('domain')} ×{best_lift.get('lift')}로 카테고리 평균을 넘는 쏠림 출처는 없습니다."
        )
    if gap_info:
        p2_evidence.append(
            f"카테고리 인용에서 '{gap_info['label']}' 유형이 {_pct(gap_info['cat_share'], 1)}({gap_info['responses']}회)인데 "
            f"{brand_name} 답변 인용에서는 {_pct(gap_info['brand_share'], 1)}로 {round(gap_info['shortfall'] * 100)}%p 낮습니다."
        )
    if top3_share is not None:
        p2_evidence.append(f"{brand_name} 답변 인용 상위 3개 출처 집중도는 {_pct(top3_share)}입니다.")
    if not p2_evidence:
        p2_evidence.append("브랜드별 출처 연결 데이터를 불러오지 못했습니다.")
    gap_channels_text = ", ".join(gap_channels) if gap_channels else (", ".join(p2_channels) or "카테고리 상위 출처")
    strong_channel = (top_lift or {}).get("domain") or ((brand_sources_by_answers[0].get("domain")) if brand_sources_by_answers else None)
    if strong_channel:
        p2_action = (f"① 강한 채널 유지: {strong_channel}에 {brand_name}의 메뉴·가격·지점·이용 정보를 최신 상태로 정비해 인용을 유지하세요. "
                     f"② 부족한 유형 보강: {gap_channels_text}에 {brand_name} 소개·비교·후기 콘텐츠를 이번 주 게시해 출처 유형 편중을 줄이세요.")
    else:
        p2_action = f"{gap_channels_text}에 {brand_name} 소개·비교 콘텐츠를 게시하세요."
    prescriptions.append({
        "rank": 2, "kind": "source_gap", "kind_label": "출처·채널 보강",
        "title": p2_title,
        "target": (top_lift or {}).get("domain") or ((gap_info or {}).get("label") or (brand_sources_by_answers[0].get("domain") if brand_sources_by_answers else "인용 출처")),
        "evidence": p2_evidence,
        "action": p2_action,
        "channels": p2_channels,
        "metric": "다음 주 브랜드 답변의 출처 비중(lift)과 부족 유형 인용 비중",
    })

    # ------------------------------------------------------------- 처방 ③ 합의·1순위 고착
    brand_is_pick = bool(consensus_pick_name) and consensus_pick_name == brand_name
    agree_models = [m for m in cons_models if m.get("agrees")]
    diverge_models = [m for m in cons_models if m.get("status") == "ok" and not m.get("agrees") and m.get("top_pick")]
    brand_first_models = [m for m in cons_models if ((m.get("top_pick") or {}).get("name") == brand_name)]
    p3_channels = []
    if brand_is_pick:
        for m in diverge_models:
            for d in (m.get("citation_domains") or [])[:2]:
                if d and d not in p3_channels:
                    p3_channels.append(d)
        if not p3_channels:
            for m in agree_models:
                for d in (m.get("citation_domains") or [])[:1]:
                    if d and d not in p3_channels:
                        p3_channels.append(d)
        p3_title = f"'{q_text}' 1순위 합의 유지 — AI {answered}곳 중 {agree_count}곳이 {brand_name} 선택 (가중 합의 {_pct(agree_share)})"
        p3_evidence = [f"판정: {verdict} · 1순위 합의 브랜드: {consensus_pick_name}"]
        for m in diverge_models:
            pick = (m.get("top_pick") or {}).get("name") or "—"
            p3_evidence.append(f"{m.get('name')}{particle(str(m.get('name') or ''), '은/는')} {josa(pick, '을/를')} 1순위로 꼽아 합의와 갈렸습니다.")
        if rank_matrix_row and rank_matrix_row.get("spread") is not None:
            if rank_matrix_row.get("spread") == 0:
                p3_evidence.append(f"'{q_text}' 질문에서 {brand_name}{particle(brand_name, '은/는')} 언급된 AI {rank_matrix_row.get('mentioned_models') or answered}곳 모두 {rank_matrix_row.get('min')}위(격차 없음)입니다.")
            else:
                p3_evidence.append(f"'{q_text}' 질문 내 {brand_name} AI별 순위 격차는 {rank_matrix_row.get('min')}~{rank_matrix_row.get('max')}위({rank_matrix_row.get('spread')}계단)입니다.")
        diverge_names = ", ".join(str(m.get("name")) for m in diverge_models) or "합의에 참여한 AI"
        diverge_picks = ", ".join(sorted({str((m.get("top_pick") or {}).get("name")) for m in diverge_models if (m.get("top_pick") or {}).get("name")})) or "경쟁 브랜드"
        ch_text = ", ".join(p3_channels[:4]) if p3_channels else "주요 인용 출처"
        p3_action = (f"1순위를 유지하려면 합의에 동참하지 않은 {diverge_names}{particle(diverge_names, '이/가')} 답변에서 인용하는 {ch_text}에 "
                     f"{brand_name}의 1순위 근거(대표 메뉴·가격·접근성·후기)를 보강하세요. 이들이 1순위로 고른 '{diverge_picks}'와의 차이를 "
                     f"항목별 비교 문구로 정리해 두는 것이 효과적입니다.")
        p3_metric = f"'{q_text}' 질문의 1순위 합의 AI 수(현재 {agree_count}곳)와 가중 합의(현재 {_pct(agree_share)})"
    else:
        for m in brand_first_models:
            for d in (m.get("citation_domains") or [])[:2]:
                if d and d not in p3_channels:
                    p3_channels.append(d)
        for d in [x.get("domain") for x in cat_domains[:2] if x.get("domain")]:
            if d not in p3_channels:
                p3_channels.append(d)
        overall_rank = rank_matrix_row.get("overall_rank") if rank_matrix_row else None
        if isinstance(overall_rank, (int, float)):
            rank_text = f"{round(overall_rank, 1) if isinstance(overall_rank, float) and overall_rank != int(overall_rank) else int(overall_rank)}위"
            p3_title = f"'{q_text}' 질문에서 {brand_name} 종합 {rank_text} — 1순위 합의는 {consensus_pick_name or '없음'} ({verdict or '—'} {_pct(agree_share)})"
        else:
            rank_text = "순위 없음"
            p3_title = f"'{q_text}' 질문에서 {brand_name}{particle(brand_name, '은/는')} 종합 순위권 밖 — 1순위 합의는 {consensus_pick_name or '없음'} ({verdict or '—'} {_pct(agree_share)})"
        p3_evidence = [f"질문 내 1순위 합의 브랜드: {consensus_pick_name or '없음'} · {verdict or '—'} (가중 합의 {_pct(agree_share)})"]
        if brand_first_models:
            names = ", ".join(str(m.get("name")) for m in brand_first_models)
            p3_evidence.append(f"{names}{particle(names, '이/가')} {brand_name}를 1순위로 꼽았습니다.")
        else:
            p3_evidence.append(f"이 질문에서 {brand_name}를 1순위로 꼽은 AI 서비스는 없습니다.")
        if rank_matrix_row and rank_matrix_row.get("spread") is not None:
            if rank_matrix_row.get("spread") == 0:
                p3_evidence.append(f"질문 내 AI별 순위는 모두 {rank_matrix_row.get('min')}위(격차 없음)입니다.")
            else:
                p3_evidence.append(f"질문 내 AI별 순위는 {rank_matrix_row.get('min')}~{rank_matrix_row.get('max')}위({rank_matrix_row.get('spread')}계단)입니다.")
        ch_text = ", ".join(p3_channels[:4]) if p3_channels else "주요 인용 출처"
        first_names = ", ".join(str(m.get("name")) for m in brand_first_models)
        if first_names:
            lead = f"{brand_name}를 1순위로 꼽은 {first_names}의 인용 출처({ch_text})를 강화하고"
        else:
            lead = f"AI 상위권 답변이 인용하는 출처({ch_text})를 강화하고"
        p3_action = (f"{lead}, '{consensus_pick_name or '경쟁 브랜드'}'과의 "
                     f"항목별 비교표를 '{q_text}' 질문의 답변 형식(순위·이유)으로 게시해 순위를 끌어올리세요.")
        p3_metric = f"'{q_text}' 질문에서 {brand_name}의 종합 순위(현재 {rank_text})와 1순위로 꼽는 AI 수(현재 {len(brand_first_models)}곳)"
    prescriptions.append({
        "rank": 3, "kind": "consensus", "kind_label": "1순위 합의 공략",
        "title": p3_title,
        "target": q_text or "핵심 질문",
        "evidence": p3_evidence,
        "action": p3_action,
        "channels": p3_channels,
        "metric": p3_metric,
    })

    # ------------------------------------------------------------- FAQ·비교 문구 스니펫
    snippets: list[dict] = []
    snippet_note = f"수치는 GenRank.com {week_label} 측정값입니다. 대표 메뉴·가격·지점 등 브랜드 고유 사실은 실제 값으로 채워 게시하세요."
    rank_txt = f"{brand_rank}위" if brand_rank is not None else "순위 정보 없음"
    score_num = safe_float(brand_score)
    score_txt = f"{score_num:.1f}점" if score_num is not None else ""
    rank_score_txt = f"{rank_txt}({score_txt})" if score_txt else rank_txt
    if bias:
        hi, lo = bias["highest"], bias["lowest"]
        ans1 = (f"GenRank.com {week_label} 측정 기준, {brand_name}{particle(brand_name, '은/는')} {cat_name}"
                f"(브랜드 {category.get('brands') or '—'}개)에서 {rank_score_txt}입니다. "
                f"AI {len(surfaces) or 6}곳의 최근 4주 언급률은 {hi.get('name')} {_pct(hi.get('rate'), 1)}에서 가장 높고 "
                f"{lo.get('name')} {_pct(lo.get('rate'), 1)}에서 가장 낮습니다.")
    else:
        ans1 = f"GenRank.com {week_label} 측정 기준, {brand_name}{particle(brand_name, '은/는')} {cat_name}에서 {rank_score_txt}입니다."
    snippets.append({
        "id": "faq_rank", "kind": "faq", "label": "FAQ · 순위와 언급률",
        "question": f"{brand_name}{particle(brand_name, '은/는')} {cat_name}에서 몇 위로 추천돼?",
        "answer": ans1, "where": "홈페이지 FAQ · 네이버 스마트플레이스 소개문 · 블로그 상단 고정",
        "note": snippet_note,
    })
    if q_text:
        if brand_is_pick:
            first_part = f"AI {answered}곳 중 {agree_count}곳이 {brand_name}{particle(brand_name, '을/를')} 1순위로 골랐습니다."
        else:
            first_part = f"1순위 합의는 {consensus_pick_name or '없음'}이며 가중 합의는 {_pct(agree_share)}입니다."
            if brand_first_models:
                first_part += f" {brand_name}를 1순위로 꼽은 AI는 {', '.join(str(m.get('name')) for m in brand_first_models)}입니다."
        if rank_matrix_row and rank_matrix_row.get("spread") is not None:
            if rank_matrix_row.get("spread") == 0:
                spread_part = f" 질문 내 AI별 순위는 모두 {rank_matrix_row.get('min')}위(격차 없음)입니다."
            else:
                spread_part = f" 질문 내 AI별 순위는 {rank_matrix_row.get('min')}~{rank_matrix_row.get('max')}위(격차 {rank_matrix_row.get('spread')}계단)입니다."
        else:
            spread_part = ""
        ans2 = f"GenRank.com {week_label} 측정에서 '{q_text}' 질문은 '{verdict}' 판정입니다. {first_part}{spread_part}"
        snippets.append({
            "id": "faq_question", "kind": "faq", "label": "FAQ · 핵심 질문",
            "question": f"'{q_text}' 질문에 AI는 {brand_name}{particle(brand_name, '을/를')} 어떻게 평가해?",
            "answer": ans2, "where": f"'{q_text}' 검색 유입 대응 FAQ · 상품/매장 상세페이지",
            "note": snippet_note,
        })
    # 비교 스니펫: 함께 언급된 1순위 경쟁 브랜드
    comp_name = None
    comp_answers = None
    if brand_id:
        neighbors = []
        for e in comentions.get("edges") or []:
            if not isinstance(e, dict):
                continue
            if e.get("a") == brand_id:
                other = e.get("b")
            elif e.get("b") == brand_id:
                other = e.get("a")
            else:
                continue
            node = next((n for n in comentions.get("nodes") or [] if isinstance(n, dict) and n.get("id") == other), None)
            if node:
                neighbors.append({"name": node.get("name"), "answers": e.get("answers"), "id": node.get("id")})
        neighbors.sort(key=lambda n: -(safe_float(n.get("answers")) or 0.0))
        if neighbors:
            comp_name = neighbors[0]["name"]
            comp_answers = neighbors[0]["answers"]
    if not comp_name:
        other_rank = next((r for r in rankings if r.get("id") != brand.get("id") and r.get("name") != brand_name), None)
        if other_rank:
            comp_name = other_rank.get("name")
    comp_row = next((r for r in rankings if r.get("name") == comp_name), None) if comp_name else None
    if comp_row:
        comp_mo = _find_by_brand(momentum.get("rows"), comp_row) or {}
        def _delta_text(v):
            if v is None:
                return "변화 없음/신규"
            n = int(v)
            return f"{'▲' if n > 0 else ('▼' if n < 0 else '유지')}{abs(n)}계단" if n != 0 else "유지(0계단)"
        brand_mo_delta = delta_4w
        cmp_score = safe_float(comp_row.get("score"))
        comp_score_txt = f"{cmp_score:.1f}점" if cmp_score is not None else "—"
        brand_score_num = safe_float(brand_score)
        brand_score_str = f"{brand_score_num:.1f}점" if brand_score_num is not None else "—"
        co_text = f" AI 답변에서 두 브랜드가 함께 언급된 횟수는 {_count_text(comp_answers)}회이고," if comp_answers is not None else ""
        ans3 = (f"{week_label} 기준 {cat_name} 순위는 {brand_name} {brand_rank if brand_rank is not None else '—'}위({brand_score_str}) vs "
                f"{comp_name} {comp_row.get('rank')}위({comp_score_txt})입니다.{co_text} 최근 4주 순위 변화는 "
                f"{brand_name} {_delta_badge_text(brand_mo_delta)}, {comp_name} {_delta_badge_text(comp_mo.get('delta_4w'))}입니다.")
        snippets.append({
            "id": "comparison", "kind": "comparison", "label": "비교 문구 · 경쟁 브랜드",
            "question": f"{brand_name} vs {comp_name}, AI 추천 순위는 어떻게 달라?",
            "answer": ans3, "where": "경쟁 비교 페이지 · 카페/매장 소개 상단 · 제휴 제안서",
            "note": snippet_note,
        })
    # 출처 FAQ
    if brand_sources_by_answers:
        top_srcs = brand_sources_by_answers[:3]
        src_list = ", ".join(f"{s.get('domain')}({_pct(s.get('brand_share'), 1)})" for s in top_srcs)
        lift_text = ""
        if top_lift and top_lift.get("lift"):
            lift_text = (f" {top_lift.get('domain')}{particle(str(top_lift.get('domain') or ''), '은/는')} 카테고리 평균({_pct(top_lift.get('category_share'), 1)})의 "
                         f"×{top_lift.get('lift')}로 더 자주 인용됩니다.")
        ans4 = (f"최근 4주 {brand_name} 언급 답변 {source_answers if source_answers is not None else '—'}개에서는 {src_list} 순으로 인용됐습니다.{lift_text}")
        snippets.append({
            "id": "faq_sources", "kind": "faq", "label": "FAQ · 인용 출처",
            "question": f"AI가 {brand_name}{particle(brand_name, '을/를')} 추천할 때 어떤 출처를 인용해?",
            "answer": ans4, "where": "신뢰도·언론 대응 자료 · 내부 보고서 · 홈페이지 'AI가 보는 우리 브랜드'",
            "note": snippet_note,
        })

    # ------------------------------------------------------------- 마크다운 리포트
    md: list[str] = []
    md.append(f"# GenRank 실행 플레이북 — {brand_name} ({cat_name})")
    md.append("")
    md.append(f"- 측정 주차: **{week_label}** ({week_start} 에디션) · 방법론 v{methodology or '—'}")
    md.append(f"- 데이터: {attribution} · GenRank.com API v2 ({mode_label})")
    md.append("- 작성: GenRank 경쟁사 AI 공략 워크벤치가 GenRank.com 공개 카운트로 자동 생성한 자체 분석 리포트(GenRank.com 공식 문서 아님)")
    md.append("")
    md.append("## 1. 진단 요약")
    md.append(f"- 카테고리 순위: {cat_name} {rank_score_txt} · 1주 변화 {_delta_badge_text(delta_1w, '') if isinstance(delta_1w, (int, float)) else '—'}")
    if isinstance(delta_4w, (int, float)):
        md.append(f"- 4주 순위 변화: {baseline_rank if baseline_rank is not None else '—'}위 → {brand_rank if brand_rank is not None else '—'}위 ({_delta_badge_text(delta_4w, '')})")
    if bias:
        md.append(f"- AI별 4주 언급률: " + " · ".join(f"{c['name']} {_pct(c['rate'], 1)}" for c in bias["cells"] if c.get("rate") is not None))
        md.append(f"- 가장 강한 AI: {bias['highest']['name']} ({_pct(bias['highest']['rate'], 1)}) / 가장 약한 AI: {bias['lowest']['name']} ({_pct(bias['lowest']['rate'], 1)})")
    if q_text:
        md.append(f"- 핵심 질문 '{q_text}': {verdict} · 가중 합의 {_pct(agree_share)} · 1순위 합의 {consensus_pick_name or '—'}")
    if top_lift and top_lift.get("domain"):
        md.append(f"- 출처 쏠림: {top_lift.get('domain')} ×{top_lift.get('lift')} (브랜드 답변 인용 {_pct(top_lift.get('brand_share'), 1)} vs 카테고리 평균 {_pct(top_lift.get('category_share'), 1)})")
    md.append("")
    md.append("## 2. 이번 주 실행 처방 3가지")
    for n, p in enumerate(prescriptions, start=1):
        md.append("")
        md.append(f"### {n}. [{p['kind_label']}] {p['title']}")
        md.append(f"- 대상: {p['target']}")
        for ev in p["evidence"]:
            md.append(f"- 근거: {ev}")
        md.append(f"- 이번 주 실행: {p['action']}")
        if p.get("channels"):
            md.append(f"- 채널: {', '.join(p['channels'])}")
        md.append(f"- 확인 지표: {p['metric']}")
    md.append("")
    md.append("## 3. AI 추천 보강용 FAQ·비교 문구 (그대로 복사해 게시)")
    for s in snippets:
        md.append("")
        md.append(f"### [{s['label']}] {s['question']}")
        md.append(f"> {s['answer']}")
        md.append(f"- 게시 추천 위치: {s['where']}")
    md.append("")
    md.append("## 4. 원본·출처와 주의")
    md.append(f"- 데이터 출처: {attribution} ({'https://www.genrank.com/ko-kr' if radar.get('mode') == 'live' else '데모 모드 2026-51 공개 자료'})")
    if q_slug:
        md.append(f"- 핵심 질문 페이지: https://www.genrank.com/ko-kr/q/{q_slug}" if radar.get("mode") == "live" else f"- 핵심 질문 slug: {q_slug}")
    md.append("- GenRank.com 순위는 품질·판매 순위가 아니라 AI 서비스가 질문에 답하며 브랜드를 언급한 결과입니다.")
    md.append("- 합의도·편향·모멘텀·lift·변화 점수는 GenRank.com 공개 카운트로 이 서비스가 자체 계산한 값입니다.")
    md.append(f"- {snippet_note}")
    markdown = "\n".join(md)

    # ------------------------------------------------------------- 브랜드 목록·반환
    brands_out = []
    for r in (mentions.get("rows") or []):
        if isinstance(r, dict) and r.get("name"):
            brands_out.append({"id": r.get("id"), "name": r.get("name"), "rank": r.get("rank")})
    if not brands_out:
        brands_out = [{"id": r.get("id"), "name": r.get("name"), "rank": r.get("rank")} for r in rankings[:12]]

    return {
        "available": True,
        "ok": True,
        "mode": radar.get("mode"),
        "demo": radar.get("demo"),
        "attribution": attribution,
        "category": {"key": cat_key, "name_ko": cat_name, "brands": category.get("brands"), "questions": category.get("questions")},
        "edition": edition,
        "focus_question": {"slug": q_slug, "text": q_text, "verdict": verdict,
                           "agree_weight_share": agree_share, "consensus_pick": consensus_pick_name,
                           "answered_models": answered, "agree_count": agree_count,
                           "source_url": q_source_url},
        "brand": {
            "id": brand_id, "name": brand_name, "slug": brand.get("slug"),
            "rank": brand_rank, "score": brand_score, "previous_rank": prev_rank, "delta_1w": delta_1w,
            "delta_4w": delta_4w, "baseline_rank": baseline_rank,
            "question_overall_rank": (rank_matrix_row or {}).get("overall_rank"),
            "question_spread": (rank_matrix_row or {}).get("spread"),
            "question_min": (rank_matrix_row or {}).get("min"),
            "question_max": (rank_matrix_row or {}).get("max"),
            "bias": bias,
            "sources": brand_sources[:5],
            "source_answers": source_answers,
            "top3_share": top3_share,
            "is_consensus_pick": brand_is_pick,
            "agree_models": [m.get("name") for m in agree_models],
            "diverge_models": [{"name": m.get("name"), "pick": (m.get("top_pick") or {}).get("name")} for m in diverge_models],
        },
        "brands": brands_out,
        "prescriptions": prescriptions,
        "snippets": snippets,
        "markdown": markdown,
    }


def weekly_highlights(inputs: list[dict], top_n: int = 3, rank_limit: int = 20) -> dict:
    """직전 주차 대비 이번 주 순위·1순위 합의 변화가 큰 브랜드 TOP N.

    inputs 항목: {
      "category": {"key","name_ko"},
      "rankings": [...(rank, previous_rank, id, name, score)...],
      "focus_question": {"slug","question","consensus"} | None,
      "previous_focus_question": {"slug","question","consensus"} | None,
    }
    변화 점수 = |1주 순위 변화|×1.5 + |1순위 가중치 변화|×8 + 1순위 전환 AI 수×0.5 + 합의 판정 변화 보정 1.5.
    """
    candidates: dict[tuple, dict] = {}
    shifts: list[dict] = []

    def ensure(cat_key: str, cat_name: str, name: str, rank_row: Optional[dict]) -> dict:
        row = rank_row or {}
        bid = row.get("id") or name
        key = (cat_key, bid)
        c = candidates.get(key)
        if c is None:
            prev, cur = row.get("previous_rank"), row.get("rank")
            delta = int(prev - cur) if isinstance(prev, (int, float)) and isinstance(cur, (int, float)) else None
            c = {
                "brand": {"id": row.get("id") or name, "name": name, "slug": row.get("slug") or name},
                "category_key": cat_key, "category_name": cat_name,
                "rank": cur, "score": row.get("score"), "previous_rank": prev, "rank_delta": delta,
                "weight_delta": 0.0, "gained": [], "lost": [], "verdict_changed": False,
                "question": None, "reasons": [],
            }
            candidates[key] = c
        return c

    for inp in inputs or []:
        if not isinstance(inp, dict):
            continue
        cat = inp.get("category") or {}
        cat_key = cat.get("key") or ""
        cat_name = cat.get("name_ko") or cat_key
        rankings = [r for r in (inp.get("rankings") or []) if isinstance(r, dict)]
        rank_by_name = {}
        def _row_in_limit(name: str) -> Optional[dict]:
            row = rank_by_name.get(name)
            if not row:
                return None
            rv = row.get("rank")
            if isinstance(rv, (int, float)) and rv > rank_limit:
                return None
            return row
        for r in rankings:
            if r.get("name"):
                rank_by_name.setdefault(r.get("name"), r)
            rank_val = r.get("rank")
            # 주간 하이라이트는 카테고리 상위 rank_limit위 안의 브랜드만 후보로 본다(인지도가 낮은 원격 순위 제외).
            if isinstance(rank_val, (int, float)) and rank_val > rank_limit:
                continue
            ensure(cat_key, cat_name, r.get("name") or "", r)

        fq = inp.get("focus_question") or {}
        pfq = inp.get("previous_focus_question") or {}
        cc = fq.get("consensus") or {}
        pc = pfq.get("consensus") or {}
        if not cc:
            continue
        qtext = fq.get("question") or (fq.get("question") or {}).get("text") or ""
        if isinstance(qtext, dict):
            qtext = qtext.get("text") or ""
        verdict_cur = cc.get("verdict")
        verdict_prev = pc.get("verdict") if pc else None
        share_cur = safe_float(cc.get("agree_weight_share")) or 0.0
        share_prev = safe_float(pc.get("agree_weight_share")) or 0.0
        pick_cur = (cc.get("consensus_pick") or {}).get("name")
        pick_prev = (pc.get("consensus_pick") or {}).get("name")

        switched: list[dict] = []
        if pc:
            prev_models = {m.get("model_id"): m for m in (pc.get("models") or []) if isinstance(m, dict)}
            for m in cc.get("models") or []:
                if not isinstance(m, dict):
                    continue
                pm = prev_models.get(m.get("model_id"))
                if not pm:
                    continue
                old = (pm.get("top_pick") or {}).get("name")
                new = (m.get("top_pick") or {}).get("name")
                if old and new and old != new:
                    switched.append({"model": m.get("name") or m.get("model_id"),
                                     "weight": safe_float(m.get("weight")) or 0.0,
                                     "from": old, "to": new})
        verdict_changed = bool(pc) and verdict_cur != verdict_prev
        shift = {
            "category_key": cat_key, "category_name": cat_name,
            "question_slug": fq.get("slug") or inp.get("focus_slug") or "",
            "question_text": qtext,
            "prev_verdict": verdict_prev, "verdict": verdict_cur,
            "prev_share": round(share_prev, 4) if pc else None, "share": round(share_cur, 4),
            "delta_share": round(share_cur - share_prev, 4) if pc else None,
            "prev_pick": pick_prev, "pick": pick_cur,
            "verdict_changed": verdict_changed, "switched": switched,
        }
        shifts.append(shift)
        for sw in switched:
            c_to = ensure(cat_key, cat_name, sw["to"], _row_in_limit(sw["to"]))
            c_to["gained"].append(sw)
            c_to["weight_delta"] += sw["weight"]
            if not c_to["question"]:
                c_to["question"] = {"slug": shift["question_slug"], "text": qtext}
            c_from = ensure(cat_key, cat_name, sw["from"], _row_in_limit(sw["from"]))
            c_from["lost"].append(sw)
            c_from["weight_delta"] -= sw["weight"]
            if not c_from["question"]:
                c_from["question"] = {"slug": shift["question_slug"], "text": qtext}
        if verdict_changed:
            for name in {n for n in (pick_cur, pick_prev) if n}:
                c = ensure(cat_key, cat_name, name, _row_in_limit(name))
                c["verdict_changed"] = True
                if not c["question"]:
                    c["question"] = {"slug": shift["question_slug"], "text": qtext}

    scored = []
    for c in candidates.values():
        rd = abs(c["rank_delta"] or 0)
        wd = abs(c["weight_delta"])
        value = round(rd * 1.5 + wd * 8.0 + (len(c["gained"]) + len(c["lost"])) * 0.5 + (1.5 if c["verdict_changed"] else 0.0), 3)
        if value <= 0:
            continue
        c["change_score"] = value
        reasons = []
        if c["rank_delta"]:
            cname = c["category_name"]
            sign = "▲" if c["rank_delta"] > 0 else "▼"
            reasons.append(f"'{cname}' 순위 {c['previous_rank']}위 → {c['rank']}위 ({sign}{abs(c['rank_delta'])})")
        for sw in c["gained"]:
            reasons.append(f"{sw['model']} 1순위가 '{sw['from']}' → '{sw['to']}'로 바뀌어 1순위 가중치 +{round(sw['weight'] * 100)}%p")
        for sw in c["lost"]:
            reasons.append(f"{sw['model']} 1순위가 '{sw['from']}' → '{sw['to']}'로 바뀌어 1순위 가중치 -{round(sw['weight'] * 100)}%p")
        if c["verdict_changed"] and c["question"]:
            sh = next((s for s in shifts if s["category_key"] == c["category_key"] and s["question_slug"] == c["question"]["slug"]), None)
            if sh and sh.get("prev_share") is not None:
                reasons.append(f"'{sh['question_text']}' 질문 합의 판정 {sh['prev_verdict']} {round(sh['prev_share'] * 100)}% → {sh['verdict']} {round(sh['share'] * 100)}%")
        c["reasons"] = reasons

        # 한 줄 헤드라인
        parts = []
        if c["rank_delta"]:
            sign = "▲" if c["rank_delta"] > 0 else "▼"
            parts.append(f"{c['previous_rank']}위 → {c['rank']}위 {sign}{abs(c['rank_delta'])}")
        if c["gained"]:
            models = ", ".join(sw["model"] for sw in c["gained"])
            parts.append(f"{models} 1순위 진입")
        if c["lost"]:
            models = ", ".join(sw["model"] for sw in c["lost"])
            parts.append(f"{models} 1순위 이탈")
        if c["verdict_changed"] and c["question"]:
            sh = next((s for s in shifts if s["category_key"] == c["category_key"] and s["question_slug"] == c["question"]["slug"]), None)
            if sh:
                parts.append(f"합의 {sh['prev_verdict']}→{sh['verdict']}")
        c["headline"] = " · ".join(parts) if parts else (reasons[0] if reasons else c["brand"]["name"])
        c["link"] = f"#/brand/{c['brand']['id']}"
        c["category_link"] = f"#/category/{c['category_key']}"
        scored.append(c)

    scored.sort(key=lambda c: (-c["change_score"], c["rank"] if isinstance(c["rank"], (int, float)) else 9999, c["brand"]["name"]))
    items = []
    for i, c in enumerate(scored[:top_n], start=1):
        item = dict(c)
        item["place"] = i
        items.append(item)
    return {"items": items, "consensus_shifts": shifts, "considered_brands": len(candidates)}
