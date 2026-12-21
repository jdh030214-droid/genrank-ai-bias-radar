"""경쟁사 1:1 공략 워크벤치(처방·체크리스트·브리프) & API v2 실데이터 대조 검증 (순수 함수).

- build_rival_simulator(): 카테고리 레이더 페이로드에서 '내 브랜드 vs 목표 경쟁 브랜드'의
  AI 모델별·출처 유형별 격차를 계산해 우선순위 실행 체크리스트·맞춤 문구·마크다운을 만든다.
- build_verify_checks(): 화면에 표시되는 수치(레이더 API 응답)와 GenRank API v2 원문 응답
  (rankings / matrix / citations / graph / questions·results)의 필드를 항목별로 대조한다.

모든 숫자는 category_radar() 페이로드와 GenRank API v2 원문 응답에서만 가져온다.
"""

from __future__ import annotations

from typing import Any, Optional

from .analytics import (
    TYPE_LABELS,
    _find_by_brand,
    _pct,
    josa,
    particle,
    resolve_playbook_brand,
    safe_float,
)


# --------------------------------------------------------------------------- helpers
def _num1(value: Any) -> str:
    v = safe_float(value)
    if v is None:
        return "—"
    return f"{round(v, 1):,.1f}"


def _safe_id(text: Any) -> str:
    return str(text or "").replace("/", "_").replace(" ", "_").replace(":", "_")


def _brand_catalog(radar: dict) -> list[dict]:
    """언급 지형(상위 15) → 순위표 순으로 중복 없는 브랜드 목록."""
    out: list[dict] = []
    seen: set[str] = set()
    for source in ((radar.get("mentions") or {}).get("rows") or [], radar.get("rankings") or []):
        for r in source:
            if not isinstance(r, dict) or not r.get("name"):
                continue
            key = str(r.get("id") or r.get("name"))
            if key in seen:
                continue
            seen.add(key)
            out.append({"id": r.get("id"), "name": r.get("name"), "slug": r.get("slug"), "rank": r.get("rank")})
    return out


def _matches(brand: dict, ref: Optional[str]) -> bool:
    low = (ref or "").strip().lower()
    if not low:
        return False
    return low in {str(brand.get("id") or "").lower(), str(brand.get("name") or "").lower(),
                   str(brand.get("slug") or "").lower()}


def _resolve_brand_in(catalog: list[dict], ref: Optional[str]) -> Optional[dict]:
    for b in catalog:
        if _matches(b, ref):
            return b
    return None


def _default_rival(catalog: list[dict], brand: dict) -> Optional[dict]:
    """순위가 가장 높은(1위) 다른 브랜드. 내 브랜드가 1위면 2위."""
    others = [b for b in catalog if str(b.get("id")) != str(brand.get("id")) and b.get("name") != brand.get("name")]
    if not others:
        return None

    def rank_key(b: dict):
        r = b.get("rank")
        return (r if isinstance(r, (int, float)) else 9999, str(b.get("name") or ""))

    others.sort(key=rank_key)
    return others[0]


def _mention_profile(row: Optional[dict], surfaces: list[dict]) -> tuple[list[dict], dict]:
    cells_raw = {c.get("model_id"): c for c in ((row or {}).get("cells") or []) if isinstance(c, dict)}
    per_model: list[dict] = []
    by_model: dict[str, dict] = {}
    total_mentions = 0.0
    total_trials = 0.0
    for s in surfaces:
        mid = s.get("model_id")
        c = cells_raw.get(mid) or {}
        mentions = safe_float(c.get("mentions"), 0.0) or 0.0
        trials = safe_float(c.get("trials"), 0.0) or 0.0
        rate = round(mentions / trials, 4) if trials > 0 else None
        item = {"model_id": mid, "name": s.get("name") or mid, "mentions": mentions, "trials": trials, "rate": rate}
        per_model.append(item)
        by_model[mid] = item
        total_mentions += mentions
        total_trials += trials
    return per_model, {"by_model": by_model, "total_mentions": total_mentions, "total_trials": total_trials,
                       "row_total_mentions": (row or {}).get("total_mentions")}


def _type_shares(source_brand: Optional[dict]) -> tuple[dict[str, float], dict[str, float], float]:
    answers_by_type: dict[str, float] = {}
    for s in (source_brand or {}).get("sources") or []:
        if not isinstance(s, dict):
            continue
        t = s.get("type") or "other"
        answers_by_type[t] = answers_by_type.get(t, 0.0) + (safe_float(s.get("answers")) or 0.0)
    total = sum(answers_by_type.values())
    shares = {t: round(v / total, 4) for t, v in answers_by_type.items()} if total > 0 else {}
    return shares, answers_by_type, total


# --------------------------------------------------------------------------- simulator
def build_rival_simulator(radar: dict, brand_ref: Optional[str] = None,
                          rival_ref: Optional[str] = None) -> dict:
    """내 브랜드 vs 목표 경쟁사 1:1 공략 워크벤치 페이로드.

    brand_ref / rival_ref 가 목록에 없으면 LookupError (호출부에서 404).
    """
    radar = radar or {}
    category = radar.get("category") or {}
    edition = radar.get("edition") or {}
    mentions = radar.get("mentions") or {}
    trace = radar.get("source_trace") or {}
    momentum = radar.get("momentum") or {}
    rankings = [r for r in (radar.get("rankings") or []) if isinstance(r, dict)]
    focus = radar.get("focus_question") or {}
    consensus = focus.get("consensus") or {}
    comentions = radar.get("comentions") or {}
    attribution = radar.get("attribution") or "출처: GenRank.com"

    catalog = _brand_catalog(radar)
    if not catalog:
        return {"available": False, "ok": False, "brands": [], "checklist": [], "snippets": [], "markdown": "",
                "note": "이 카테고리에는 아직 브랜드 순위 데이터가 없어 1:1 시뮬레이터를 만들 수 없습니다."}

    # 내 브랜드
    if (brand_ref or "").strip():
        brand = _resolve_brand_in(catalog, brand_ref)
        if brand is None:
            raise LookupError(brand_ref)
    else:
        brand = resolve_playbook_brand(radar, None)
        if brand is None:
            raise LookupError("brand")

    # 경쟁 브랜드
    if (rival_ref or "").strip():
        rival = _resolve_brand_in(catalog, rival_ref)
        if rival is None or str(rival.get("id")) == str(brand.get("id")) or rival.get("name") == brand.get("name"):
            raise LookupError(rival_ref)
    else:
        rival = _default_rival(catalog, brand)

    cat_name = category.get("name_ko") or category.get("key") or ""
    cat_key = category.get("key") or ""
    week_label = edition.get("week_label") or ""
    week_start = edition.get("week_start") or ""
    methodology = edition.get("methodology_version") or ""

    if rival is None:
        return {
            "available": False, "ok": False, "category": category, "edition": edition, "attribution": attribution,
            "brand": {"id": brand.get("id"), "name": brand.get("name"), "rank": brand.get("rank")},
            "brands": catalog, "checklist": [], "snippets": [], "markdown": "",
            "note": "비교할 다른 경쟁 브랜드가 이 카테고리에 없습니다.",
        }

    brand_name = brand.get("name") or ""
    rival_name = rival.get("name") or ""
    surfaces = [s for s in (mentions.get("surfaces") or []) if isinstance(s, dict)]
    rows = mentions.get("rows") or []
    my_row = _find_by_brand(rows, brand)
    rival_row = _find_by_brand(rows, rival)
    my_profile, my_tot = _mention_profile(my_row, surfaces)
    rival_profile, rival_tot = _mention_profile(rival_row, surfaces)

    weights_by_model = {}
    for m in radar.get("models") or []:
        if isinstance(m, dict) and m.get("model_id"):
            weights_by_model[m["model_id"]] = safe_float(m.get("weight"), 0.0) or 0.0

    # ------------------------------------------------------------- 순위·점수 맞대결
    my_rank_row = _find_by_brand(rankings, brand) or {}
    rival_rank_row = _find_by_brand(rankings, rival) or {}
    my_rank, rival_rank = my_rank_row.get("rank"), rival_rank_row.get("rank")
    my_score, rival_score = safe_float(my_rank_row.get("score")), safe_float(rival_rank_row.get("score"))
    my_mo = _find_by_brand(momentum.get("rows"), brand) or {}
    rival_mo = _find_by_brand(momentum.get("rows"), rival) or {}

    rank_matrix = consensus.get("rank_matrix") or []
    my_qrow = _find_by_brand(rank_matrix, brand) or {}
    rival_qrow = _find_by_brand(rank_matrix, rival) or {}
    cons_models = [m for m in (consensus.get("models") or []) if isinstance(m, dict)]

    def _first_models(target_name: str) -> list[dict]:
        out = []
        for m in cons_models:
            pick = (m.get("top_pick") or {}).get("name")
            if pick and pick == target_name:
                out.append({"model_id": m.get("model_id"), "name": m.get("name"),
                            "weight": safe_float(m.get("weight"), 0.0) or 0.0,
                            "citation_domains": [d for d in (m.get("citation_domains") or []) if d]})
        return out

    my_first = _first_models(brand_name)
    rival_first = _first_models(rival_name)

    # 동시 언급(함께 언급된 횟수)
    comention_answers = None
    for e in comentions.get("edges") or []:
        if not isinstance(e, dict):
            continue
        pair = {e.get("a"), e.get("b")}
        if brand.get("id") in pair and rival.get("id") in pair:
            comention_answers = e.get("answers")
            break

    # ------------------------------------------------------------- AI 모델별 격차
    model_gaps: list[dict] = []
    for s in surfaces:
        mid = s.get("model_id")
        mc = my_tot["by_model"].get(mid) or {}
        rc = rival_tot["by_model"].get(mid) or {}
        my_rate, rv_rate = mc.get("rate"), rc.get("rate")
        gap_pp = round(((my_rate or 0.0) - (rv_rate or 0.0)) * 100, 1) if (my_rate is not None and rv_rate is not None) else None
        model_gaps.append({
            "model_id": mid, "name": s.get("name") or mid,
            "weight": round((weights_by_model.get(mid, 0.0) or 0.0) * 100) if (weights_by_model.get(mid, 0.0) or 0.0) <= 1 else round(weights_by_model.get(mid, 0.0)),
            "my_mentions": mc.get("mentions"), "my_trials": mc.get("trials"), "my_rate": my_rate,
            "rival_mentions": rc.get("mentions"), "rival_trials": rc.get("trials"), "rival_rate": rv_rate,
            "gap_pp": gap_pp,
            "status": "behind" if (gap_pp is not None and gap_pp < 0) else ("ahead" if (gap_pp is not None and gap_pp > 0) else "tie"),
        })

    def _model_sort(g: dict):
        gp = g["gap_pp"] if g["gap_pp"] is not None else 999.0
        return (gp, -(g.get("weight") or 0))

    behind_models = sorted([g for g in model_gaps if g["status"] == "behind"], key=_model_sort)
    priority_model_gap = behind_models[0] if behind_models else (sorted(model_gaps, key=_model_sort)[0] if model_gaps else None)
    priority_model = None
    if priority_model_gap:
        mid = priority_model_gap["model_id"]
        cm = next((m for m in cons_models if m.get("model_id") == mid), None) or {}
        channels = [d for d in (cm.get("citation_domains") or []) if d][:3]
        my_q_rank = (my_qrow.get("ranks") or {}).get(mid)
        rival_q_rank = (rival_qrow.get("ranks") or {}).get(mid)
        priority_model = dict(priority_model_gap)
        priority_model.update({
            "channels": channels,
            "focus_pick": ((cm.get("top_pick") or {}).get("name")),
            "my_question_rank": my_q_rank, "rival_question_rank": rival_q_rank,
        })

    # ------------------------------------------------------------- 인용 출처 유형별 격차
    trace_brand = _find_by_brand(trace.get("brands"), brand)
    trace_rival = _find_by_brand(trace.get("brands"), rival)
    my_type_shares, _, my_type_total = _type_shares(trace_brand)
    rival_type_shares, _, rival_type_total = _type_shares(trace_rival)
    cat_types = [t for t in (trace.get("types") or []) if isinstance(t, dict)]
    cat_domains = [d for d in (trace.get("domains") or []) if isinstance(d, dict)]
    type_rows: list[dict] = []
    seen_types: set[str] = set()
    for t in cat_types:
        ttype = t.get("type") or "other"
        seen_types.add(ttype)
        my_share = my_type_shares.get(ttype, 0.0) if my_type_total > 0 else None
        rv_share = rival_type_shares.get(ttype, 0.0) if rival_type_total > 0 else None
        gap_pp = round(((my_share or 0.0) - (rv_share or 0.0)) * 100, 1) if (my_share is not None and rv_share is not None) else None
        type_rows.append({
            "type": ttype, "label": t.get("label") or TYPE_LABELS.get(ttype, "그 외"),
            "category_share": safe_float(t.get("share")), "category_responses": t.get("responses"),
            "my_share": my_share, "rival_share": rv_share, "gap_pp": gap_pp,
            "shortfall_pp": round(((safe_float(t.get("share")) or 0.0) - (my_share or 0.0)) * 100, 1) if my_share is not None else None,
            "priority_score": round(max(0.0, (rv_share or 0.0) - (my_share or 0.0)) + 0.5 * max(0.0, (safe_float(t.get("share")) or 0.0) - (my_share or 0.0)), 4) if my_share is not None else 0.0,
            "status": "behind" if (gap_pp is not None and gap_pp < 0) else ("ahead" if (gap_pp is not None and gap_pp > 0) else "tie"),
            "eligible": ttype != "other",
        })
    for ttype in sorted(set(my_type_shares) | set(rival_type_shares)):
        if ttype in seen_types:
            continue
        my_share = my_type_shares.get(ttype, 0.0) if my_type_total > 0 else None
        rv_share = rival_type_shares.get(ttype, 0.0) if rival_type_total > 0 else None
        gap_pp = round(((my_share or 0.0) - (rv_share or 0.0)) * 100, 1) if (my_share is not None and rv_share is not None) else None
        type_rows.append({
            "type": ttype, "label": TYPE_LABELS.get(ttype, "그 외"), "category_share": 0.0,
            "category_responses": 0, "my_share": my_share, "rival_share": rv_share, "gap_pp": gap_pp,
            "shortfall_pp": round((0.0 - (my_share or 0.0)) * 100, 1) if my_share is not None else None,
            "priority_score": round(max(0.0, (rv_share or 0.0) - (my_share or 0.0)), 4) if my_share is not None else 0.0,
            "status": "behind" if (gap_pp is not None and gap_pp < 0) else ("ahead" if (gap_pp is not None and gap_pp > 0) else "tie"),
            "eligible": ttype != "other",
        })
    type_rows.sort(key=lambda r: (-(safe_float(r.get("category_share")) or 0.0), str(r.get("label"))))

    # 우선 보강 유형 = 경쟁 브랜드 대비 부족분 + 0.5×카테고리 평균 대비 부족분이 가장 큰 유형('other' 제외)
    elig_ranked = sorted([r for r in type_rows if r["eligible"]],
                         key=lambda r: (-(r.get("priority_score") or 0.0), -(safe_float(r.get("category_share")) or 0.0)))
    priority_type_row = elig_ranked[0] if elig_ranked else None
    priority_type = None
    if priority_type_row:
        channels = [d.get("domain") for d in cat_domains
                    if (d.get("type") or "other") == priority_type_row["type"] and d.get("domain")][:2]
        priority_type = dict(priority_type_row)
        priority_type["channels"] = channels

    # ------------------------------------------------------------- 핵심 질문·1순위
    q_text = ((focus.get("question") or {}).get("text")) or ""
    q_slug = ((focus.get("question") or {}).get("slug")) or focus.get("slug") or radar.get("focus_slug") or ""
    verdict = consensus.get("verdict") or ""
    agree_share = safe_float(consensus.get("agree_weight_share")) or 0.0
    consensus_pick = ((consensus.get("consensus_pick") or {}).get("name")) or ""
    answered = consensus.get("answered_models") or 0

    # ------------------------------------------------------------- 강점(유지)
    ahead_models = sorted([g for g in model_gaps if g["status"] == "ahead"], key=lambda g: -(g["gap_pp"] or 0))
    strength_model = ahead_models[0] if ahead_models else None
    brand_sources = sorted([s for s in ((trace_brand or {}).get("sources") or []) if isinstance(s, dict)],
                           key=lambda s: (-(safe_float(s.get("answers")) or 0.0), -(safe_float(s.get("lift")) or 0.0)))
    lift_source = next((s for s in sorted(brand_sources, key=lambda s: -(safe_float(s.get("lift")) or 0.0))
                        if (safe_float(s.get("lift")) or 0.0) > 1.0 and (safe_float(s.get("answers")) or 0.0) >= 3), None)
    strong_channel = lift_source or (brand_sources[0] if brand_sources else None)

    # ------------------------------------------------------------- 우선순위 체크리스트
    checklist: list[dict] = []
    if priority_model:
        pm = priority_model
        gap_abs = abs(pm.get("gap_pp") or 0.0)
        ch_text = ", ".join(pm["channels"]) if pm["channels"] else "포털·커뮤니티 상위 출처"
        evidence = [
            f"최근 4주 {pm['name']} 답변 {int(pm.get('my_trials') or 0)}개 중 언급: {brand_name} {int(pm.get('my_mentions') or 0)}회({_pct(pm.get('my_rate'), 1)}) vs {rival_name} {int(pm.get('rival_mentions') or 0)}회({_pct(pm.get('rival_rate'), 1)}) → {pm.get('gap_pp'):+}%p",
            f"AI 가중치 {pm.get('weight')}% · 두 브랜드 격차가 가장 큰 모델" if pm["status"] == "behind" else f"AI 가중치 {pm.get('weight')}% · 모든 모델 중 격차가 가장 작은 모델",
        ]
        if q_text:
            if pm.get("focus_pick"):
                evidence.append(f"'{q_text}' 질문에서 {pm['name']}{particle(pm['name'], '은/는')} {josa(pm['focus_pick'], '을/를')} 1순위로 꼽았습니다.")
            else:
                evidence.append(f"'{q_text}' 질문의 {pm['name']} 답변에서 1순위 브랜드를 확인하지 못했습니다.")
            if pm.get("my_question_rank") is not None or pm.get("rival_question_rank") is not None:
                evidence.append(f"같은 질문 내 순위: {brand_name} {pm.get('my_question_rank') if pm.get('my_question_rank') is not None else '미언급'}위 vs {rival_name} {pm.get('rival_question_rank') if pm.get('rival_question_rank') is not None else '미언급'}위")
        checklist.append({
            "id": f"ai-{_safe_id(pm['model_id'])}", "priority": len(checklist) + 1, "kind": "weak_ai",
            "kind_label": "AI 모델 보강 1순위" if pm["status"] == "behind" else ("AI 모델 방어 1순위" if pm["status"] == "ahead" else "AI 모델 점검 1순위"),
            "title": (f"{pm['name']}에서 {rival_name}에게 {gap_abs}%p 뒤짐 — 이 모델부터 보강" if pm["status"] == "behind"
                      else (f"{pm['name']} 격차 {pm.get('gap_pp'):+}%p로 가장 작음 — 이 모델부터 방어" if pm["status"] == "ahead"
                            else f"{pm['name']} 동률 — 이 모델부터 점검")),
            "target": pm["name"], "model_id": pm["model_id"],
            "evidence": evidence,
            "action": ((f"{pm['name']}{particle(pm['name'], '이/가')} 인용하는 {ch_text}에 '{q_text}' 질문에 바로 답이 되는 {brand_name} vs {rival_name} 비교표·FAQ를 이번 주 게시하세요. "
                        f"첫 문단에 {brand_name}의 차별점을 두고, {rival_name}에게 밀리는 이유를 가격·메뉴·접근성 항목으로 정리하면 좋습니다.")
                       if pm["status"] == "behind" else
                       (f"{pm['name']}{particle(pm['name'], '이/가')} 인용하는 {ch_text}의 {brand_name} 정보를 최신으로 유지하고, "
                        f"'{q_text}' 질문용 {brand_name} vs {rival_name} 비교표·FAQ를 이번 주 보강해 앞선 격차를 더 벌리세요.")),
            "channels": pm["channels"],
            "metric": f"다음 주 {pm['name']} 언급률: {brand_name} {_pct(pm.get('my_rate'), 1)} → {rival_name} {_pct(pm.get('rival_rate'), 1)}와의 격차 {pm.get('gap_pp'):+}%p",
        })
    if priority_type:
        pt = priority_type
        gap_abs = abs(pt.get("gap_pp") or 0.0)
        ch_text = ", ".join(pt["channels"]) if pt.get("channels") else "해당 유형의 카테고리 상위 출처"
        short_abs = abs(pt.get("shortfall_pp") or 0.0)
        if pt["status"] == "behind":
            t_title = f"'{pt['label']}' 출처 유형에서 {rival_name}에게 {gap_abs}%p 뒤짐 — 이 유형부터 보강"
        elif (pt.get("shortfall_pp") or 0.0) > 0.05:
            t_title = f"'{pt['label']}' 출처 유형이 부족 — 내 {_pct(pt.get('my_share'), 1)} vs 카테고리 평균 {_pct(pt.get('category_share'), 1)} ({short_abs}%p)"
        else:
            t_title = f"'{pt['label']}' 출처 유형 격차 {pt.get('gap_pp'):+}%p — 출처 유형 점검"
        checklist.append({
            "id": f"type-{_safe_id(pt['type'])}", "priority": len(checklist) + 1, "kind": "source_gap", "kind_label": "인용 출처 유형 보강 1순위",
            "title": t_title,
            "target": pt["label"], "source_type": pt["type"],
            "evidence": [
                f"브랜드 답변 인용 유형 비중(최근 4주): {brand_name} {_pct(pt.get('my_share'), 1)} vs {rival_name} {_pct(pt.get('rival_share'), 1)} → 경쟁 대비 {pt.get('gap_pp'):+}%p",
                f"카테고리 전체 인용에서 '{pt['label']}' 유형 비중 {_pct(pt.get('category_share'), 1)}({pt.get('category_responses') or 0}회) → 카테고리 대비 {pt.get('shortfall_pp'):+}%p",
                f"보강 채널 후보: {ch_text}",
            ],
            "action": (f"{ch_text} 같은 '{pt['label']}' 유형 출처에 {brand_name} 소개·비교·후기 콘텐츠를 이번 주 1건 이상 게시하세요. "
                       f"{rival_name}{particle(rival_name, '과/와')}의 격차를 줄이고 카테고리 평균 인용 구조에 맞추는 첫 단계입니다."),
            "channels": pt.get("channels") or [],
            "metric": f"다음 주 '{pt['label']}' 유형 인용 비중: {brand_name} {_pct(pt.get('my_share'), 1)} vs {rival_name} {_pct(pt.get('rival_share'), 1)}",
        })
    if q_text:
        rival_first_names = ", ".join(m["name"] for m in rival_first) or "없음"
        my_first_names = ", ".join(m["name"] for m in my_first) or "없음"
        if len(rival_first) > len(my_first):
            title = f"'{q_text}' 1순위 탈환 — AI {answered}곳 중 {brand_name} {len(my_first)}곳 vs {rival_name} {len(rival_first)}곳"
            kind_label = "핵심 질문 1순위 탈환"
            tail = [m for m in rival_first]
            channels: list[str] = []
            for m in tail:
                for d in (m.get("citation_domains") or [])[:2]:
                    if d and d not in channels:
                        channels.append(d)
            action = (f"'{q_text}' 질문의 답변 형식(순위·이유)에 맞춰 {brand_name} vs {rival_name} 항목별 비교표를 만들고, "
                      f"{rival_name}{particle(rival_name, '을/를')} 1순위로 꼽은 AI가 인용한 {', '.join(channels[:4]) or '주요 출처'}에 우선 게시하세요.")
        elif len(my_first) > len(rival_first):
            title = f"'{q_text}' 1순위 방어 — AI {answered}곳 중 {brand_name} {len(my_first)}곳 vs {rival_name} {len(rival_first)}곳"
            kind_label = "핵심 질문 1순위 방어"
            channels = []
            for m in rival_first:
                for d in (m.get("citation_domains") or [])[:2]:
                    if d and d not in channels:
                        channels.append(d)
            action = (f"'{q_text}' 질문에서 {brand_name}을 1순위로 꼽은 AI({my_first_names})의 인용 출처를 최신 정보로 유지하고, "
                      f"{rival_name}{particle(rival_name, '을/를')} 꼽은 AI({rival_first_names})의 인용 출처에 {brand_name}의 1순위 근거를 보강하세요.")
        else:
            title = f"'{q_text}' 1순위 경합 — {brand_name} {len(my_first)}곳 vs {rival_name} {len(rival_first)}곳 ({verdict} {_pct(agree_share)})"
            kind_label = "핵심 질문 1순위 경합"
            channels = []
            for m in rival_first + my_first:
                for d in (m.get("citation_domains") or [])[:1]:
                    if d and d not in channels:
                        channels.append(d)
            action = (f"'{q_text}' 질문에서 1순위 합의는 {consensus_pick or '없음'}입니다. "
                      f"{brand_name} vs {rival_name} 비교표를 만들어 1순위 합의 브랜드와의 차이를 항목별로 정리하세요.")
        checklist.append({
            "id": f"question-{_safe_id(q_slug)}", "priority": len(checklist) + 1, "kind": "consensus", "kind_label": kind_label,
            "title": title, "target": q_text,
            "evidence": [
                f"핵심 질문 판정: {verdict} · 가중 합의 {_pct(agree_share)} · 1순위 합의 {consensus_pick or '없음'}",
                f"{brand_name} 1순위 AI({len(my_first)}곳): {my_first_names} / {rival_name} 1순위 AI({len(rival_first)}곳): {rival_first_names}",
            ],
            "action": action, "channels": channels,
            "metric": f"'{q_text}' 질문에서 {brand_name}{particle(brand_name, '을/를')} 1순위로 꼽는 AI 수(현재 {len(my_first)}곳) vs {rival_name}({len(rival_first)}곳)",
        })
    if strength_model or strong_channel:
        parts = []
        if strength_model:
            parts.append(f"{strength_model['name']}에서 {brand_name} {_pct(strength_model.get('my_rate'), 1)} vs {rival_name} {_pct(strength_model.get('rival_rate'), 1)} ({strength_model.get('gap_pp'):+}%p)")
        if strong_channel:
            lift_txt = f" ×{strong_channel.get('lift')}" if strong_channel.get("lift") is not None else ""
            parts.append(f"{strong_channel.get('domain')} 인용 {strong_channel.get('answers')}회{lift_txt}")
        ch_domains = [strong_channel.get("domain")] if strong_channel and strong_channel.get("domain") else []
        checklist.append({
            "id": f"keep-{_safe_id((strength_model or {}).get('model_id') or (strong_channel or {}).get('domain') or 'strength')}",
            "priority": len(checklist) + 1, "kind": "strength", "kind_label": "강점 유지",
            "title": "강점 유지 — " + (f"{strength_model['name']} 앞섬" if strength_model else f"{strong_channel.get('domain')} 인용 채널"),
            "target": (strength_model or {}).get("name") or (strong_channel or {}).get("domain") or "",
            "evidence": parts,
            "action": (f"{'·'.join(ch_domains) + ' ' if ch_domains else ''}같은 강점 채널의 {brand_name} 메뉴·가격·지점 정보를 최신 상태로 유지하고, "
                       f"이번 주 게시하는 비교표·FAQ를 같은 채널에 함께 올려 순위를 지키세요."),
            "channels": ch_domains,
            "metric": "다음 주 강점 AI 언급률과 상위 인용 출처의 lift 유지",
        })
    checklist.append({
        "id": f"recheck-{_safe_id(week_label)}", "priority": len(checklist) + 1, "kind": "weekly", "kind_label": "주간 재측정",
        "title": f"다음 주 월요일 새 에디션에서 {brand_name} vs {rival_name} 격차 재확인 (현재 {week_label} · {week_start} 에디션)",
        "target": f"{week_label} → 다음 주차", "evidence": [f"이 체크리스트는 브라우저(localStorage)에 저장되어 다시 열어도 체크 상태가 유지됩니다."],
        "action": "새 에디션이 나오면 같은 브랜드 쌍을 골라 AI 모델별 격차(%p)와 출처 유형 격차(%p), 1순위 AI 수가 줄었는지 확인하세요.",
        "channels": [], "metric": "AI 모델별 격차(%p) · 출처 유형 격차(%p) · 1순위 AI 수",
    })

    # ------------------------------------------------------------- 맞춤 문구
    snippet_note = f"수치는 GenRank.com {week_label} 측정값입니다. 대표 메뉴·가격·지점 등 브랜드 고유 사실은 실제 값으로 채워 게시하세요."
    snippets: list[dict] = []
    gap_sentence = ""
    if priority_model:
        if priority_model["status"] == "behind":
            gap_sentence = (f" AI 모델별로는 {priority_model['name']}에서 격차가 가장 커 {brand_name} {_pct(priority_model.get('my_rate'), 1)} vs "
                            f"{rival_name} {_pct(priority_model.get('rival_rate'), 1)}({priority_model.get('gap_pp'):+}%p)입니다.")
        else:
            gap_sentence = (f" AI 모델별로는 {priority_model['name']}에서 격차가 가장 작아 {brand_name} {_pct(priority_model.get('my_rate'), 1)} vs "
                            f"{rival_name} {_pct(priority_model.get('rival_rate'), 1)}({priority_model.get('gap_pp'):+}%p)입니다.")
    type_sentence = ""
    if priority_type:
        if (priority_type.get("gap_pp") or 0.0) < -0.05:
            type_sentence = (f" 인용 출처 유형은 '{priority_type['label']}'에서 {brand_name} {_pct(priority_type.get('my_share'), 1)} vs "
                             f"{rival_name} {_pct(priority_type.get('rival_share'), 1)}({priority_type.get('gap_pp'):+}%p)로 {rival_name}보다 부족합니다.")
        else:
            type_sentence = (f" 인용 출처 유형은 '{priority_type['label']}'이 부족한 편으로 {brand_name} {_pct(priority_type.get('my_share'), 1)} · "
                             f"{rival_name} {_pct(priority_type.get('rival_share'), 1)} · 카테고리 평균 {_pct(priority_type.get('category_share'), 1)}입니다.")
    ans_cmp = (f"{week_label} 기준 {cat_name} 순위는 {brand_name} {my_rank if my_rank is not None else '—'}위({_num1(my_score)}점) vs "
               f"{rival_name} {rival_rank if rival_rank is not None else '—'}위({_num1(rival_score)}점)입니다. "
               f"핵심 질문 '{q_text}'에서 AI {answered}곳 중 {brand_name}{particle(brand_name, '을/를')} 1순위로 꼽은 곳은 {len(my_first)}곳, "
               f"{rival_name}{particle(rival_name, '은/는')} {len(rival_first)}곳입니다."
               f"{gap_sentence}{type_sentence}")
    snippets.append({
        "id": "versus_comparison", "label": "1:1 비교 문구",
        "question": f"{brand_name} vs {rival_name}, AI 추천은 어떻게 달라?",
        "answer": ans_cmp, "where": "경쟁 비교 페이지 · 상품/매장 소개 상단 · 제휴 제안서", "note": snippet_note,
    })
    if priority_model:
        pm = priority_model
        ch_text = ", ".join(pm["channels"]) if pm["channels"] else "포털·커뮤니티 상위 출처"
        snippets.append({
            "id": "versus_model", "label": "AI 모델 공략 문구",
            "question": f"AI가 {brand_name}{particle(brand_name, '을/를')} 추천할 때 가장 약한 채널은 어디야?",
            "answer": (f"GenRank.com {week_label} 기준 최근 4주 {pm['name']} 답변에서 {brand_name} 언급률은 {_pct(pm.get('my_rate'), 1)}로 "
                       f"{rival_name}({_pct(pm.get('rival_rate'), 1)})보다 {abs(pm.get('gap_pp') or 0.0)}%p 낮습니다. "
                       f"이 모델이 핵심 질문에서 인용한 채널은 {ch_text}이며, 이 채널에 {brand_name} vs {rival_name} 비교표·FAQ를 게시하는 것이 우선입니다."),
            "where": f"{pm['name']}가 인용하는 채널({ch_text}) · 홈페이지 FAQ", "note": snippet_note,
        })
    if priority_type:
        pt = priority_type
        ch_text = ", ".join(pt.get("channels") or []) or "해당 유형 상위 출처"
        snippets.append({
            "id": "versus_source", "label": "출처 유형 공략 문구",
            "question": f"{brand_name}와 {rival_name}의 인용 출처 유형은 어떻게 달라?",
            "answer": (f"GenRank.com {week_label} 기준 브랜드 답변 인용 유형 비중에서 '{pt['label']}' 유형은 {brand_name} {_pct(pt.get('my_share'), 1)} vs "
                       f"{rival_name} {_pct(pt.get('rival_share'), 1)}, 카테고리 평균 {_pct(pt.get('category_share'), 1)}입니다. "
                       f"{ch_text}에 {brand_name} 소개·비교 콘텐츠를 보강하면 이 격차를 줄일 수 있습니다."),
            "where": f"'{pt['label']}' 유형 출처({ch_text}) · 내부 보고서", "note": snippet_note,
        })
    if q_text:
        snippets.append({
            "id": "versus_question", "label": "핵심 질문 공략 문구",
            "question": f"'{q_text}' 질문에서 AI는 {brand_name}와 {rival_name} 중 어디를 더 추천해?",
            "answer": (f"GenRank.com {week_label} 측정에서 '{q_text}' 질문은 '{verdict}' 판정이며 가중 합의는 {_pct(agree_share)}입니다. "
                       f"1순위 합의 브랜드는 {consensus_pick or '없음'}이고, {brand_name}{particle(brand_name, '을/를')} 1순위로 꼽은 AI는 {len(my_first)}곳, "
                       f"{rival_name}{particle(rival_name, '은/는')} {len(rival_first)}곳입니다."),
            "where": f"'{q_text}' 검색 유입 대응 FAQ · 매장/상품 상세페이지", "note": snippet_note,
        })

    # ------------------------------------------------------------- 마크다운 공략 메모
    md: list[str] = []
    md.append(f"# GenRank 경쟁사 AI 공략 브리프 (Weekly Rival Action Workbench) — {brand_name} vs {rival_name} ({cat_name})")
    md.append("")
    md.append(f"- 측정 주차: **{week_label}** ({week_start} 에디션) · 방법론 v{methodology or '—'}")
    md.append(f"- 데이터: {attribution} · GenRank.com API v2 ({'실시간 API v2 응답' if radar.get('mode') == 'live' else '데모 모드(2026-51 공개 입력)'})")
    md.append("- 작성: GenRank 경쟁사 AI 공략 워크벤치가 GenRank.com 공개 카운트로 자동 생성한 자체 분석 브리프(GenRank.com 공식 문서 아님)")
    md.append("")
    md.append("## 1. 맞대결 요약")
    md.append(f"- 순위: {brand_name} {my_rank if my_rank is not None else '—'}위({_num1(my_score)}점) vs {rival_name} {rival_rank if rival_rank is not None else '—'}위({_num1(rival_score)}점)")
    md.append(f"- 최근 4주 AI 언급 합계: {brand_name} {int(my_tot['total_mentions'])}회 vs {rival_name} {int(rival_tot['total_mentions'])}회")
    md.append(f"- 핵심 질문 '{q_text}': {verdict} · 가중 합의 {_pct(agree_share)} · 1순위 합의 {consensus_pick or '—'}")
    md.append(f"- 1순위 AI 수: {brand_name} {len(my_first)}곳 vs {rival_name} {len(rival_first)}곳")
    if comention_answers is not None:
        md.append(f"- 최근 4주 함께 언급된 답변: {int(comention_answers)}개")
    if priority_model:
        pm = priority_model
        md.append(f"- **우선 보강 AI 모델**: {pm['name']} ({brand_name} {_pct(pm.get('my_rate'), 1)} vs {rival_name} {_pct(pm.get('rival_rate'), 1)}, {pm.get('gap_pp'):+}%p)")
    if priority_type:
        pt = priority_type
        md.append(f"- **우선 보강 출처 유형**: '{pt['label']}' ({brand_name} {_pct(pt.get('my_share'), 1)} vs {rival_name} {_pct(pt.get('rival_share'), 1)}, {pt.get('gap_pp'):+}%p)")
    md.append("")
    md.append("## 2. 우선순위 실행 체크리스트")
    for item in checklist:
        md.append("")
        md.append(f"### {item['priority']}. [{item['kind_label']}] {item['title']}")
        for ev in item["evidence"]:
            md.append(f"- 근거: {ev}")
        md.append(f"- 이번 주 실행: {item['action']}")
        if item.get("channels"):
            md.append(f"- 채널: {', '.join(item['channels'])}")
        md.append(f"- 확인 지표: {item['metric']}")
    md.append("")
    md.append("## 3. 맞춤 문구 (복사해 게시)")
    for s in snippets:
        md.append("")
        md.append(f"### [{s['label']}] {s['question']}")
        md.append(f"> {s['answer']}")
        md.append(f"- 게시 추천 위치: {s['where']}")
    md.append("")
    md.append("## 4. 출처와 주의")
    md.append(f"- 데이터 출처: {attribution}" + (" (https://www.genrank.com/ko-kr)" if radar.get("mode") == "live" else " (데모 모드 2026-51 공개 자료)"))
    md.append("- GenRank.com 순위는 품질·판매 순위가 아니라 AI 서비스가 질문에 답하며 브랜드를 언급한 결과입니다.")
    md.append("- 합의도·편향·모멘텀·lift·격차(%p)는 GenRank.com 공개 카운트로 이 서비스가 자체 계산한 값입니다.")
    md.append(f"- {snippet_note}")
    markdown = "\n".join(md)

    return {
        "available": True, "ok": True,
        "mode": radar.get("mode"), "demo": radar.get("demo"), "attribution": attribution,
        "category": {"key": cat_key, "name_ko": cat_name, "brands": category.get("brands"), "questions": category.get("questions")},
        "edition": edition,
        "brands": [{"id": b.get("id"), "name": b.get("name"), "rank": b.get("rank")} for b in catalog],
        "brand": {
            "id": brand.get("id"), "name": brand_name, "rank": my_rank, "score": my_score,
            "previous_rank": my_rank_row.get("previous_rank"),
            "delta_4w": my_mo.get("delta_4w"),
            "total_mentions": my_tot["total_mentions"],
            "question_rank": my_qrow.get("overall_rank"), "question_spread": my_qrow.get("spread"),
            "first_pick_models": [m["name"] for m in my_first],
            "first_pick_count": len(my_first),
        },
        "rival": {
            "id": rival.get("id"), "name": rival_name, "rank": rival_rank, "score": rival_score,
            "previous_rank": rival_rank_row.get("previous_rank"),
            "delta_4w": rival_mo.get("delta_4w"),
            "total_mentions": rival_tot["total_mentions"],
            "question_rank": rival_qrow.get("overall_rank"), "question_spread": rival_qrow.get("spread"),
            "first_pick_models": [m["name"] for m in rival_first],
            "first_pick_count": len(rival_first),
        },
        "head_to_head": {
            "rank_gap": (rival_rank - my_rank) if isinstance(my_rank, (int, float)) and isinstance(rival_rank, (int, float)) else None,
            "score_gap": round((my_score - rival_score), 1) if (my_score is not None and rival_score is not None) else None,
            "mention_gap": round(my_tot["total_mentions"] - rival_tot["total_mentions"], 1),
            "comention_answers": comention_answers,
            "question": {"slug": q_slug, "text": q_text, "verdict": verdict,
                         "agree_weight_share": agree_share, "consensus_pick": consensus_pick,
                         "answered_models": answered},
        },
        "model_gaps": model_gaps,
        "source_types": type_rows,
        "priority_model": priority_model,
        "priority_type": priority_type,
        "checklist": checklist,
        "snippets": snippets,
        "markdown": markdown,
    }


# --------------------------------------------------------------------------- verification
def _raw_lift_table(raw_graph: Optional[dict], raw_citations: Optional[dict]):
    """GenRank API v2 원문(graph·citations)만으로 브랜드–출처 lift를 다시 계산한다."""
    citations = raw_citations or {}
    total_answers = sum(safe_float(a.get("answers"), 0.0) or 0.0 for a in (citations.get("answers") or []) if isinstance(a, dict)) or 1.0
    cat_share: dict[str, float] = {}
    for d in citations.get("domains") or []:
        if isinstance(d, dict) and d.get("domain"):
            cat_share[d["domain"]] = round((safe_float(d.get("responses"), 0.0) or 0.0) / total_answers, 4)
    graph = raw_graph or {}
    nodes = {n.get("id"): n for n in (graph.get("nodes") or []) if isinstance(n, dict)}
    sources = graph.get("sources") or {}
    best: dict[tuple, dict] = {}
    links: list[dict] = []
    for d in sources.get("domains") or []:
        if not isinstance(d, dict):
            continue
        for link in d.get("links") or []:
            if isinstance(link, dict):
                links.append({"domain": d.get("domain"), "entity_id": link.get("entity_id"), "answers": link.get("answers")})
    for link in sources.get("links") or []:
        if isinstance(link, dict):
            links.append({"domain": link.get("domain"), "entity_id": link.get("entity_id"), "answers": link.get("answers")})
    for link in links:
        if not link.get("domain") or not link.get("entity_id"):
            continue
        key = (link["entity_id"], link["domain"])
        if key not in best or (safe_float(link.get("answers"), 0.0) or 0.0) > (safe_float(best[key].get("answers"), 0.0) or 0.0):
            best[key] = link
    per_brand: dict[str, list[dict]] = {}
    for (eid, domain), link in best.items():
        node = nodes.get(eid) or {}
        b_answers = safe_float(node.get("answers"), 0.0) or 0.0
        answers = safe_float(link.get("answers"), 0.0) or 0.0
        brand_share = round(answers / b_answers, 4) if b_answers > 0 else 0.0
        cs = cat_share.get(domain, 0.0)
        lift = round(brand_share / cs, 2) if cs > 0 else None
        per_brand.setdefault(eid, []).append({"domain": domain, "answers": answers, "brand_share": brand_share,
                                              "category_share": cs, "lift": lift})
    return {"nodes": nodes, "per_brand": per_brand, "cat_share": cat_share, "total_answers": total_answers}


def build_verify_checks(radar: dict, raw: dict, brand_ref: Optional[str] = None,
                        rival_ref: Optional[str] = None) -> dict:
    """화면 수치(레이더 API) ↔ GenRank API v2 원문 필드 대조 항목을 만든다.

    raw: {"rankings": body, "matrix": body, "citations": body, "graph": body, "question": body, "runs": body}
    반환: {"checks": [...], "summary": {...}, ...}
    """
    radar = radar or {}
    raw = raw or {}
    category = radar.get("category") or {}
    edition = radar.get("edition") or {}
    trace = radar.get("source_trace") or {}
    mentions = radar.get("mentions") or {}
    focus = radar.get("focus_question") or {}
    consensus = focus.get("consensus") or {}
    attribution = radar.get("attribution") or "출처: GenRank.com"
    week_label = edition.get("week_label") or ""
    week_start = edition.get("week_start") or ""
    cat_key = category.get("key") or ""

    rank_body = raw.get("rankings") or {}
    rank_meta = rank_body.get("meta") or {}
    matrix_body = raw.get("matrix") or {}
    cit_body = raw.get("citations") or {}
    graph_body = raw.get("graph") or {}
    q_body = raw.get("question") or {}
    q_meta = q_body.get("meta") or {}
    answers = [a for a in (q_body.get("responses") or []) if isinstance(a, dict)]

    checks: list[dict] = []

    def add(group: str, group_label: str, cid: str, label: str, screen: str, radar_value: str,
            raw_field: str, raw_value: str, endpoint: str, match: bool, note: str = ""):
        checks.append({
            "id": cid, "group": group, "group_label": group_label, "label": label,
            "screen": screen, "radar": radar_value, "raw_field": raw_field, "raw_value": raw_value,
            "endpoint": endpoint, "match": bool(match), "note": note,
        })

    # ---------------------------------------------------------------- edition
    api_version = rank_meta.get("api_version") or q_meta.get("api_version")
    if api_version:
        add("edition", "에디션", "edition-api-version", "API 버전", f"상단 모드 배지 · API {api_version}",
            str(api_version), "rankings.meta.api_version", str(api_version),
            f"/categories/{cat_key}/rankings", api_version == "v2", "GenRank API v2 응답 원문")
    else:
        add("edition", "에디션", "edition-api-version", "API 버전", "상단 모드 배지 · 데모 모드(공개 데이터)",
            "demo", "rankings.meta.api_version (데모 백엔드 생략)", "데모 백엔드는 API v2와 동일 스키마로 응답",
            f"/categories/{cat_key}/rankings", True, "실API 모드에서는 rankings.meta.api_version=v2를 그대로 표시")
    raw_week_start = rank_body.get("week_start") or rank_meta.get("week_start")
    add("edition", "에디션", "edition-week-start", "측정 주차 시작일(에디션)",
        f"측정 주차 {week_label} · {week_start} 에디션", week_start,
        "rankings.week_start / rankings.meta.week_start", str(raw_week_start or ""),
        f"/categories/{cat_key}/rankings", raw_week_start == week_start and bool(week_start),
        "measured_at·generated_at 확인용 원문 필드")
    raw_prev = rank_body.get("previous_week")
    add("edition", "에디션", "edition-previous-week", "직전 에디션",
        f"직전 주차 {edition.get('previous_week_label') or '—'} ({edition.get('previous_week') or '—'})",
        str(edition.get("previous_week") or ""), "rankings.previous_week", str(raw_prev or ""),
        f"/categories/{cat_key}/rankings", raw_prev == edition.get("previous_week") and bool(raw_prev))
    raw_method = rank_body.get("methodology_version") or rank_meta.get("methodology_version")
    add("edition", "에디션", "edition-methodology", "방법론 버전",
        f"방법론 v{edition.get('methodology_version') or '—'}", str(edition.get("methodology_version") or ""),
        "rankings.methodology_version", str(raw_method or ""),
        f"/categories/{cat_key}/rankings", raw_method == edition.get("methodology_version") and bool(raw_method))
    if rank_meta.get("generated_at"):
        add("edition", "에디션", "edition-generated-at", "원문 생성 시각",
            f"측정 주차 {week_label} (에디션 {week_start})", week_start,
            "rankings.meta.generated_at", str(rank_meta.get("generated_at")),
            f"/categories/{cat_key}/rankings", True, "서버가 GenRank API v2에서 받은 응답 생성 시각")
    raw_q_week = q_body.get("week_start") or q_meta.get("week_start")
    if raw_q_week or q_body:
        q_label = focus.get("week_label") or week_label
        add("edition", "에디션", "edition-question-week", "핵심 질문 응답 측정 주차",
            f"질문 측정 주차 {q_label}", str(edition.get("week_start") or ""),
            "questions/results.week_start", str(raw_q_week or ""),
            f"/questions/{(focus.get('question') or {}).get('slug') or ''}/results", raw_q_week == week_start,
            "질문 원문 응답의 주차")

    # ---------------------------------------------------------------- score
    raw_rankings = [r for r in (rank_body.get("rankings") or []) if isinstance(r, dict)]
    radar_rankings = [r for r in (radar.get("rankings") or []) if isinstance(r, dict)]

    def _raw_rank_row(brand: dict) -> Optional[dict]:
        return _find_by_brand(raw_rankings, brand)

    def _score_check(brand: dict, cid: str, label: str) -> None:
        radar_row = _find_by_brand(radar_rankings, brand)
        raw_row = _raw_rank_row(brand)
        if not radar_row and not raw_row:
            return
        r_score = safe_float((radar_row or {}).get("score"))
        w_score = safe_float((raw_row or {}).get("score"))
        r_rank = (radar_row or {}).get("rank")
        w_rank = (raw_row or {}).get("rank")
        match = (r_rank == w_rank) and r_score is not None and w_score is not None and abs(r_score - w_score) < 0.05
        add("score", "점수", cid, label,
            f"{r_rank}위 {brand.get('name')} {_num1(r_score)}점", f"{r_rank} / {r_score}",
            f"rankings[rank={w_rank}].score = {w_score} · rank = {w_rank}",
            f"name={((raw_row or {}).get('name'))} · score={w_score} · rank={w_rank}",
            f"/categories/{cat_key}/rankings", match,
            "화면은 score를 소수 1자리로 반올림해 표시")

    if radar_rankings:
        _score_check({"id": radar_rankings[0].get("id"), "name": radar_rankings[0].get("name")}, "score-top1", "카테고리 1위 점수")
    catalog = _brand_catalog(radar)
    brand = None
    rival = None
    try:
        brand = _resolve_brand_in(catalog, brand_ref) if (brand_ref or "").strip() else resolve_playbook_brand(radar, None)
        if brand:
            _score_check(brand, "score-my-brand", f"내 브랜드({brand.get('name')}) 점수")
        if (rival_ref or "").strip():
            rival = _resolve_brand_in(catalog, rival_ref)
            if rival:
                _score_check(rival, "score-rival", f"경쟁 브랜드({rival.get('name')}) 점수")
    except Exception:  # noqa: BLE001
        brand = brand or resolve_playbook_brand(radar, None)

    # ---------------------------------------------------------------- mention_rate
    raw_matrix_rows = [r for r in (matrix_body.get("rows") or []) if isinstance(r, dict)]
    raw_matrix_surfaces = [s for s in (matrix_body.get("surfaces") or []) if isinstance(s, dict)]
    radar_rows = mentions.get("rows") or []

    def _mention_checks(target: dict, prefix: str, title: str) -> None:
        raw_row = _find_by_brand(raw_matrix_rows, target)
        radar_row = _find_by_brand(radar_rows, target)
        if radar_row is None and raw_row is None:
            return
        raw_cells = {c.get("model_id"): c for c in ((raw_row or {}).get("cells") or []) if isinstance(c, dict)}
        radar_cells = {c.get("model_id"): c for c in ((radar_row or {}).get("cells") or []) if isinstance(c, dict)}
        for s in raw_matrix_surfaces:
            mid = s.get("model_id")
            rc = raw_cells.get(mid) or {}
            dc = radar_cells.get(mid) or {}
            mentions_n = safe_float(rc.get("mentions"), 0.0) or 0.0
            trials_n = safe_float(rc.get("trials"), 0.0) or 0.0
            raw_rate = round(mentions_n / trials_n, 4) if trials_n > 0 else None
            radar_rate = dc.get("rate")
            screen_pct = _pct(radar_rate, 1)
            raw_pct = _pct(raw_rate, 1)
            match = raw_rate is not None and radar_rate is not None and abs(raw_rate - radar_rate) < 0.0001 and screen_pct == raw_pct
            add("mention_rate", "언급률", f"{prefix}-{_safe_id(mid)}", f"{title} · {s.get('name')}",
                f"언급률 {screen_pct}", f"{radar_rate}", f"matrix.rows[{title}].cells[{s.get('name')}].mentions/trials = {mentions_n:.0f}/{trials_n:.0f}",
                f"{mentions_n:.0f} ÷ {trials_n:.0f} = {raw_rate} → {raw_pct}",
                f"/categories/{cat_key}/matrix", match, "언급률 = mentions ÷ trials")

    if brand:
        _mention_checks(brand, "rate-my", brand.get("name") or "")
    if rival:
        _mention_checks(rival, "rate-rival", rival.get("name") or "")

    # 가장 갈리는 브랜드(편차) — 원문 matrix에서 max-min 재계산
    mp = mentions.get("most_polarized")
    if mp and raw_matrix_rows and raw_matrix_surfaces:
        best_gap = None
        best_row = None
        for row in raw_matrix_rows:
            if row.get("rank") is None:
                continue
            cells = {c.get("model_id"): c for c in (row.get("cells") or []) if isinstance(c, dict)}
            rates = []
            for s in raw_matrix_surfaces:
                c = cells.get(s.get("model_id")) or {}
                t = safe_float(c.get("trials"), 0.0) or 0.0
                mm = safe_float(c.get("mentions"), 0.0) or 0.0
                if t > 0:
                    rates.append(mm / t)
            if not rates:
                continue
            gap = max(rates) - min(rates)
            if best_gap is None or gap > best_gap:
                best_gap, best_row = gap, row
        if best_row is not None:
            gap_round = round(best_gap, 4)
            add("mention_rate", "언급률", "rate-most-polarized", "AI별 언급률 편차 최대 브랜드",
                f"{mp.get('name')} · 편차 {round((safe_float(mp.get('gap')) or 0.0) * 100)}%p",
                f"{mp.get('name')} / gap={mp.get('gap')}",
                f"matrix.rows[name={best_row.get('name')}].cells[].mentions/trials → max rate − min rate",
                f"{best_row.get('name')} · {gap_round} → {round(gap_round * 100)}%p",
                f"/categories/{cat_key}/matrix",
                best_row.get("name") == mp.get("name") and abs(gap_round - (safe_float(mp.get("gap")) or 0.0)) < 0.0002,
                "원문 카운트에서 가장 큰 (최고 언급률 − 최저 언급률)을 재계산")

    # ---------------------------------------------------------------- lift
    raw_lift = _raw_lift_table(graph_body, cit_body)
    trace_brands = [b for b in (trace.get("brands") or []) if isinstance(b, dict)]
    top_lifts = [l for l in (trace.get("top_lifts") or []) if isinstance(l, dict)]

    def _lift_check(brand_name: str, domain: str, rad_lift: float, what: str, cid: str) -> None:
        tb = next((b for b in trace_brands if b.get("name") == brand_name), None)
        if not tb:
            return
        eid = tb.get("id")
        node = raw_lift["nodes"].get(eid)
        raw_entry = next((x for x in raw_lift["per_brand"].get(eid, []) if x["domain"] == domain), None)
        if raw_entry is None:
            return
        raw_lift_val = raw_entry.get("lift")
        match = raw_lift_val is not None and abs(raw_lift_val - rad_lift) < 0.011
        b_answers = safe_float(node.get("answers"), 0.0) if node else 0.0
        add("lift", "출처 쏠림(lift)", cid, what,
            f"{brand_name} × {domain} ×{rad_lift}", f"{rad_lift}",
            f"graph.sources.links[entity_id={brand_name}, domain={domain}].answers ÷ graph.nodes[answers] ÷ citations.domains[responses] ÷ citations.answers 합",
            f"답변 언급 {b_answers:.0f}개 중 인용 {raw_entry['answers']:.0f}회 → 브랜드 비중 {raw_entry['brand_share']} ÷ 카테고리 비중 {raw_entry['category_share']} = ×{raw_lift_val}",
            f"/categories/{cat_key}/graph + /categories/{cat_key}/citations", match,
            "lift = (브랜드 답변 인용 비중) ÷ (카테고리 전체 답변 인용 비중), 원문 카운트로 재계산")
        if match:
            add("lift", "출처 쏠림(lift)", f"{cid}-share", what + " — 인용 카운트",
                f"인용 {int(raw_entry['answers'])}회 · 브랜드 답변 {int(b_answers)}개", f"{rad_lift}",
                f"graph.sources.links answers = {raw_entry['answers']:.0f} · graph.nodes[name={brand_name}].answers = {b_answers:.0f}",
                f"brand_share {raw_entry['brand_share']} · category_share {raw_entry['category_share']}",
                f"/categories/{cat_key}/graph + /categories/{cat_key}/citations", True)

    if top_lifts:
        l0 = top_lifts[0]
        _lift_check(l0.get("brand"), l0.get("domain"), safe_float(l0.get("lift")) or 0.0, "평균 대비 가장 쏠린 브랜드–출처", "lift-top")
    if brand:
        tb = next((b for b in trace_brands if str(b.get("id")) == str(brand.get("id")) or b.get("name") == brand.get("name")), None)
        src = next((s for s in ((tb or {}).get("sources") or []) if isinstance(s, dict) and s.get("lift") is not None), None)
        if src:
            _lift_check(brand.get("name"), src.get("domain"), safe_float(src.get("lift")) or 0.0,
                        f"{brand.get('name')} 상위 lift 출처", "lift-my-brand")

    # ---------------------------------------------------------------- consensus (질문 원문)
    if answers:
        model_meta = {m.get("model_id"): m for m in (q_body.get("models") or []) if isinstance(m, dict)}
        ok_answers = [a for a in answers if (a.get("status") or "ok") == "ok"]
        add("consensus", "AI 합의", "consensus-answered", "응답한 AI 수",
            f"AI {consensus.get('model_count') or len(model_meta)}곳 중 {consensus.get('answered_models')}곳 응답",
            str(consensus.get("answered_models")), "questions/results.responses[status=ok] 개수",
            f"{len(ok_answers)}개 응답", f"/questions/{((focus.get('question') or {}).get('slug'))}/results",
            len(ok_answers) == (consensus.get("answered_models") or 0), "status가 ok인 응답만 집계")
        # AI별 1순위 — 원문 response entities[0] vs 화면 합의 카드 top_pick
        cons_by_id = {m.get("model_id"): m for m in (consensus.get("models") or []) if isinstance(m, dict)}
        first_picks: dict[str, str] = {}
        weights: dict[str, float] = {}
        for a in ok_answers:
            mid = a.get("model_id")
            ents = sorted([e for e in (a.get("entities") or []) if isinstance(e, dict) and e.get("rank")],
                          key=lambda e: e.get("rank"))
            pick = ents[0].get("name") if ents else None
            if pick:
                first_picks[mid] = pick
            meta = model_meta.get(mid) or {}
            w = safe_float(meta.get("weight"), 0.0) or 0.0
            if w <= 0:
                w = safe_float((cons_by_id.get(mid) or {}).get("weight"), 0.0) or 0.0
            weights[mid] = w
        for mid, pick in first_picks.items():
            cm = cons_by_id.get(mid) or {}
            radar_pick = (cm.get("top_pick") or {}).get("name")
            model_name = (model_meta.get(mid) or {}).get("name") or cm.get("name") or mid
            add("consensus", "AI 합의", f"consensus-pick-{_safe_id(mid)}", f"1순위 · {model_name}",
                f"1순위 {radar_pick or '없음'}", str(radar_pick or ""),
                f"questions/results.responses[model_id={mid}].entities[rank=1].name",
                str(pick), f"/questions/{((focus.get('question') or {}).get('slug'))}/results",
                radar_pick == pick, "각 AI 원문 응답의 1순위 엔터티")
        # 가중 합의 재계산 — 원문 1순위 + 모델 가중치
        if consensus.get("consensus_pick"):
            tally: dict[str, float] = {}
            for mid, pick in first_picks.items():
                tally[pick] = tally.get(pick, 0.0) + weights.get(mid, 0.0)
            top_pick = max(tally.items(), key=lambda kv: kv[1])[0] if tally else None
            total_w = sum(weights.get(mid, 0.0) for mid in first_picks) or 1.0
            raw_share = round(tally.get(top_pick, 0.0) / total_w, 4) if top_pick else None
            rad_share = safe_float(consensus.get("agree_weight_share")) or 0.0
            agree_count = sum(1 for pick in first_picks.values() if pick == top_pick)
            add("consensus", "AI 합의", "consensus-weight-share", "가중 합의(재계산)",
                f"{consensus.get('verdict')} · 가중 합의 {_pct(rad_share)} (1순위 합의 {consensus.get('consensus_pick', {}).get('name') if isinstance(consensus.get('consensus_pick'), dict) else consensus.get('consensus_pick')})",
                f"{rad_share}", "questions/results.models[].weight × responses[].entities[rank=1] 합산",
                f"{top_pick} · {_pct(raw_share)} ({agree_count}곳, 가중치 합 {round(total_w, 2)})",
                f"/questions/{((focus.get('question') or {}).get('slug'))}/results",
                raw_share is not None and abs(raw_share - rad_share) < 0.0002 and top_pick == ((consensus.get("consensus_pick") or {}).get("name") if isinstance(consensus.get("consensus_pick"), dict) else consensus.get("consensus_pick")),
                "원문 응답 1순위와 모델 가중치로 가중 합의를 다시 계산해 화면 배지와 대조")

    counts: dict[str, dict] = {}
    for c in checks:
        g = counts.setdefault(c["group"], {"total": 0, "matched": 0, "label": c["group_label"]})
        g["total"] += 1
        g["matched"] += 1 if c["match"] else 0
    total = len(checks)
    matched = sum(1 for c in checks if c["match"])
    return {
        "ok": True,
        "mode": radar.get("mode"), "demo": radar.get("demo"), "attribution": attribution,
        "category": {"key": cat_key, "name_ko": category.get("name_ko") or cat_key},
        "edition": edition,
        "brand": {"id": brand.get("id"), "name": brand.get("name")} if brand else None,
        "rival": {"id": rival.get("id"), "name": rival.get("name")} if rival else None,
        "raw_meta": {"api_version": api_version, "generated_at": rank_meta.get("generated_at"),
                     "week_start": raw_week_start, "question_week_start": raw_q_week,
                     "matrix_window": matrix_body.get("window") or graph_body.get("window")},
        "checks": checks,
        "summary": {"total": total, "matched": matched, "failed": total - matched,
                    "all_match": total > 0 and matched == total, "groups": counts},
    }
