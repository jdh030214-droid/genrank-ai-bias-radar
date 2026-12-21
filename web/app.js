/* GenRank 경쟁사 AI 공략 워크벤치 (Weekly Rival Action Workbench) — 프론트엔드 (해시 라우팅, 외부 라이브러리 없음) */
(function () {
  "use strict";

  var RC = window.RadarCharts;
  var esc = RC.esc;
  var view = document.getElementById("view");
  var toastEl = document.getElementById("toast");
  var state = { status: null, home: null, categoryData: null, categoryKey: null, sim: null, loadVersus: null };
  var requestSeq = 0;
  var verifyState = { seq: 0, lastFocused: null };

  var VERDICT_CLASS = { unanimous: "verdict-unanimous", strong: "verdict-strong", lean: "verdict-lean", split: "verdict-split", none: "verdict-none" };

  /* ------------------------------------------------------------ utilities */
  function num(v, digits) {
    if (v === null || v === undefined || v === "" || isNaN(Number(v))) return "—";
    var n = Number(v);
    return n.toLocaleString("ko-KR", { maximumFractionDigits: digits === undefined ? 1 : digits });
  }
  function pct(v, digits) {
    if (v === null || v === undefined || isNaN(Number(v))) return "—";
    return (Number(v) * 100).toFixed(digits === undefined ? 0 : digits) + "%";
  }
  function safeId(id) { return encodeURIComponent(String(id == null ? "" : id)); }
  function brandLink(id, name) {
    if (!id) return esc(name || "");
    return '<a href="#/brand/' + safeId(id) + '">' + esc(name || id) + "</a>";
  }
  function catLink(key, name) {
    return '<a href="#/category/' + safeId(key) + '">' + esc(name || key) + "</a>";
  }
  function deltaBadge(v, suffix) {
    if (v === null || v === undefined || isNaN(Number(v))) return '<span class="badge badge-flat">신규</span>';
    var n = Number(v);
    if (n > 0) return '<span class="badge badge-up">▲' + n + (suffix || "") + "</span>";
    if (n < 0) return '<span class="badge badge-down">▼' + Math.abs(n) + (suffix || "") + "</span>";
    return '<span class="badge badge-flat">유지</span>';
  }
  function rankCell(rank) {
    if (rank === null || rank === undefined) return '<span class="rank-none">—</span>';
    var cls = rank === 1 ? "rank-1" : rank === 2 ? "rank-2" : rank === 3 ? "rank-3" : "rank-other";
    return '<span class="rank-cell ' + cls + '">' + esc(rank) + "</span>";
  }
  function shortModel(name) {
    var map = { "네이버 AI 브리핑": "AI 브리핑", "구글 AI 개요": "구글 개요", "네이버 AI탭": "AI탭" };
    return map[name] || name || "";
  }
  function toast(message) {
    if (!toastEl) return;
    toastEl.textContent = message;
    toastEl.classList.add("show");
    window.clearTimeout(toast._t);
    toast._t = window.setTimeout(function () { toastEl.classList.remove("show"); }, 2200);
  }

  function fetchJSON(url, timeoutMs) {
    var controller = new AbortController();
    var timer = window.setTimeout(function () { controller.abort(); }, timeoutMs || 30000);
    return fetch(url, { headers: { "Accept": "application/json" }, signal: controller.signal })
      .then(function (resp) {
        return resp.text().then(function (text) {
          var body = null;
          try { body = text ? JSON.parse(text) : null; } catch (e) { body = null; }
          if (!resp.ok) {
            var err = new Error((body && body.error && body.error.message) || "요청을 처리하지 못했습니다.");
            err.status = resp.status;
            err.code = (body && body.error && body.error.code) || "HTTP_" + resp.status;
            throw err;
          }
          return body;
        });
      })
      .catch(function (err) {
        if (err && err.name === "AbortError") {
          var e2 = new Error("응답이 느립니다. 네트워크가 느리거나 GenRank.com 지수가 지연되고 있을 수 있습니다.");
          e2.code = "TIMEOUT";
          throw e2;
        }
        throw err;
      })
      .finally(function () { window.clearTimeout(timer); });
  }

  function updateHeader(week, status) {
    var weekPill = document.getElementById("week-pill");
    var modePill = document.getElementById("mode-pill");
    if (weekPill && week && week.week_start) {
      weekPill.hidden = false;
      weekPill.textContent = "측정 주차 " + (week.week_label || "") + " · " + week.week_start + " 에디션";
    }
    if (modePill && status) {
      modePill.hidden = false;
      if (status.mode === "live") {
        modePill.textContent = "실데이터 · API v2";
        modePill.classList.add("live");
      } else {
        modePill.textContent = "데모 모드 · 2026-51 공개 데이터";
        modePill.classList.remove("live");
      }
    }
  }

  function updateWeekFromEdition(edition) {
    if (!edition || !edition.week_start) return;
    updateHeader({ week_start: edition.week_start, week_label: edition.week_label }, state.status);
  }

  function ensureStatus() {
    // 홈을 거치지 않고 카테고리·브랜드 주소로 바로 들어와도 모드 표시(실데이터/데모)가 채워지도록
    if (state.status) return Promise.resolve(state.status);
    return fetchJSON("/api/status").then(function (status) { state.status = status; return status; })
      .catch(function () { return null; });
  }

  function loadingPage(title, sub) {
    return '<div class="page-head"><div class="crumbs"><a href="#/">← 홈</a></div>' +
      '<h1 class="page-title">' + esc(title) + '</h1>' +
      '<div class="loading-note"><span class="spinner" aria-hidden="true"></span>' + esc(sub || "GenRank.com 데이터를 불러오는 중입니다…") + "</div>" +
      '<div class="stack mt-16"><div class="skeleton" style="min-height:120px"></div><div class="skeleton" style="min-height:220px"></div><div class="skeleton" style="min-height:160px"></div></div></div>';
  }

  function renderError(container, message, retry) {
    if (!container) return;
    container.innerHTML = '<div class="card error-panel" role="alert">' +
      '<h2>데이터를 불러오지 못했습니다</h2>' +
      "<p>" + esc(message || "잠시 뒤 다시 시도해 주세요.") + "</p>" +
      '<button type="button" class="btn" id="retry-btn">다시 시도</button>' +
      '<p class="hint">문제가 계속되면 서버 상태(<a href="/api/status" target="_blank" rel="noopener">/api/status</a>)를 확인해 주세요.</p></div>';
    var btn = container.querySelector("#retry-btn");
    if (btn && retry) btn.addEventListener("click", retry);
  }

  function partialAlerts(partial) {
    if (!partial || !partial.length) return "";
    var items = partial.map(function (p) { return "<li>" + esc(p.message || p.section) + "</li>"; }).join("");
    return '<div class="alert alert-amber" role="status"><div><strong>일부 데이터를 불러오지 못했습니다.</strong> ' +
      "나머지 분석은 그대로 볼 수 있습니다.<ul>" + items + "</ul></div></div>";
  }

  /* --------------------------------------------------------------- router */
  function parseHash() {
    var hash = location.hash.replace(/^#/, "") || "/";
    var segs = hash.split("?");
    var path = segs[0];
    var params = {};
    if (segs[1]) {
      segs[1].split("&").forEach(function (kv) {
        if (!kv) return;
        var idx = kv.indexOf("=");
        var k = idx >= 0 ? kv.slice(0, idx) : kv;
        var v = idx >= 0 ? kv.slice(idx + 1) : "";
        try { params[decodeURIComponent(k.replace(/\+/g, " "))] = decodeURIComponent(v.replace(/\+/g, " ")); } catch (e) { params[k] = v; }
      });
    }
    var parts = path.split("/").filter(Boolean).map(function (p) { try { return decodeURIComponent(p); } catch (e) { return p; } });
    return { parts: parts, params: params };
  }

  function route() {
    var seq = ++requestSeq;
    var parsed = parseHash();
    window.scrollTo({ top: 0, behavior: "instant" in window ? "instant" : "auto" });
    if (parsed.parts[0] === "category" && parsed.parts[1]) {
      return renderCategory(parsed.parts[1], seq, parsed.params);
    }
    if (parsed.parts[0] === "brand" && parsed.parts.length > 1) {
      return renderBrand(parsed.parts.slice(1).join("/"), seq);
    }
    return renderHome(seq);
  }

  /* ----------------------------------------------------------------- home */
  function renderHome(seq) {
    document.title = "GenRank 경쟁사 AI 공략 워크벤치 — Weekly Rival Action Workbench";
    view.innerHTML = '<div class="loading-note"><span class="spinner" aria-hidden="true"></span>GenRank.com 데이터를 불러오는 중입니다…</div>' +
      '<div class="stack"><div class="skeleton" style="min-height:240px"></div><div class="skeleton" style="min-height:160px"></div></div>';
    var statusPromise = state.status ? Promise.resolve(state.status) : fetchJSON("/api/status");
    return Promise.all([fetchJSON("/api/home"), statusPromise]).then(function (res) {
      if (seq !== requestSeq) return;
      var home = res[0], status = res[1];
      state.home = home; state.status = status;
      updateHeader(home.week, status);
      renderHomeView(home);
    }).catch(function (err) {
      if (seq !== requestSeq) return;
      renderError(view, err.message, function () { renderHome(++requestSeq); });
    });
  }

  function renderHomeView(home) {
    var samples = home.samples || { categories: [], brands: [] };
    var size = home.size || {};
    var panel = home.panel || [];
    var catList = samples.categories || [];
    var cat0 = catList[0] || { key: "places-cafes", name_ko: "카페 및 베이커리" };
    var hw = home.week || {};
    var hero = '<section class="hero workbench-hero" id="workbench-hero">' +
      '<div class="hero-eyebrow">Weekly Rival Action Workbench · GenRank.com API v2 · 측정 주차 ' + esc(hw.week_label || "—") + ' (' + esc(hw.week_start || "") + ' 에디션)</div>' +
      '<div class="hero-badges">' +
      '<span class="hero-badge hero-badge-persona">🎯 카페·외식 브랜드 마케터를 위한</span>' +
      '<span class="hero-badge hero-badge-weekly">🗓 매주 월요일 새 에디션마다 이번 주 공략 처방·체크리스트 자동 갱신</span>' +
      '<span class="hero-badge hero-badge-when">⏱ 여는 순간: 새 메뉴·캠페인 방향을 정하기 전, 월요일 오전 주간 마케팅 회의에서 5분</span>' +
      '</div>' +
      "<h1>경쟁사보다 AI 추천에서 밀린 이유를,<br>이번 주 실행 체크리스트로 바꿉니다.</h1>" +
      '<p class="hero-lead">카페·외식 브랜드 마케터를 위해 <strong>경쟁사 대비 AI 추천 격차를 1:1로 분석</strong>하고, 이번 주 바로 실행할 <strong>5단계 공략 체크리스트</strong>와 <strong>AI별 타깃 FAQ·비교 문구</strong>, 팀 공유용 <strong>마크다운 브리프</strong>를 만들어 주는 주간 AI 추천 공략 워크벤치입니다. <strong>여는 순간</strong>은 새 메뉴·캠페인 방향을 정하기 전, 월요일 오전 주간 마케팅 회의에서 5분입니다.</p>' +
      '<div class="hero-cta">' +
      '<button type="button" class="btn btn-light" id="hero-sim-cta" data-target="workbench">⚔ 지금 내 브랜드 vs 경쟁사 1:1 공략 시작</button>' +
      '<a class="btn hero-btn-ghost" href="#/category/' + safeId(cat0.key) + '">📊 ' + esc(cat0.name_ko) + ' 전체 레이더·근거 데이터</a>' +
      '</div>' +
      '</section>';

    var workbench = '<section class="section card workbench" id="workbench" aria-label="GenRank 경쟁사 AI 공략 워크벤치">' +
      '<div class="section-head"><span class="section-num sim-num">1:1</span><h2 class="section-title">GenRank 경쟁사 AI 공략 워크벤치 — 선택 → 처방 → 실행</h2><span class="badge badge-teal">첫 화면 핵심 워크플로우</span></div>' +
      '<p class="section-desc" style="margin-left:0">순위표가 아니라 <strong>실행 워크벤치</strong>입니다. <strong>① 내 브랜드 vs 경쟁사</strong>를 고르면 <strong>② 이번 주 공략 처방 &amp; AI별 타깃 FAQ·비교 문구</strong>가 즉시 생성되고, <strong>③ 5단계 실행 체크리스트(완료율·진행 바)</strong>와 <strong>팀 공유용 마크다운 브리프</strong>를 복사·저장할 수 있습니다.</p>' +
      '<div class="wb-controls" id="wb-controls">' +
      '<div class="wb-control"><label class="control-label" for="wb-category">카테고리</label><select class="select" id="wb-category" aria-label="카테고리 선택"></select></div>' +
      '<div class="wb-control"><label class="control-label" for="wb-brand">① 내 브랜드</label><select class="select" id="wb-brand" aria-label="내 브랜드 선택"></select></div>' +
      '<button type="button" class="btn btn-sm btn-ghost wb-swap" id="wb-swap" aria-label="내 브랜드와 경쟁사 자리 바꾸기">⇄ 자리 바꾸기</button>' +
      '<div class="wb-control"><label class="control-label" for="wb-rival">① 목표 경쟁사</label><select class="select" id="wb-rival" aria-label="목표 경쟁사 선택"></select></div>' +
      '<span class="hint" id="wb-status" role="status"></span></div>' +
      '<div class="wb-quick" id="wb-quick"></div>' +
      '<div id="wb-body"><div class="loading-note"><span class="spinner" aria-hidden="true"></span>이번 주 1:1 공략 처방을 계산하는 중입니다…</div></div>' +
      '</section>';

    var statCards = '<div class="grid-4 mt-16">' +
      '<div class="stat"><span class="stat-label">측정 주차</span><span class="stat-value">' + esc((home.week && home.week.week_label) || "—") +
      '</span><p class="stat-text">' + esc((home.week && home.week.week_start) || "") + " 에디션 · " + esc((home.week && home.week.run_status) === "completed" ? "측정 완료" : (home.week && home.week.run_status) || "") + "</p></div>" +
      '<div class="stat"><span class="stat-label">측정 AI 서비스</span><span class="stat-value">' + num(size.models) + "곳</span>" +
      '<p class="stat-text">' + panel.slice(0, 3).map(function (m) { return esc(m.name) + " " + Math.round((m.weight || 0) * 100) + "%"; }).join(" · ") + " 등</p></div>" +
      '<div class="stat"><span class="stat-label">카테고리</span><span class="stat-value">' + (size.categories_total ? num(size.categories_total) + "개" : "—") +
      '</span><p class="stat-text">' + (home.demo && size.categories_in_demo ? "GenRank 공개 지수 · 데모는 " + num(size.categories_in_demo) + "개 카테고리 체험" : "GenRank.com 한국어 지수 기준") + "</p></div>" +
      '<div class="stat"><span class="stat-label">매주 던지는 질문</span><span class="stat-value">' + (size.questions_total ? num(size.questions_total) + "개" : "질문별 진단") +
      '</span><p class="stat-text">' + (home.demo ? "공개 자료 기반 데모 수치" : "API로 카테고리별 질문을 진단합니다") + "</p></div>" +
      "</div>";

    var sampleCards = '<section class="section mt-16"><div class="section-head"><h2 class="section-title">카테고리별 AI 추천 순위 스냅샷</h2></div>' +
      '<p class="section-desc">' + (home.demo ? "2026-51주 GenRank.com 공개 데이터로" : esc(((home.week && home.week.week_label) || "최신") + "주 실시간 GenRank.com API v2 데이터로")) + " AI 6곳의 답변 차이와 인용 출처를 먼저 열어 볼 수 있습니다.</p>" +
      '<div class="sample-cards">' +
      (samples.categories || []).map(function (c) {
        var leaders = (c.leaders || []).map(function (l, i) {
          return '<div class="top3-row"><span class="top3-rank">' + (i + 1) + '</span><span class="top3-name">' + esc(l.name) +
            '</span><span class="top3-score">' + (l.score !== null && l.score !== undefined ? num(l.score) + "점" : "") + "</span></div>";
        }).join("");
        return '<article class="card sample-card"><div class="card-head"><div><h3 class="card-title">' + esc(c.name_ko) + "</h3>" +
          '<p class="card-sub">브랜드 ' + num(c.brands) + "개 · 질문 " + num(c.questions) + "개" +
          (c.regional_questions ? " · 지역 질문 " + num(c.regional_questions) + "개" : "") + "</p></div>" +
          '<span class="badge badge-accent">GenRank 순위</span></div>' +
          '<div class="sample-top3">' + (leaders || '<div class="muted small">상위 브랜드 정보가 없습니다.</div>') + "</div>" +
          '<a class="btn btn-sm" href="#/category/' + safeId(c.key) + '">AI 합의·출처 레이더 열기 →</a></article>';
      }).join("") +
      "</div></section>";

    var howCards = '<section class="section mt-16"><div class="section-head"><h2 class="section-title">워크벤치가 쓰는 5종 진단 데이터</h2></div>' +
      '<div class="steps mt-12">' +
      (home.how || []).map(function (h) {
        return '<div class="step"><div class="step-num">' + esc(h.step) + '</div><h3 class="step-title">' + esc(h.title) + '</h3><p class="step-text">' + esc(h.text) + "</p></div>";
      }).join("") +
      "</div></section>";

    var note = '<div class="alert alert-info mt-16"><div><strong>읽는 법:</strong> GenRank.com 순위는 품질·판매 순위가 아니라 AI 서비스 6곳이 같은 질문에 답하며 브랜드를 <strong>언급한 결과</strong>입니다. ' +
      "합의도·편향·모멘텀·출처 쏠림(lift)·1:1 격차·우선순위 처방은 GenRank.com이 공개한 카운트로 이 서비스가 자체 계산한 값이며 계산식은 각 섹션에 적어 두었습니다. " +
      "데이터 출처: <strong>GenRank.com</strong></div></div>";

    var hlHtml = renderHomeHighlights(home);

    // v4: 순위표·진단은 접이식 '근거 데이터' 안으로 내리고, 첫 화면은 1:1 공략 워크플로우가 주인공이다.
    var evidence = '<details class="evidence-details" id="evidence-details">' +
      '<summary>근거 데이터·API 원문 대조 보기 <span class="evidence-summary-sub">측정 주차·이번 주 순위 변화·AI 합의·카테고리 스냅샷·API v2 대조 검증</span></summary>' +
      '<div class="evidence-body">' +
      statCards + hlHtml +
      '<div class="pb-report-bar mt-12"><div><strong>API v2 실데이터 대조 검증</strong><span class="hint"> 화면 수치와 GenRank API v2 원문 필드(edition · score · mention_rate · lift · consensus)를 지금 화면에서 바로 대조합니다.</span></div>' +
      '<button type="button" class="btn btn-sm" id="home-verify-btn">🔍 대조 검증 패널 열기</button></div>' +
      '<form class="search-form mt-12" id="search-form" role="search">' +
      '<label class="skip-link" for="search-input">브랜드 또는 카테고리 검색</label>' +
      '<input class="search-input" id="search-input" name="q" type="search" autocomplete="off" placeholder="브랜드 또는 카테고리 검색 (예: 맘스터치, 컴포즈커피, 카페)" aria-label="브랜드 또는 카테고리 검색">' +
      '<button class="btn btn-sm" type="submit">검색</button>' +
      '</form>' +
      '<div id="search-results" class="search-results"></div>' +
      sampleCards + howCards + note +
      '</div></details>';

    view.innerHTML = hero + workbench + evidence;
    updateHeroMode(home);
    initHomeWorkbench(home);

    var heroCta = document.getElementById("hero-sim-cta");
    if (heroCta) heroCta.addEventListener("click", function () {
      var wb = document.getElementById("workbench");
      if (wb && wb.scrollIntoView) wb.scrollIntoView({ behavior: "smooth", block: "start" });
    });
    var heroVerify = document.getElementById("hero-verify-btn");
    if (heroVerify) heroVerify.addEventListener("click", function () { openVerifyModal({ categoryKey: state.sim && state.sim.category ? state.sim.category.key : cat0.key }); });
    var homeVerify = document.getElementById("home-verify-btn");
    if (homeVerify) homeVerify.addEventListener("click", function () {
      var cur = state.homeWorkbench || {};
      openVerifyModal({ categoryKey: (cur.category && cur.category.key) || cat0.key, brand: (cur.brand && cur.brand.name) || "", rival: (cur.rival && cur.rival.name) || "" });
    });

    var form = document.getElementById("search-form");
    if (form) {
      form.addEventListener("submit", function (ev) {
        ev.preventDefault();
        var input = document.getElementById("search-input");
        doSearch(input ? input.value : "");
      });
    }
  }

  /* ------------------------------------------------- v4: 홈 경쟁사 AI 공략 워크벤치 */
  var WB_QUICK_PAIRS = [
    { key: "places-cafes", a: "이디야", b: "컴포즈커피", desc: "카페 8위 도전자 vs 1위" },
    { key: "services-restaurant-brands", a: "버거킹", b: "맘스터치", desc: "외식 3위 vs 1위 — 1순위 탈환" },
    { key: "places-cafes", a: "더벤티", b: "컴포즈커피", desc: "저가 커피 — 커뮤니티 출처 공략" },
    { key: "services-restaurant-brands", a: "교촌치킨", b: "BBQ", desc: "치킨 1순위 경합" }
  ];

  function wbDefaultPair(key) {
    if (key === "places-cafes") return { brand: "이디야", rival: "컴포즈커피" };
    if (key === "services-restaurant-brands") return { brand: "버거킹", rival: "맘스터치" };
    return { brand: null, rival: null };
  }

  function fillBrandSelect(sel, brands, selectedId) {
    if (!sel) return;
    sel.innerHTML = (brands || []).map(function (b) {
      var selAttr = String(b.id) === String(selectedId) ? " selected" : "";
      return '<option value="' + esc(b.id) + '"' + selAttr + ">" + esc(b.name) + (b.rank ? " (" + b.rank + "위)" : "") + "</option>";
    }).join("");
  }

  function initHomeWorkbench(home) {
    var cats = (home.samples && home.samples.categories) || [];
    if (!cats.length) cats = [{ key: "places-cafes", name_ko: "카페 및 베이커리" }, { key: "services-restaurant-brands", name_ko: "외식 프랜차이즈" }];
    var selCat = document.getElementById("wb-category");
    var selBrand = document.getElementById("wb-brand");
    var selRival = document.getElementById("wb-rival");
    var statusEl = document.getElementById("wb-status");
    var bodyEl = document.getElementById("wb-body");
    if (!selCat || !selBrand || !selRival || !bodyEl) return;
    selCat.innerHTML = cats.map(function (c) { return '<option value="' + esc(c.key) + '">' + esc(c.name_ko) + "</option>"; }).join("");

    var quick = document.getElementById("wb-quick");
    if (quick) {
      quick.innerHTML = '<span class="label">빠른 시작 — 브랜드 쌍</span>' + WB_QUICK_PAIRS.map(function (m, i) {
        return '<button type="button" class="chip wb-quick-btn" data-idx="' + i + '" title="' + esc(m.desc) + '">⚔ ' + esc(m.a) + " vs " + esc(m.b) + "</button>";
      }).join("");
      Array.prototype.slice.call(quick.querySelectorAll(".wb-quick-btn")).forEach(function (btn) {
        btn.addEventListener("click", function () {
          var m = WB_QUICK_PAIRS[Number(btn.getAttribute("data-idx"))];
          selCat.value = m.key;
          loadWorkbench(m.key, m.a, m.b, true);
        });
      });
    }

    var loadWorkbench = function (catKey, brandRef, rivalRef, announce) {
      if (statusEl) statusEl.textContent = "1:1 격차와 이번 주 처방을 계산하는 중입니다…";
      var url = "/api/categories/" + encodeURIComponent(catKey) + "/versus";
      var qs = [];
      if (brandRef) qs.push("brand=" + encodeURIComponent(brandRef));
      if (rivalRef) qs.push("rival=" + encodeURIComponent(rivalRef));
      if (qs.length) url += "?" + qs.join("&");
      return fetchJSON(url, 45000).then(function (v) {
        if (statusEl) statusEl.textContent = "";
        if (!v || v.available === false) {
          bodyEl.innerHTML = '<div class="empty-note">' + esc((v && v.note) || "이 브랜드 쌍의 공략 처방을 만들 수 없습니다.") + "</div>";
          return;
        }
        var prev = state.homeWorkbench;
        if (String(catKey) !== String(selCat.value)) return;
        state.sim = v;
        state.homeWorkbench = v;
        fillBrandSelect(selBrand, v.brands || [], v.brand && v.brand.id);
        fillBrandSelect(selRival, v.brands || [], v.rival && v.rival.id);
        if (!(announce && prev && prev.brand && prev.brand.id === v.brand.id && prev.rival && prev.rival.id === v.rival.id)) {
          bodyEl.innerHTML = renderWorkbenchBody(v);
          bindWorkbenchBodyEvents(v);
        }
        if (announce) toast(v.brand.name + " vs " + v.rival.name + " 공략 처방을 갱신했습니다");
      }).catch(function (err) {
        if (statusEl) statusEl.textContent = "";
        bodyEl.innerHTML = '<div class="alert alert-red" role="alert"><div>' + esc(err.message || "공략 처방을 불러오지 못했습니다.") +
          ' <button type="button" class="btn btn-sm" id="wb-retry">다시 시도</button></div></div>';
        var rb = document.getElementById("wb-retry");
        if (rb) rb.addEventListener("click", function () { loadWorkbench(selCat.value, selBrand.value, selRival.value, false); });
      });
    };
    state.loadHomeWorkbench = loadWorkbench;

    selCat.addEventListener("change", function () {
      var p = wbDefaultPair(selCat.value);
      loadWorkbench(selCat.value, p.brand, p.rival, true);
    });
    var onSelectChange = function () {
      if (selBrand.value && selBrand.value === selRival.value) {
        toast("내 브랜드와 경쟁사는 달라야 합니다");
        if (state.homeWorkbench && state.homeWorkbench.brand) selBrand.value = state.homeWorkbench.brand.id;
        if (state.homeWorkbench && state.homeWorkbench.rival) selRival.value = state.homeWorkbench.rival.id;
        return;
      }
      loadWorkbench(selCat.value, selBrand.value, selRival.value, true);
    };
    selBrand.addEventListener("change", onSelectChange);
    selRival.addEventListener("change", onSelectChange);
    var swap = document.getElementById("wb-swap");
    if (swap) swap.addEventListener("click", function () {
      var a = selBrand.value, b = selRival.value;
      if (!a || !b) return;
      loadWorkbench(selCat.value, b, a, true);
    });

    var firstCat = cats[0].key;
    var firstPair = wbDefaultPair(firstCat);
    selCat.value = firstCat;
    loadWorkbench(firstCat, firstPair.brand, firstPair.rival, false);
  }

  function priorityCardsHtml(v, prefix) {
    var b = v.brand || {}, r = v.rival || {};
    var pm = v.priority_model, pt = v.priority_type;
    var html = '<div class="sim-prio-grid mt-12">';
    if (pm) {
      var maxM = Math.max(pm.my_rate || 0, pm.rival_rate || 0, 0.01);
      html += '<div class="sim-prio" id="' + prefix + '-prio-model"><span class="sim-prio-label">우선 보강 AI 모델</span><strong class="sim-prio-value">' + esc(pm.name) + '</strong>' +
        '<span class="sim-prio-gap ' + esc(pm.status) + '">' + esc(b.name) + ' ' + pct(pm.my_rate, 1) + ' vs ' + esc(r.name) + ' ' + pct(pm.rival_rate, 1) + ' · ' + (pm.gap_pp >= 0 ? '+' : '') + esc(pm.gap_pp) + '%p (' + (pm.status === "behind" ? "뒤짐 → 보강" : (pm.status === "ahead" ? "앞섬 → 방어" : "동률")) + ')</span>' +
        '<div class="sim-bars">' + simBarRow(b.name, pm.my_rate, maxM, "") + simBarRow(r.name, pm.rival_rate, maxM, "rival") + '</div>' +
        (pm.channels && pm.channels.length ? '<div class="type-bars">' + pm.channels.map(function (c) { return '<span class="type-chip">' + esc(c) + '</span>'; }).join("") + '</div>' : '') +
        '<p class="hint">' + esc(pm.name) + ' 가중치 ' + esc(pm.weight) + '% · 핵심 질문 인용 출처를 우선 공략 채널로 제안합니다.</p></div>';
    }
    if (pt) {
      var maxT = Math.max(pt.my_share || 0, pt.rival_share || 0, pt.category_share || 0, 0.01);
      html += '<div class="sim-prio" id="' + prefix + '-prio-type"><span class="sim-prio-label">우선 보강 인용 출처 유형</span><strong class="sim-prio-value">' + esc(pt.label) + '</strong>' +
        '<span class="sim-prio-gap ' + esc(pt.status === "behind" ? "behind" : (pt.gap_pp > 0 ? "ahead" : "")) + '">' + esc(b.name) + ' ' + pct(pt.my_share, 1) + ' vs ' + esc(r.name) + ' ' + pct(pt.rival_share, 1) + ' · 카테고리 평균 ' + pct(pt.category_share, 1) + ' (' + (pt.gap_pp >= 0 ? '+' : '') + esc(pt.gap_pp) + '%p)</span>' +
        '<div class="sim-bars">' + simBarRow(b.name, pt.my_share, maxT, "") + simBarRow(r.name, pt.rival_share, maxT, "rival") + simBarRow("카테고리", pt.category_share, maxT, "") + '</div>' +
        (pt.channels && pt.channels.length ? '<div class="type-bars">' + pt.channels.map(function (c) { return '<span class="type-chip">' + esc(c) + '</span>'; }).join("") + '</div>' : '') +
        '<p class="hint">부족분 = 경쟁 브랜드 대비 + 0.5×카테고리 평균 대비 부족분이 가장 큰 유형입니다.</p></div>';
    }
    html += '</div>';
    return html;
  }

  function gapTablesHtml(v) {
    var b = v.brand || {}, r = v.rival || {}, pm = v.priority_model, pt = v.priority_type;
    var html = '<h3 class="card-title mt-16" style="font-size:15px">AI 모델별 언급률 격차 — 어느 모델부터 보강하나</h3>' +
      '<p class="card-sub">최근 4주 모델별 답변에서 브랜드가 언급된 비율입니다. 격차 = 내 브랜드 − 경쟁 브랜드(%p). 음수(뒤짐)가 큰 모델부터 처방에 배치했습니다.</p>' +
      '<div class="table-wrap mt-8"><table class="data"><thead><tr><th>AI 모델</th><th class="num">가중치</th><th class="num">' + esc(b.name) + '</th><th class="num">' + esc(r.name) + '</th><th class="num">격차</th><th>판정</th></tr></thead><tbody>' +
      (v.model_gaps || []).map(function (g) {
        var focus = pm && g.model_id === pm.model_id;
        var mark = g.status === "behind" ? '<span class="badge badge-down">보강</span>' : (g.status === "ahead" ? '<span class="badge badge-up">앞섬</span>' : '<span class="badge badge-flat">동률</span>');
        return '<tr class="' + (focus ? "is-focus" : "") + '"><td class="name">' + esc(g.name) + (focus ? ' <span class="badge badge-accent">1순위</span>' : "") + '</td><td class="num">' + esc(g.weight) + '%</td>' +
          '<td class="num">' + pct(g.my_rate, 1) + ' <span class="muted small">(' + num(g.my_mentions, 0) + '/' + num(g.my_trials, 0) + ')</span></td>' +
          '<td class="num">' + pct(g.rival_rate, 1) + ' <span class="muted small">(' + num(g.rival_mentions, 0) + '/' + num(g.rival_trials, 0) + ')</span></td>' +
          '<td class="num">' + simGapBadge(g.gap_pp) + '</td><td>' + mark + '</td></tr>';
      }).join("") + '</tbody></table></div><p class="hint table-hint">← 좌우로 밀어서 표 전체를 볼 수 있습니다.</p>';

    html += '<h3 class="card-title mt-16" style="font-size:15px">인용 출처 유형별 격차 — 어떤 출처 유형부터 보강하나</h3>' +
      '<p class="card-sub">브랜드를 언급한 답변이 인용한 출처를 유형별로 묶은 비중입니다(최근 4주). 카테고리 평균과도 비교합니다.</p>' +
      '<div class="table-wrap mt-8"><table class="data"><thead><tr><th>출처 유형</th><th class="num">' + esc(b.name) + '</th><th class="num">' + esc(r.name) + '</th><th class="num">카테고리 평균</th><th class="num">격차(나−경쟁)</th><th>판정</th></tr></thead><tbody>' +
      (v.source_types || []).map(function (t) {
        var focus = pt && t.type === pt.type;
        var mark = t.status === "behind" ? '<span class="badge badge-down">보강</span>' : (t.status === "ahead" ? '<span class="badge badge-up">앞섬</span>' : '<span class="badge badge-flat">동률</span>');
        return '<tr class="' + (focus ? "is-focus" : "") + '"><td class="name">' + esc(t.label) + (focus ? ' <span class="badge badge-accent">1순위</span>' : "") + '</td>' +
          '<td class="num">' + pct(t.my_share, 1) + '</td><td class="num">' + pct(t.rival_share, 1) + '</td><td class="num">' + pct(t.category_share, 1) + '</td>' +
          '<td class="num">' + simGapBadge(t.gap_pp) + '</td><td>' + mark + '</td></tr>';
      }).join("") + '</tbody></table></div><p class="hint table-hint">← 좌우로 밀어서 표 전체를 볼 수 있습니다.</p>';
    return html;
  }

  function checklistItemsHtml(v, checkClass) {
    return (v.checklist || []).map(function (p) {
      return '<li class="sim-item" data-item-id="' + esc(p.id) + '"><label class="sim-item-head"><input type="checkbox" class="' + checkClass + '" data-item-id="' + esc(p.id) + '" aria-label="' + esc(p.kind_label + ' ' + p.title) + '">' +
        '<span class="sim-item-num">' + esc(p.priority) + '</span><span class="sim-item-title">' + esc(p.title) + '</span><span class="badge badge-accent">' + esc(p.kind_label) + '</span></label>' +
        '<div class="sim-item-body"><ul>' + (p.evidence || []).map(function (e) { return "<li>" + esc(e) + "</li>"; }).join("") + '</ul>' +
        '<div class="sim-action"><span class="control-label">이번 주 실행</span>' + esc(p.action) + '</div>' +
        (p.channels && p.channels.length ? '<div class="type-bars">' + p.channels.map(function (c) { return '<span class="type-chip">' + esc(c) + '</span>'; }).join("") + '</div>' : '') +
        '<p class="sim-metric"><strong>확인 지표</strong> ' + esc(p.metric) + '</p></div></li>';
    }).join("");
  }

  function snippetCardsHtml(v, copyClass) {
    return (v.snippets || []).map(function (s) {
      return '<article class="snippet-card"><div class="snippet-head"><span class="badge badge-accent">' + esc(s.label) + '</span><button type="button" class="btn btn-sm btn-ghost ' + copyClass + '" data-snippet="' + esc(s.id) + '">복사</button></div>' +
        '<div class="snippet-q">Q. ' + esc(s.question) + '</div><div class="snippet-a">A. ' + esc(s.answer) + '</div>' +
        '<p class="hint">게시 추천 위치: ' + esc(s.where || "") + ' · ' + esc(s.note || "") + '</p></article>';
    }).join("");
  }

  function renderWorkbenchBody(v) {
    if (!v || v.available === false) return '<div class="empty-note">' + esc((v && v.note) || "이 브랜드 쌍의 공략 처방을 만들 수 없습니다.") + "</div>";
    var b = v.brand || {}, r = v.rival || {}, h = v.head_to_head || {}, q = h.question || {}, ed = v.edition || {}, cat = v.category || {};
    var html = "";
    if (v.partial && v.partial.length) html += partialAlerts(v.partial);
    html += '<div class="wb-h2h mt-12" id="wb-h2h">' +
      '<div class="sim-stat me"><span class="sim-stat-label">① 내 브랜드</span><span class="sim-stat-value">' + esc(b.name) + '</span><p class="sim-stat-text">' + esc(b.rank) + '위 · ' + num(b.score, 1) + '점 · 4주 언급 ' + num(b.total_mentions, 0) + '회 · 1순위 AI ' + num(b.first_pick_count, 0) + '곳</p></div>' +
      '<span class="wb-vs">VS</span>' +
      '<div class="sim-stat rival"><span class="sim-stat-label">① 목표 경쟁사</span><span class="sim-stat-value">' + esc(r.name) + '</span><p class="sim-stat-text">' + esc(r.rank) + '위 · ' + num(r.score, 1) + '점 · 4주 언급 ' + num(r.total_mentions, 0) + '회 · 1순위 AI ' + num(r.first_pick_count, 0) + '곳</p></div>' +
      '</div>' +
      '<p class="hint wb-h2h-line">‘' + esc(q.text || "") + '’ · ' + esc(q.verdict || "—") + ' ' + pct(q.agree_weight_share) + ' · 1순위 합의 ' + esc(q.consensus_pick || "—") + ' · 1순위 AI 나 ' + num(b.first_pick_count, 0) + '곳 vs 경쟁 ' + num(r.first_pick_count, 0) + '곳</p>';

    // ② 이번 주 공략 처방 & AI별 타깃 FAQ·비교 문구 즉시 생성
    html += '<div class="wb-step" id="wb-step-prescription"><div class="section-head"><span class="section-num sim-num">②</span><h3 class="section-title" style="font-size:17px">이번 주 공략 처방 &amp; AI별 타깃 FAQ·비교 문구</h3><span class="badge badge-teal">즉시 생성</span></div>' +
      '<p class="section-desc" style="margin-left:0">경쟁사와의 AI 모델별·출처 유형별 격차에서 <strong>이번 주 가장 먼저 보강할 1순위</strong>를 골랐습니다. 아래 문구는 GenRank.com 측정값만으로 만든 초안이니 대표 메뉴·가격·지점 같은 사실 정보만 실제 값으로 채워 게시하세요.</p>' +
      priorityCardsHtml(v, "wb") +
      '<div class="pb-report-bar mt-16"><div><strong>AI별 타깃 FAQ · 비교 문구 4종</strong><span class="hint"> 복사해 홈페이지 FAQ·네이버 스마트플레이스·블로그에 바로 게시합니다.</span></div></div>' +
      '<div class="snippet-list mt-8" id="wb-snippets">' + snippetCardsHtml(v, "wb-snippet-copy") + '</div></div>';

    // ③ 5단계 실행 체크리스트(완료율·진행 바) & 팀 공유용 마크다운 브리프 내보내기
    var items = v.checklist || [];
    html += '<div class="wb-step" id="wb-step-execution"><div class="section-head"><span class="section-num sim-num">③</span><h3 class="section-title" style="font-size:17px">5단계 실행 체크리스트 &amp; 팀 공유용 마크다운 브리프</h3><span class="badge badge-accent">완료율·진행 바</span></div>' +
      '<div class="sim-progress-row"><strong>이번 주 실행 완료율</strong><span class="badge badge-accent" id="wb-progress">완료 0/' + items.length + '</span>' +
      '<span class="sim-progress" id="wb-progress-track" role="progressbar" aria-label="체크리스트 완료율" aria-valuemin="0" aria-valuemax="' + items.length + '" aria-valuenow="0"><span id="wb-progress-bar" style="width:0%"></span></span>' +
      '<button type="button" class="btn btn-sm btn-ghost" id="wb-reset">체크 초기화</button></div>' +
      '<p class="card-sub" style="margin:0 0 8px">1순위부터 순서대로 이번 주에 처리하세요. 체크 상태는 이 브라우저(localStorage)에 자동 저장되어 다시 열어도 유지됩니다.</p>' +
      '<ol class="sim-checklist" id="wb-checklist">' + checklistItemsHtml(v, "wb-check") + '</ol>' +
      '<div class="pb-report-bar mt-16"><div><strong>팀 공유용 마크다운 브리프</strong><span class="hint"> 처방 요약·5단계 체크리스트·격차 표·FAQ 문구를 마크다운으로 복사하거나 .md로 저장합니다.</span></div>' +
      '<div class="pb-buttons"><button type="button" class="btn btn-sm" id="wb-copy-md">📋 팀 공유용 브리프 복사</button><button type="button" class="btn btn-sm btn-ghost" id="wb-download-md">⬇ .md 브리프 저장</button></div></div>' +
      '<details class="pb-md mt-12"><summary>팀 공유용 마크다운 브리프 미리보기</summary><pre class="pb-md-pre" id="wb-md-preview">' + esc(v.markdown || "") + '</pre></details></div>';

    html += '<details class="pb-md wb-tables mt-16"><summary>AI 모델별 · 출처 유형별 격차 상세 표 보기</summary>' + gapTablesHtml(v) + '</details>' +
      '<p class="hint mt-12">측정 주차 ' + esc(ed.week_label || "") + ' (' + esc(ed.week_start || "") + ' 에디션) · 방법론 v' + esc(ed.methodology_version || "—") + ' · ' + (v.mode === "demo" ? "데모 모드(2026-51 공개 데이터)" : "실데이터 · GenRank.com API v2") + ' · 출처: GenRank.com</p>' +
      '<div class="hero-cta mt-12" style="margin-bottom:0"><a class="btn btn-sm" href="#/category/' + safeId(cat.key || "") + '?brand=' + safeId(b.name || "") + '&rival=' + safeId(r.name || "") + '&sim=1">📊 ' + esc(cat.name_ko || "") + ' 전체 레이더·근거 데이터 보기 →</a>' +
      '<button type="button" class="btn btn-sm btn-ghost" id="wb-verify-btn">🔍 API v2 대조 검증</button></div>';
    return html;
  }

  function bindWorkbenchBodyEvents(v) {
    var body = document.getElementById("wb-body");
    if (!body) return;
    var key = simStorageKey(v);
    var checks = Array.prototype.slice.call(body.querySelectorAll(".wb-check"));
    function updateProgress(write) {
      var done = 0, ids = [];
      checks.forEach(function (cb) {
        if (cb.checked) { done++; ids.push(cb.getAttribute("data-item-id")); }
      });
      body.querySelectorAll(".sim-item").forEach(function (li) {
        var cb = li.querySelector(".wb-check");
        if (cb) li.classList.toggle("done", !!cb.checked);
      });
      var pr = document.getElementById("wb-progress");
      if (pr) pr.textContent = "완료 " + done + "/" + checks.length;
      var bar = document.getElementById("wb-progress-bar");
      if (bar) bar.style.width = (checks.length ? Math.round(done / checks.length * 100) : 0) + "%";
      var track = document.getElementById("wb-progress-track");
      if (track) track.setAttribute("aria-valuenow", String(done));
      if (write !== false) simWriteChecked(key, ids);
    }
    var saved = simReadChecked(key);
    checks.forEach(function (cb) {
      if (saved.indexOf(cb.getAttribute("data-item-id")) >= 0) cb.checked = true;
      cb.addEventListener("change", function () { updateProgress(true); });
    });
    updateProgress(false);
    var reset = document.getElementById("wb-reset");
    if (reset) reset.addEventListener("click", function () {
      checks.forEach(function (cb) { cb.checked = false; });
      simWriteChecked(key, []);
      updateProgress(true);
      toast("체크리스트를 초기화했습니다");
    });
    var copyMd = document.getElementById("wb-copy-md");
    if (copyMd) copyMd.addEventListener("click", function () { copyTextToClipboard(v.markdown || "", "팀 공유용 마크다운 브리프를 복사했습니다"); });
    var dl = document.getElementById("wb-download-md");
    if (dl) dl.addEventListener("click", function () {
      var name = "genrank-brief-" + (((v.category || {}).key) || "category") + "-" + ((v.brand || {}).name || "brand") + "-vs-" + ((v.rival || {}).name || "rival") + "-" + ((((v.edition || {}).week_label) || "")) + ".md";
      downloadTextFile(name, v.markdown || "");
      toast(".md 공략 브리프를 저장했습니다");
    });
    body.querySelectorAll(".wb-snippet-copy").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var id = btn.getAttribute("data-snippet");
        var snip = (v.snippets || []).filter(function (s) { return s.id === id; })[0];
        if (snip) copyTextToClipboard("Q. " + snip.question + "\nA. " + snip.answer, "맞춤 문구를 복사했습니다");
      });
    });
    var wbVerify = document.getElementById("wb-verify-btn");
    if (wbVerify) wbVerify.addEventListener("click", function () {
      openVerifyModal({ categoryKey: (v.category || {}).key, brand: (v.brand || {}).name || "", rival: (v.rival || {}).name || "" });
    });
  }

  function renderHomeHighlights(home) {
    var hl = home.highlights || {};
    var items = hl.items || [];
    if (!items.length) return "";
    var hw = hl.week || home.week || {};
    var shiftsHtml = "";
    (hl.consensus_shifts || []).forEach(function (s) {
      var changed = !!s.verdict_changed || (s.prev_share !== null && s.prev_share !== undefined && Math.abs(s.delta_share || 0) >= 0.01);
      if (!changed) return;
      var sw = (s.switched || []).map(function (x) { return esc(x.model) + " " + esc(x.from) + "→" + esc(x.to); }).join(" · ");
      shiftsHtml += '<div class="hl-shift"><span class="hl-shift-q">‘' + esc(s.question_text || "") + '’</span>' +
        '<span class="hl-shift-v"><span class="badge badge-gray">' + esc(s.prev_verdict || "—") + " " + (s.prev_share === null || s.prev_share === undefined ? "—" : pct(s.prev_share)) + '</span> → <span class="badge badge-accent">' + esc(s.verdict || "—") + " " + pct(s.share) + "</span></span>" +
        (sw ? '<span class="hl-shift-sw">1순위 전환: ' + sw + "</span>" : "") + "</div>";
    });
    var cards = items.map(function (item) {
      var delta = item.rank_delta;
      var deltaHtml = "";
      if (delta !== null && delta !== undefined) {
        deltaHtml = delta > 0 ? '<span class="badge badge-up">▲' + delta + "</span>" : (delta < 0 ? '<span class="badge badge-down">▼' + Math.abs(delta) + "</span>" : '<span class="badge badge-flat">유지</span>');
      }
      var rankText = item.rank !== null && item.rank !== undefined ? item.rank + "위" : "";
      return '<article class="card hl-card"><div class="hl-card-top"><span class="hl-place">' + esc(item.place) + '</span>' +
        '<div class="hl-title-wrap"><h3 class="hl-name">' + esc(item.brand.name) + '</h3><span class="hl-cat">' + esc(item.category_name) + (rankText ? " · " + rankText : "") + "</span></div>" + deltaHtml + "</div>" +
        '<p class="hl-headline">' + esc(item.headline || "") + "</p>" +
        '<ul class="hl-reasons">' + (item.reasons || []).map(function (r) { return "<li>" + esc(r) + "</li>"; }).join("") + "</ul>" +
        '<div class="hl-actions"><a class="btn btn-sm" href="' + esc(item.link || "#/") + '">브랜드 진단 →</a><a class="btn btn-sm btn-ghost" href="' + esc(item.category_link || "#/") + '">카테고리 레이더</a></div></article>';
    }).join("");
    return '<section class="section highlights mt-16" id="home-highlights" aria-label="이번 주 변화 하이라이트">' +
      '<div class="section-head"><span class="section-num hl-num">주간</span><h2 class="section-title">이번 주 변화 하이라이트 TOP 3</h2>' +
      '<span class="pill pill-week">' + esc(hw.previous_week_label || "직전 주차") + " → " + esc(hw.week_label || "이번 주차") + "</span></div>" +
      '<p class="section-desc">각 카테고리 상위 20위 안에서 직전 주차 대비 <strong>순위</strong>와 <strong>AI 1순위 합의</strong>가 가장 크게 움직인 브랜드입니다. 매주 월요일 새 에디션이 완료되면 이 목록이 바뀝니다 — 다시 열어 볼 이유.</p>' +
      (shiftsHtml ? '<div class="hl-shifts mt-8">' + shiftsHtml + "</div>" : "") +
      '<div class="hl-grid mt-12">' + cards + "</div>" +
      '<p class="hint">변화 점수 = |1주 순위 변화|×1.5 + |1순위 가중치 변화|×8 + 1순위 전환 AI 수×0.5 + 합의 판정 변화 보정 1.5 · 측정 주차 ' + esc(hw.week_label || "") + " (" + esc(hw.week_start || "") + " 에디션) · 출처: GenRank.com" + (hl.demo ? " · 데모 모드" : "") + "</p></section>";
  }

  function updateHeroMode(home) {
    var hero = view.querySelector(".hero");
    if (!hero) return;
    var eyebrow = hero.querySelector(".hero-eyebrow");
    if (eyebrow && home.mode === "demo") {
      eyebrow.textContent = eyebrow.textContent + " · 데모 모드 (2026-51 공개 데이터)";
    }
  }
  /* ------------------------------------------------- v3: 홈 주간 체크 카드·대결 카드 */
  function simDeepLink(key, a, b) {
    return "#/category/" + safeId(key) + "?brand=" + safeId(a) + "&rival=" + safeId(b) + "&sim=1";
  }

  /* ------------------------------------------------- v3: API v2 대조 검증 모달 */
  function openVerifyModal(opts) {
    opts = opts || {};
    var modal = document.getElementById("verify-modal");
    var body = document.getElementById("verify-body");
    if (!modal || !body) return;
    verifyState.lastFocused = document.activeElement;
    modal.hidden = false;
    document.body.classList.add("modal-open");
    var catKey = opts.categoryKey || (state.sim && state.sim.category && state.sim.category.key) || "places-cafes";
    var brand = opts.brand !== undefined ? opts.brand : (state.sim && state.sim.brand ? state.sim.brand.name : "");
    var rival = opts.rival !== undefined ? opts.rival : (state.sim && state.sim.rival ? state.sim.rival.name : "");
    var seq = ++verifyState.seq;
    body.innerHTML = '<div class="loading-note"><span class="spinner" aria-hidden="true"></span>화면 수치와 GenRank API v2 원문 응답 필드를 대조하는 중입니다…</div>';
    var url = "/api/categories/" + encodeURIComponent(catKey) + "/verify" +
      (brand ? "?brand=" + encodeURIComponent(brand) + (rival ? "&rival=" + encodeURIComponent(rival) : "") : "");
    fetchJSON(url, 45000).then(function (v) {
      if (seq !== verifyState.seq) return;
      body.innerHTML = renderVerifyBody(v);
    }).catch(function (err) {
      if (seq !== verifyState.seq) return;
      body.innerHTML = '<div class="alert alert-red" role="alert"><div>' + esc(err.message || "대조 검증 데이터를 불러오지 못했습니다.") + '</div></div>';
    });
    var closeBtn = document.getElementById("verify-close");
    if (closeBtn) closeBtn.focus();
  }

  function closeVerifyModal() {
    var modal = document.getElementById("verify-modal");
    if (!modal) return;
    modal.hidden = true;
    verifyState.seq++;
    document.body.classList.remove("modal-open");
    if (verifyState.lastFocused && verifyState.lastFocused.focus) { try { verifyState.lastFocused.focus(); } catch (e) {} }
  }

  function renderVerifyBody(v) {
    var s = v.summary || {};
    var checks = v.checks || [];
    var cat = v.category || {};
    var ed = v.edition || {};
    var html = '<div class="verify-summary' + (s.all_match ? '' : ' warn') + '" role="status">' +
      (s.all_match ? '✅' : '⚠️') + ' 화면 표시 수치 ↔ GenRank API v2 원문 대조 <strong>' + num(s.matched, 0) + ' / ' + num(s.total, 0) + ' 항목 일치</strong>' +
      (s.failed ? ' · 불일치 ' + num(s.failed, 0) + '건' : ' · 불일치 0건') +
      ' <span class="badge badge-teal">' + esc(cat.name_ko || "") + '</span>' +
      (v.brand ? ' <span class="badge badge-accent">' + esc(v.brand.name) + (v.rival ? ' vs ' + esc(v.rival.name) : '') + '</span>' : '') + '</div>';
    html += '<div class="verify-meta"><span class="pill pill-week">측정 주차 ' + esc(ed.week_label || "") + ' · ' + esc(ed.week_start || "") + ' 에디션</span>' +
      '<span class="pill pill-ghost">방법론 v' + esc(ed.methodology_version || "—") + '</span>' +
      '<span class="pill pill-ghost">API ' + esc((v.raw_meta || {}).api_version || "v2") + '</span>' +
      '<span class="pill pill-ghost">원문 생성 ' + esc((v.raw_meta || {}).generated_at || "—") + '</span>' +
      '<span class="pill pill-source">출처: GenRank.com</span></div>';
    if (v.partial && v.partial.length) {
      html += '<div class="alert alert-amber" role="status"><div>일부 원문 응답을 불러오지 못해 해당 항목은 대조에서 빠졌습니다: ' + esc(v.partial.map(function (p) { return p.message || p.section; }).join(" / ")) + '</div></div>';
    }
    ["edition", "score", "mention_rate", "lift", "consensus"].forEach(function (g) {
      var rows = checks.filter(function (c) { return c.group === g; });
      if (!rows.length) return;
      var gs = (s.groups || {})[g] || { total: rows.length, matched: rows.filter(function (c) { return c.match; }).length, label: rows[0].group_label };
      html += '<section class="verify-group" data-group="' + g + '"><div class="verify-group-head"><h3 class="verify-group-title">' + esc(gs.label) + ' <span class="muted small">' + esc(g) + '</span></h3><span class="badge ' + (gs.matched === gs.total ? 'badge-green' : 'badge-red') + '">' + gs.matched + '/' + gs.total + ' 일치</span></div>' +
        '<div class="table-wrap"><table class="data verify-table"><thead><tr><th>항목</th><th>화면 표시 값</th><th>레이더 API 값</th><th>GenRank API v2 원문 필드 · 값</th><th>일치</th></tr></thead><tbody>' +
        rows.map(function (c) {
          return '<tr><td class="name">' + esc(c.label) + '<span class="v-endpoint">' + esc(c.endpoint) + '</span></td>' +
            '<td class="screen">' + esc(c.screen) + '</td><td>' + esc(c.radar) + '</td>' +
            '<td class="raw">' + esc(c.raw_field) + '<br>= ' + esc(c.raw_value) + (c.note ? '<span class="v-endpoint">' + esc(c.note) + '</span>' : '') + '</td>' +
            '<td>' + (c.match ? '<span class="v-match ok">✓ 일치</span>' : '<span class="v-match no">✗ 불일치</span>') + '</td></tr>';
        }).join("") + '</tbody></table></div></section>';
    });
    html += '<div class="verify-raw"><details><summary>원문 응답 메타 미리보기 (JSON)</summary><pre>' + esc(JSON.stringify({ API: "GenRank API v2", summary: s, raw_meta: v.raw_meta, checks: checks.map(function (c) { return { group: c.group, label: c.label, screen: c.screen, raw_field: c.raw_field, raw_value: c.raw_value, match: c.match }; }) }, null, 2)) + '</pre></details></div>';
    html += '<p class="hint">대조 원리: 서버가 GenRank API v2에서 받은 같은 응답(rankings · matrix · citations · graph · questions/results)의 원문 필드를 화면에 쓰이는 레이더 API 숫자와 나란히 비교합니다. <code>mention_rate</code>는 <code>mentions ÷ trials</code>, <code>lift</code>는 (브랜드 답변 인용 비중) ÷ (카테고리 전체 답변 인용 비중)로 원문 카운트에서 다시 계산했습니다. API 키는 서버에만 있고 브라우저로 내려가지 않습니다.</p>';
    return html;
  }

  function bindVerifyModalEvents() {
    var openBtn = document.getElementById("verify-open");
    if (openBtn) openBtn.addEventListener("click", function () { openVerifyModal(); });
    var closeBtn = document.getElementById("verify-close");
    if (closeBtn) closeBtn.addEventListener("click", closeVerifyModal);
    var modal = document.getElementById("verify-modal");
    if (modal) modal.addEventListener("click", function (ev) {
      var t = ev.target;
      if (t && t.getAttribute && t.getAttribute("data-verify-close")) closeVerifyModal();
    });
    document.addEventListener("keydown", function (ev) {
      if (ev.key === "Escape" && modal && !modal.hidden) closeVerifyModal();
    });
  }

  function doSearch(q) {
    q = (q || "").trim();
    var panel = document.getElementById("search-results");
    if (!panel) return;
    if (!q) { panel.innerHTML = '<div class="alert alert-amber mt-12">검색어를 입력해 주세요.</div>'; return; }
    panel.innerHTML = '<div class="loading-note"><span class="spinner" aria-hidden="true"></span>“' + esc(q) + "” 검색 중…</div>";
    var entityReq = fetchJSON("/api/entities/search?q=" + encodeURIComponent(q)).catch(function (e) { return { entities: [], error: e.message }; });
    var catReq = fetchJSON("/api/categories?q=" + encodeURIComponent(q)).catch(function (e) { return { categories: [], error: e.message }; });
    Promise.all([entityReq, catReq]).then(function (res) {
      var entities = (res[0] && res[0].entities) || [];
      var cats = (res[1] && res[1].categories) || [];
      if (!entities.length && !cats.length) {
        panel.innerHTML = '<div class="empty-note">“' + esc(q) + '”에 맞는 브랜드나 카테고리를 찾지 못했습니다. 다른 이름으로 검색해 보세요.</div>';
        return;
      }
      var html = '<div class="card card-tight mt-12"><div class="stack">';
      if (entities.length) {
        html += '<div><div class="control-label">브랜드</div><div class="result-list mt-8">' + entities.map(function (e) {
          var catsText = (e.categories || []).map(function (c) { return c.name_ko; }).slice(0, 2).join(" · ");
          return '<a class="result-item" href="#/brand/' + safeId(e.id) + '"><span><span class="result-title">' + esc(e.name) + '</span><br><span class="result-sub">' + esc(catsText || "브랜드 프로필") + "</span></span><span class='badge badge-accent'>진단 →</span></a>";
        }).join("") + "</div></div>";
      }
      if (cats.length) {
        html += '<div><div class="control-label">카테고리</div><div class="result-list mt-8">' + cats.map(function (c) {
          var leaders = (c.leaders || []).join(", ");
          return '<a class="result-item" href="#/category/' + safeId(c.key) + '"><span><span class="result-title">' + esc(c.name_ko) + '</span><br><span class="result-sub">브랜드 ' +
            num(c.brands) + "개 · 질문 " + num(c.questions) + "개" + (leaders ? " · 상위 " + esc(leaders) : "") + "</span></span><span class='badge badge-accent'>레이더 →</span></a>";
        }).join("") + "</div></div>";
      }
      html += "</div></div>";
      panel.innerHTML = html;
    });
  }

  /* ------------------------------------------------------------- category */
  function renderCategory(key, seq, params) {
    state.categoryKey = key;
    view.innerHTML = loadingPage("카테고리 레이더", "AI 6곳의 답변 차이·인용 출처·4주 추이를 엮는 중입니다…");
    return Promise.all([fetchJSON("/api/categories/" + encodeURIComponent(key) + "/radar"), ensureStatus()]).then(function (res) {
      var data = res[0];
      if (seq !== requestSeq) return;
      state.categoryData = data;
      state.sim = data.versus || null;
      document.title = data.category.name_ko + " · 경쟁사 AI 공략 워크벤치";
      updateWeekFromEdition(data.edition);
      renderCategoryView(data, params || {});
    }).catch(function (err) {
      if (seq !== requestSeq) return;
      if (err.status === 404) {
        renderError(view, "요청한 카테고리를 찾을 수 없습니다. 홈에서 다른 카테고리를 검색해 보세요.", function () { location.hash = "#/"; });
      } else {
        renderError(view, err.message, function () { renderCategory(key, ++requestSeq); });
      }
    });
  }

  function renderCategoryView(d, params) {
    var cat = d.category, ed = d.edition || {};
    var html = "";
    html += '<div class="page-head"><div class="crumbs"><a href="#/">홈</a> › 경쟁사 공략 워크벤치</div>' +
      '<h1 class="page-title">' + esc(cat.name_ko) + " <span class='muted' style='font-size:.6em;font-weight:700'>경쟁사 AI 공략 · 처방·체크리스트·문구</span></h1>" +
      '<div class="page-meta"><span class="pill pill-week">측정 주차 ' + esc(ed.week_label || "") + " · " + esc(ed.week_start || "") + " 에디션</span>" +
      "<span class='pill pill-ghost'>방법론 v" + esc(ed.methodology_version || "—") + "</span>" +
      "<span class='pill pill-ghost'>브랜드 " + num(cat.brands) + "개</span><span class='pill pill-ghost'>질문 " + num(cat.questions) + "개</span>" +
      (cat.regional_questions ? "<span class='pill pill-ghost'>지역 질문 " + num(cat.regional_questions) + "개</span>" : "") +
      "<span class='pill pill-source'>출처: GenRank.com</span>" +
      '<button type="button" class="pill pill-verify" id="cat-verify-btn">🔍 API v2 실데이터 대조 검증</button></div></div>';

    if (d.mode === "demo") {
      html += '<div class="alert alert-info mt-8 mb-0" role="note"><div><strong>데모 모드 안내:</strong> 2026-51주(에디션 2026-12-13) GenRank.com 공개 자료에서 확인한 순위·점수·추이·출처·AI별 답변을 중심으로 구성했습니다. ' +
        "공개 자료에 없는 일부 세부 칸과 지역 예시는 데모 보완값입니다. 서버에 <code>GENRANK_API_KEY</code>를 설정하면 같은 화면이 실시간 API 응답으로 바뀝니다.</div></div>";
    }
    html += '<div class="mt-16">' + partialAlerts(d.partial) + "</div>";

    html += '<nav class="action-nav" aria-label="화면 바로가기">' +
      '<button type="button" class="primary nav-scroll" data-target="section-simulator">⚔ 경쟁사 1:1 공략 워크벤치</button>' +
      '<button type="button" class="nav-scroll" data-target="section-playbook">🧭 실행 플레이북(GEO)</button>' +
      '<button type="button" class="nav-scroll" data-target="evidence-details">📊 근거 데이터·5종 진단 표 보기</button>' +
      '<button type="button" class="pill pill-verify" id="cat-verify-btn-inline">🔍 API v2 실데이터 대조 검증</button></nav>';

    // v4: 첫 화면 핵심 워크플로우 — 경쟁사 1:1 공략(처방·문구·5단계 체크리스트·브리프) → 실행 플레이북 → (접이식) 근거 데이터
    html += renderSimulatorSection(d);
    html += renderPlaybookSection(d);

    var evidenceInner = "";
    evidenceInner += '<div class="diag-head mt-16"><h2>📊 근거 데이터 — 5종 진단(합의·언급 지형·인용 출처·모멘텀·동시 언급)</h2><p>위 1:1 공략 처방과 실행 플레이북이 어떤 수치에서 나왔는지 원본 진단과 API v2 원문 대조를 확인합니다.</p></div>';

    // 요약 인사이트 (버튼으로 만들어 해시 라우팅과 충돌하지 않게 섹션으로 스크롤)
    if (d.insights && d.insights.length) {
      evidenceInner += '<section class="mt-16 insight-grid" aria-label="레이더 요약">' + d.insights.map(function (i) {
        var target = String(i.anchor || "").replace(/^#/, "");
        return '<button type="button" class="insight" data-target="' + esc(target) + '"><span class="insight-top"><span class="insight-label">' + esc(i.label) + '</span><span class="insight-badge">' + esc(i.badge) + "</span></span>" +
          '<span class="insight-title">' + esc(i.title) + '</span><span class="insight-detail">' + esc(i.detail) + "</span></button>";
      }).join("") + "</section>";
    }

    evidenceInner += '<div class="stack-lg mt-16">';

    // 1. 합의 vs 편향
    evidenceInner += '<section class="section card" id="section-consensus">' +
      '<div class="section-head"><span class="section-num">1</span><h2 class="section-title">AI 합의 vs 편향 진단</h2></div>' +
      '<p class="section-desc">같은 질문에 AI 서비스 6곳이 같은 1순위를 골랐는지, 브랜드마다 어느 AI에서 강하고 약한지 봅니다. 질문을 바꾸면 다른 질문의 합의도까지 확인할 수 있습니다.</p>' +
      '<div class="control-row"><label class="control-label" for="focus-question">질문 선택</label>' +
      '<select class="select" id="focus-question" aria-label="진단할 질문 선택">' +
      (d.questions || []).map(function (q) {
        return '<option value="' + esc(q.slug) + '"' + (q.slug === d.focus_slug ? " selected" : "") + ">" + esc(q.text) + "</option>";
      }).join("") + "</select></div>" +
      '<div id="consensus-body">' + renderQuestionDetail(d.focus_question) + "</div></section>";

    // 2. AI 서비스별 언급 지형
    evidenceInner += renderMentionsSection(d);

    // 3. 인용 출처 영향력 역추적
    evidenceInner += renderSourcesSection(d);

    // 4. 4주 모멘텀
    evidenceInner += renderMomentumSection(d);

    // 5. 동시 언급 지도
    evidenceInner += renderComentionsSection(d);

    evidenceInner += "</div>";
    evidenceInner += '<p class="hint mt-16">측정 주차 ' + esc(ed.week_label || "") + " (" + esc(ed.week_start || "") + " 에디션) · 출처: GenRank.com. 합의도·편향·모멘텀·출처 쏠림(lift)은 GenRank.com 공개 카운트로 이 서비스가 자체 계산한 지표입니다.</p>";

    html += '<details class="evidence-details" id="evidence-details">' +
      '<summary><span class="evidence-summary-title">근거 데이터·API 원문 대조 보기</span> <span class="evidence-summary-sub">5종 진단 표(합의·언급 지형·인용 출처·4주 모멘텀·동시 언급)와 API v2 원문 대조</span></summary>' +
      '<div class="evidence-body">' + evidenceInner + "</div></details>";

    view.innerHTML = html;
    bindCategoryEvents(d);
    bindSimulatorEvents(d.versus);
    var cv1 = document.getElementById("cat-verify-btn");
    var cv2 = document.getElementById("cat-verify-btn-inline");
    var openCatVerify = function () { openVerifyModal({ categoryKey: d.category.key, brand: (state.sim && state.sim.brand && state.sim.brand.name) || "", rival: (state.sim && state.sim.rival && state.sim.rival.name) || "" }); };
    if (cv1) cv1.addEventListener("click", openCatVerify);
    if (cv2) cv2.addEventListener("click", openCatVerify);
    applySimDeepLink(params);
  }

  /* ------------------------------------------------- v3: 1:1 공략 시뮬레이터 */
  function simStorageKey(v) {
    var c = v.category || {}, b = v.brand || {}, r = v.rival || {}, e = v.edition || {};
    return "genrank-sim-v1:" + (c.key || "") + ":" + (b.name || "") + ":" + (r.name || "") + ":" + (e.week_label || "");
  }
  function simReadChecked(key) {
    try {
      var raw = window.localStorage.getItem(key);
      var arr = raw ? JSON.parse(raw) : [];
      return Array.isArray(arr) ? arr : [];
    } catch (e) { return []; }
  }
  function simWriteChecked(key, arr) {
    try { window.localStorage.setItem(key, JSON.stringify(arr)); } catch (e) { /* 저장 불가 환경은 무시 */ }
  }
  function simGapBadge(gap) {
    if (gap === null || gap === undefined || isNaN(Number(gap))) return '<span class="badge badge-flat">—</span>';
    var n = Number(gap);
    if (n > 0.05) return '<span class="badge badge-up">+' + n.toFixed(1) + '%p 앞섬</span>';
    if (n < -0.05) return '<span class="badge badge-down">' + n.toFixed(1) + '%p 뒤짐</span>';
    return '<span class="badge badge-flat">0.0%p 동률</span>';
  }
  function simBarRow(label, value, max, cls) {
    var width = Math.max(2, Math.round(((value || 0) / (max || 0.01)) * 100));
    return '<div class="sim-bar-row"><span class="bar-name">' + esc(label) + '</span><span class="sim-bar-track"><span class="sim-bar-fill ' + esc(cls || "") + '" style="width:' + width + '%"></span></span><span class="bar-value">' + pct(value, 1) + '</span></div>';
  }

  function renderSimulatorSection(d) {
    var v = d.versus || {};
    var html = '<section class="section card simulator" id="section-simulator" aria-label="경쟁사 1:1 공략 워크벤치">' +
      '<div class="section-head"><span class="section-num sim-num">1:1</span><h2 class="section-title">경쟁사 1:1 공략 워크벤치 — 이번 주 처방·체크리스트·문구</h2><span class="badge badge-teal">핵심 워크플로우</span></div>' +
      '<p class="section-desc">일반 순위표가 아니라 <strong>내 브랜드 vs 목표 경쟁사</strong>를 고르면, <strong>어느 AI 모델과 어떤 인용 출처 유형을 우선 보강해야 격차가 줄어드는지</strong> 우선순위 실행 체크리스트(브라우저에 체크 상태 유지)와 맞춤 문구를 바로 생성합니다. 5종 진단 표는 아래 <strong>「근거 데이터·API 원문 대조 보기」</strong>를 펼치면 확인할 수 있습니다.</p>';
    if (!v || v.available === false) {
      html += '<div class="empty-note">' + esc((v && v.note) || "이 카테고리에서는 1:1 시뮬레이터를 만들 수 없습니다.") + "</div></section>";
      return html;
    }
    var brands = v.brands || [];
    function options(selId) {
      return brands.map(function (b) {
        var sel = String(b.id) === String(selId) ? " selected" : "";
        return '<option value="' + esc(b.id) + '"' + sel + ">" + esc(b.name) + (b.rank ? " (" + b.rank + "위)" : "") + "</option>";
      }).join("");
    }
    html += '<div class="sim-controls">' +
      '<div class="sim-control"><label class="control-label" for="sim-brand">① 내 브랜드</label><select class="select" id="sim-brand" aria-label="내 브랜드 선택">' + options(v.brand && v.brand.id) + "</select></div>" +
      '<button type="button" class="btn btn-sm btn-ghost sim-swap" id="sim-swap" aria-label="내 브랜드와 경쟁 브랜드 자리 바꾸기">⇄ 자리 바꾸기</button>' +
      '<div class="sim-control"><label class="control-label" for="sim-rival">② 목표 경쟁 브랜드</label><select class="select" id="sim-rival" aria-label="목표 경쟁 브랜드 선택">' + options(v.rival && v.rival.id) + "</select></div>" +
      '<span class="hint" id="sim-status" role="status"></span></div>' +
      '<div id="sim-body">' + renderSimulatorBody(v) + "</div></section>";
    return html;
  }

  function renderSimulatorBody(v) {
    if (!v || v.available === false) return '<div class="empty-note">' + esc((v && v.note) || "이 브랜드 쌍의 시뮬레이터를 만들 수 없습니다.") + "</div>";
    var b = v.brand || {}, r = v.rival || {}, h = v.head_to_head || {}, q = h.question || {};
    var html = '<div class="sim-scoreboard mt-8">' +
      '<div class="sim-stat me"><span class="sim-stat-label">① 내 브랜드</span><span class="sim-stat-value">' + esc(b.name) + '</span><p class="sim-stat-text">' + esc(b.rank) + '위 · ' + num(b.score, 1) + '점 · 4주 언급 ' + num(b.total_mentions, 0) + '회 · 1순위 AI ' + num(b.first_pick_count, 0) + '곳</p></div>' +
      '<div class="sim-stat rival"><span class="sim-stat-label">② 목표 경쟁 브랜드</span><span class="sim-stat-value">' + esc(r.name) + '</span><p class="sim-stat-text">' + esc(r.rank) + '위 · ' + num(r.score, 1) + '점 · 4주 언급 ' + num(r.total_mentions, 0) + '회 · 1순위 AI ' + num(r.first_pick_count, 0) + '곳</p></div>' +
      '<div class="sim-stat"><span class="sim-stat-label">순위·점수·언급 격차 (나 − 경쟁)</span><span class="sim-stat-value">' + (h.rank_gap === null || h.rank_gap === undefined ? '—' : (h.rank_gap > 0 ? '내가 ' + h.rank_gap + '계단 앞섬' : (h.rank_gap < 0 ? '내가 ' + Math.abs(h.rank_gap) + '계단 뒤짐' : '동순위'))) + '</span><p class="sim-stat-text">점수 ' + (h.score_gap === null || h.score_gap === undefined ? '—' : (h.score_gap >= 0 ? '+' : '') + num(h.score_gap, 1) + '점 · 4주 언급 ' + (h.mention_gap >= 0 ? '+' : '') + num(h.mention_gap, 0) + '회' + (h.comention_answers !== null && h.comention_answers !== undefined ? ' · 함께 언급 ' + num(h.comention_answers, 0) + '회' : '')) + '</p></div>' +
      '<div class="sim-stat"><span class="sim-stat-label">핵심 질문 1순위 AI 수</span><span class="sim-stat-value">나 ' + num(b.first_pick_count, 0) + '곳 vs 경쟁 ' + num(r.first_pick_count, 0) + '곳</span><p class="sim-stat-text">‘' + esc(q.text || "") + '’ · ' + esc(q.verdict || "—") + ' ' + pct(q.agree_weight_share) + ' · 1순위 합의 ' + esc(q.consensus_pick || "—") + '</p></div>' +
      '</div>';

    html += priorityCardsHtml(v, "sim");

    // AI 모델별·출처 유형별 격차 표
    html += gapTablesHtml(v);

    // 체크리스트
    var items = v.checklist || [];
    html += '<div class="sim-progress-row"><strong>③ 우선순위 실행 체크리스트</strong><span class="badge badge-accent" id="sim-progress">완료 0/' + items.length + '</span>' +
      '<span class="sim-progress" aria-hidden="true"><span id="sim-progress-bar" style="width:0%"></span></span>' +
      '<button type="button" class="btn btn-sm btn-ghost" id="sim-reset">체크 초기화</button></div>' +
      '<p class="card-sub" style="margin:0 0 8px">1순위(AI 모델·출처 유형)부터 순서대로 이번 주에 처리하세요. 체크 상태는 이 브라우저(localStorage)에 자동 저장되어 다시 열어도 유지됩니다.</p>' +
      '<ol class="sim-checklist" id="sim-checklist">' + checklistItemsHtml(v, "sim-check") + '</ol>';

    // 공략 메모·맞춤 문구
    html += '<div class="pb-report-bar mt-16"><div><strong>공략 메모 · 맞춤 문구</strong><span class="hint"> 체크리스트·격차·문구를 마크다운으로 복사하거나 .md로 저장합니다.</span></div>' +
      '<div class="pb-buttons"><button type="button" class="btn btn-sm" id="sim-copy-md">📋 공략 메모 복사</button><button type="button" class="btn btn-sm btn-ghost" id="sim-download-md">⬇ .md 저장</button></div></div>' +
      '<h3 class="card-title mt-16" style="font-size:15px">내 브랜드 vs 경쟁 브랜드 맞춤 문구 <span class="badge badge-teal">복사해 게시</span></h3>' +
      '<p class="card-sub">GenRank.com 측정값만으로 만든 문구입니다. 대표 메뉴·가격·지점 같은 사실 정보만 실제 값으로 채워 게시하세요.</p>' +
      '<div class="snippet-list mt-8">' + snippetCardsHtml(v, "sim-snippet-copy") + '</div>' +
      '<details class="pb-md mt-12"><summary>공략 메모 마크다운 미리보기 (복사·저장용)</summary><pre class="pb-md-pre" id="sim-md-preview">' + esc(v.markdown || "") + '</pre></details>';
    return html;
  }

  function bindSimulatorEvents(v) {
    var body = document.getElementById("sim-body");
    if (!body) return;
    if (!v || v.available === false) return;
    var key = simStorageKey(v);
    var checks = Array.prototype.slice.call(body.querySelectorAll(".sim-check"));
    function updateProgress(write) {
      var done = 0, ids = [];
      checks.forEach(function (cb) {
        if (cb.checked) { done++; ids.push(cb.getAttribute("data-item-id")); }
      });
      body.querySelectorAll(".sim-item").forEach(function (li) {
        var cb = li.querySelector(".sim-check");
        if (cb) li.classList.toggle("done", !!cb.checked);
      });
      var pr = document.getElementById("sim-progress");
      if (pr) pr.textContent = "완료 " + done + "/" + checks.length;
      var bar = document.getElementById("sim-progress-bar");
      if (bar) bar.style.width = (checks.length ? Math.round(done / checks.length * 100) : 0) + "%";
      if (write !== false) simWriteChecked(key, ids);
    }
    var saved = simReadChecked(key);
    checks.forEach(function (cb) {
      if (saved.indexOf(cb.getAttribute("data-item-id")) >= 0) cb.checked = true;
      cb.addEventListener("change", function () { updateProgress(true); });
    });
    updateProgress(false);
    var reset = document.getElementById("sim-reset");
    if (reset) reset.addEventListener("click", function () {
      checks.forEach(function (cb) { cb.checked = false; });
      simWriteChecked(key, []);
      updateProgress(true);
      toast("체크리스트를 초기화했습니다");
    });
    var copyMd = document.getElementById("sim-copy-md");
    if (copyMd) copyMd.addEventListener("click", function () { copyTextToClipboard(v.markdown || "", "1:1 공략 메모를 복사했습니다"); });
    var dl = document.getElementById("sim-download-md");
    if (dl) dl.addEventListener("click", function () {
      var name = "genrank-versus-" + (((v.category || {}).key) || "category") + "-" + ((v.brand || {}).name || "brand") + "-vs-" + ((v.rival || {}).name || "rival") + "-" + ((((v.edition || {}).week_label) || "")) + ".md";
      downloadTextFile(name, v.markdown || "");
      toast(".md 공략 메모를 저장했습니다");
    });
    body.querySelectorAll(".sim-snippet-copy").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var id = btn.getAttribute("data-snippet");
        var snip = (v.snippets || []).filter(function (s) { return s.id === id; })[0];
        if (snip) copyTextToClipboard("Q. " + snip.question + "\nA. " + snip.answer, "맞춤 문구를 복사했습니다");
      });
    });
  }

  function applySimDeepLink(params) {
    if (!params || (!params.brand && !params.rival && !params.sim)) return;
    var sb = document.getElementById("sim-brand"), sr = document.getElementById("sim-rival");
    if (!sb || !sr) return;
    function findVal(sel, ref) {
      if (!ref) return null;
      var low = String(ref).toLowerCase();
      var hit = Array.prototype.slice.call(sel.options).filter(function (o) {
        var label = o.textContent.replace(/\s*\([^)]*\)\s*$/, "").trim().toLowerCase();
        return o.value.toLowerCase() === low || label === low;
      })[0];
      return hit ? hit.value : null;
    }
    var bv = findVal(sb, params.brand), rv = findVal(sr, params.rival);
    var cur = state.sim || {};
    var curB = cur.brand ? String(cur.brand.id) : "", curR = cur.rival ? String(cur.rival.id) : "";
    var targetB = bv !== null ? bv : sb.value;
    var targetR = rv !== null ? rv : sr.value;
    if (targetB === targetR) targetR = (curR && curR !== targetB) ? curR : sr.options[0].value;
    if (String(targetB) !== curB || String(targetR) !== curR) {
      if (String(targetB) !== curB) sb.value = targetB;
      if (String(targetR) !== curR) sr.value = targetR;
      if (typeof state.loadVersus === "function") state.loadVersus(sb.value, sr.value);
    }
    if (params.sim) {
      window.setTimeout(function () {
        var el = document.getElementById("section-simulator");
        if (el && el.scrollIntoView) el.scrollIntoView({ behavior: "smooth", block: "start" });
      }, 350);
    }
  }

  function renderPlaybookSection(d) {
    var pb = d.playbook || {};
    var html = '<section class="section card playbook" id="section-playbook" aria-label="이번 주 실행 플레이북">' +
      '<div class="section-head"><span class="section-num playbook-num">실행</span><h2 class="section-title">이번 주 실행 플레이북 — GEO 액션</h2><span class="badge badge-accent">진단 → 처방</span></div>' +
      '<p class="section-desc">쏠림 진단에서 끝나지 않고, 선택한 브랜드의 AI별 편향·인용 출처 lift를 바탕으로 <strong>이번 주 바로 실행할 처방 3가지</strong>, <strong>AI 추천 보강용 FAQ·비교 문구</strong>, <strong>1클릭 마크다운 리포트</strong>를 자동 생성합니다.</p>';
    if (!pb || pb.available === false) {
      html += '<div class="empty-note">' + esc((pb && pb.note) || "이 카테고리에서는 실행 플레이북을 만들 수 없습니다.") + "</div></section>";
      return html;
    }
    var brands = pb.brands || [];
    html += '<div class="control-row"><label class="control-label" for="playbook-brand">플레이북 브랜드</label>' +
      '<select class="select" id="playbook-brand" aria-label="플레이북을 만들 브랜드 선택">' +
      brands.map(function (b) {
        var sel = pb.brand && String(b.id) === String(pb.brand.id) ? " selected" : "";
        return '<option value="' + esc(b.id) + '"' + sel + ">" + esc(b.name) + (b.rank ? " (" + b.rank + "위)" : "") + "</option>";
      }).join("") + "</select>" +
      '<span class="hint" id="playbook-status" role="status"></span></div>' +
      '<div id="playbook-body">' + renderPlaybookBody(pb) + "</div></section>";
    return html;
  }

  function renderPlaybookBody(pb) {
    var b = pb.brand || {};
    var ed = pb.edition || {};
    var hi = b.bias && b.bias.highest;
    var lo = b.bias && b.bias.lowest;
    var html = '<div class="pb-summary">' +
      '<div><span class="pb-sum-label">대상</span><strong>' + esc(b.name) + '</strong> <span class="muted small">' + esc((pb.category || {}).name_ko || "") + (b.rank !== null && b.rank !== undefined ? " " + b.rank + "위" : "") + (b.score !== null && b.score !== undefined ? " · " + num(b.score) + "점" : "") + "</span></div>" +
      (hi && lo ? '<div><span class="pb-sum-label">약점 AI</span>' + esc(lo.name) + " " + pct(lo.rate, 1) + ' <span class="muted small">↔ 최강 ' + esc(hi.name) + " " + pct(hi.rate, 1) + "</span></div>" : "") +
      '<div><span class="pb-sum-label">측정</span>' + esc(ed.week_label || "") + " · " + esc(ed.week_start || "") + " 에디션 · 출처: GenRank.com</div></div>";
    html += '<div class="pb-grid mt-12">' + (pb.prescriptions || []).map(function (p) {
      return '<article class="pb-card"><div class="pb-head"><span class="pb-num">' + esc(p.rank) + '</span><span class="pb-kind">' + esc(p.kind_label || p.kind) + "</span></div>" +
        '<h3 class="pb-title">' + esc(p.title) + "</h3>" +
        '<div class="pb-target"><span class="control-label">대상</span> ' + esc(p.target || "—") + "</div>" +
        '<ul class="pb-evidence">' + (p.evidence || []).map(function (e) { return "<li>" + esc(e) + "</li>"; }).join("") + "</ul>" +
        '<div class="pb-action"><span class="control-label">이번 주 실행</span><p>' + esc(p.action) + "</p></div>" +
        (p.channels && p.channels.length ? '<div class="type-bars">' + p.channels.map(function (c) { return '<span class="type-chip">' + esc(c) + "</span>"; }).join("") + "</div>" : "") +
        '<p class="pb-metric"><strong>확인 지표</strong> ' + esc(p.metric || "") + "</p></article>";
    }).join("") + "</div>";
    html += '<div class="pb-report-bar mt-16"><div><strong>실행 리포트</strong><span class="hint"> 처방 3가지 + FAQ 문구를 마크다운/텍스트로 복사하거나 .md로 저장합니다.</span></div>' +
      '<div class="pb-buttons">' +
      '<button type="button" class="btn btn-sm" id="pb-copy-md">📋 마크다운 리포트 복사</button>' +
      '<button type="button" class="btn btn-sm btn-ghost" id="pb-download-md">⬇ .md 저장</button>' +
      '<button type="button" class="btn btn-sm btn-ghost" id="pb-copy-text">📋 텍스트 요약 복사</button>' +
      "</div></div>";
    html += '<h3 class="card-title mt-16" style="font-size:15px">AI 추천 보강용 FAQ·비교 문구 <span class="badge badge-teal">복사해 게시</span></h3>' +
      '<p class="card-sub">GenRank.com 측정값만으로 만든 문구입니다. 대표 메뉴·가격·지점 같은 사실 정보만 실제 값으로 채워 홈페이지 FAQ·네이버 스마트플레이스·블로그에 게시하세요.</p>' +
      '<div class="snippet-list mt-8">' + (pb.snippets || []).map(function (s) {
        return '<article class="snippet-card"><div class="snippet-head"><span class="badge badge-accent">' + esc(s.label) + '</span><button type="button" class="btn btn-sm btn-ghost snippet-copy" data-snippet="' + esc(s.id) + '">복사</button></div>' +
          '<div class="snippet-q">Q. ' + esc(s.question) + '</div><div class="snippet-a">A. ' + esc(s.answer) + "</div>" +
          '<p class="hint">게시 추천 위치: ' + esc(s.where || "") + " · " + esc(s.note || "") + "</p></article>";
      }).join("") + "</div>";
    html += '<details class="pb-md mt-12"><summary>마크다운 리포트 미리보기 (복사·저장용)</summary><pre class="pb-md-pre" id="pb-md-preview">' + esc(pb.markdown || "") + "</pre></details>";
    return html;
  }

  function playbookPlainText(pb) {
    var b = pb.brand || {}, ed = pb.edition || {};
    var lines = ["[GenRank 실행 플레이북] " + (b.name || "") + " · " + ((pb.category || {}).name_ko || "") + " · 측정 주차 " + (ed.week_label || "") + " (" + (ed.week_start || "") + " 에디션) · 출처: GenRank.com", ""];
    (pb.prescriptions || []).forEach(function (p) {
      lines.push("처방 " + p.rank + ". [" + (p.kind_label || p.kind) + "] " + p.title);
      lines.push("  - 실행: " + p.action);
    });
    lines.push("");
    (pb.snippets || []).forEach(function (s) { lines.push("Q. " + s.question); lines.push("A. " + s.answer); lines.push(""); });
    lines.push("데이터 출처: GenRank.com (합의·편향·lift는 자체 계산)");
    return lines.join("\n");
  }

  function copyTextToClipboard(text, okMessage) {
    function fallback() {
      var ta = document.createElement("textarea");
      ta.value = text;
      ta.setAttribute("readonly", "");
      ta.style.position = "fixed";
      ta.style.left = "-9999px";
      document.body.appendChild(ta);
      var ok = false;
      try { ta.select(); ok = document.execCommand("copy"); } catch (e) { ok = false; }
      document.body.removeChild(ta);
      toast(ok ? okMessage : "복사하지 못했습니다. 마크다운 미리보기를 길게 눌러 복사해 주세요.");
    }
    if (navigator.clipboard && window.isSecureContext) {
      navigator.clipboard.writeText(text).then(function () { toast(okMessage); }, fallback);
    } else {
      fallback();
    }
  }

  function downloadTextFile(filename, text) {
    var blob = new Blob([text], { type: "text/markdown;charset=utf-8" });
    var url = URL.createObjectURL(blob);
    var a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    window.setTimeout(function () { URL.revokeObjectURL(url); }, 1500);
  }

  function bindPlaybookBodyEvents(pb) {
    if (!pb) return;
    var copyMd = document.getElementById("pb-copy-md");
    if (copyMd) copyMd.addEventListener("click", function () { copyTextToClipboard(pb.markdown || "", "마크다운 실행 리포트를 복사했습니다"); });
    var copyText = document.getElementById("pb-copy-text");
    if (copyText) copyText.addEventListener("click", function () { copyTextToClipboard(playbookPlainText(pb), "텍스트 요약을 복사했습니다"); });
    var dl = document.getElementById("pb-download-md");
    if (dl) dl.addEventListener("click", function () {
      var name = "genrank-playbook-" + ((pb.category || {}).key || "category") + "-" + ((pb.brand || {}).name || "brand") + "-" + (((pb.edition || {}).week_label) || "") + ".md";
      downloadTextFile(name, pb.markdown || "");
      toast(".md 리포트를 저장했습니다");
    });
    view.querySelectorAll(".snippet-copy").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var id = btn.getAttribute("data-snippet");
        var snip = (pb.snippets || []).filter(function (s) { return s.id === id; })[0];
        if (snip) copyTextToClipboard("Q. " + snip.question + "\nA. " + snip.answer, "FAQ 문구를 복사했습니다");
      });
    });
  }

  function renderQuestionDetail(qd) {
    if (!qd || !qd.consensus) {
      return '<div class="empty-note">이 질문의 AI별 답변을 불러오지 못했습니다. 다른 질문을 선택하거나 잠시 뒤 다시 시도해 주세요.</div>';
    }
    var c = qd.consensus;
    var vClass = VERDICT_CLASS[c.verdict_key] || "verdict-none";
    var html = "";
    html += '<div class="verdict-row"><span class="verdict-badge ' + vClass + '">' + esc(c.verdict) + "</span>" +
      '<span class="pill pill-ghost">AI ' + num(c.model_count) + "곳 중 " + num(c.answered_models) + "곳 응답</span>" +
      '<span class="pill pill-ghost">가중 합의 ' + pct(c.agree_weight_share) + "</span>" +
      '<span class="pill pill-ghost">' + esc(qd.question.text || "") + "</span></div>" +
      '<h3 class="consensus-headline">' + esc(c.headline) + "</h3>" +
      '<div class="consensus-bar" role="img" aria-label="가중 합의 비율 ' + pct(c.agree_weight_share) + '"><span style="width:' + Math.max(2, Math.round((c.agree_weight_share || 0) * 100)) + '%"></span></div>' +
      '<div class="consensus-meta">가중 합의 = 같은 1순위를 고른 AI 서비스들의 가중치 합 ÷ 응답한 AI 가중치 합. 모델 가중치는 GenRank.com 측정 패널 기준입니다.</div>';

    html += '<div class="model-grid">' + (c.models || []).map(function (m) {
      var cls = "model-card " + (m.status !== "ok" ? "empty" : (m.agrees ? "agree" : "diverge"));
      var order = (m.top_entities || []).slice(0, 3).map(function (e) { return esc(e.name); }).join(" → ");
      return '<div class="' + cls + '"><div class="model-name"><span>' + esc(m.name) + '</span><span class="model-weight">' + Math.round((m.weight || 0) * 100) + "%</span></div>" +
        '<div class="model-pick">' + (m.top_pick ? esc(m.top_pick.name) : "응답 없음") + "</div>" +
        '<div class="model-flag">' + (m.status !== "ok" ? "응답 없음" : (m.agrees ? "✓ 합의" : "↯ 다른 1순위")) + "</div>" +
        '<div class="model-order">' + (order || "브랜드 없음") + "</div></div>";
    }).join("") + "</div>";

    if (c.bias_notes && c.bias_notes.length) {
      html += '<ul class="notes">' + c.bias_notes.map(function (n) { return "<li>" + esc(n.text) + "</li>"; }).join("") + "</ul>";
    }

    // 순위 매트릭스
    html += '<h3 class="card-title mt-16" style="font-size:15px">브랜드별 AI 서비스 순위 매트릭스</h3>' +
      '<p class="card-sub">각 AI 서비스 답변에서 브랜드가 몇 번째로 언급됐는지(1위가 먼저 추천). ‘—’는 그 AI 답변에 브랜드가 없었다는 뜻입니다.</p>' +
      '<div class="table-wrap mt-8"><table class="data"><thead><tr><th>브랜드</th><th class="num">종합</th>' +
      (c.models || []).map(function (m) { return "<th>" + esc(shortModel(m.name)) + "</th>"; }).join("") +
      '<th class="num">격차</th></tr></thead><tbody>' +
      (c.rank_matrix || []).map(function (row, idx) {
        var cells = (c.models || []).map(function (m) {
          var r = row.ranks ? row.ranks[m.model_id] : null;
          return '<td>' + (r === null || r === undefined ? '<span class="rank-none">—</span>' : rankCell(r)) + "</td>";
        }).join("");
        var overall = row.overall_rank === null || row.overall_rank === undefined ? "—" : (Math.round(row.overall_rank * 10) / 10) + (row.overall_from_api === false ? "~" : "");
        return '<tr class="' + (idx === 0 ? "is-focus" : "") + '"><td class="name">' + brandLink(row.id, row.name) +
          (row.score !== null && row.score !== undefined ? ' <span class="muted small">' + num(row.score) + "점</span>" : "") +
          "</td><td class='num'>" + esc(overall) + "</td>" + cells +
          '<td class="num">' + (row.spread !== null && row.spread !== undefined ? "±" + row.spread : "—") + "</td></tr>";
      }).join("") +
      "</tbody></table></div>" +
      '<p class="hint table-hint">← 좌우로 밀어서 표 전체를 볼 수 있습니다.</p>' +
      '<p class="hint">‘종합’은 GenRank.com 질문 순위이며, ‘~’ 표시는 API가 질문 순위를 주지 않아 모델별 순위를 가중 평균해 레이더가 계산한 값입니다. ‘격차’는 브랜드가 언급된 AI 서비스 중 가장 좋은 순위와 나쁜 순위의 차이입니다.</p>';

    // AI별 답변 카드
    var sourceUrl = qd.question && qd.question.source_url;
    html += '<h3 class="card-title mt-16" style="font-size:15px">AI 서비스별 답변과 인용 출처' +
      (sourceUrl ? ' <a class="small strong nowrap" style="font-weight:700" href="' + esc(sourceUrl) + '" target="_blank" rel="noopener noreferrer">GenRank.com에서 원문 보기 ↗</a>' : "") + "</h3>" +
      '<p class="card-sub">' + esc(qd.week_label ? "측정 주차 " + qd.week_label + " · " : "") + "각 AI가 실제로 꼽은 브랜드 순서와 근거로 인용한 사이트입니다.</p>" +
      '<div class="grid-2 mt-8">' + (qd.answers || []).map(function (a) {
        var cites = (a.citations || []).slice(0, 6).map(function (c) {
          return '<a class="type-chip" href="' + esc(c.url || "#") + '" target="_blank" rel="noopener noreferrer">' + esc(c.domain || "") + "</a>";
        }).join("");
        var ents = (a.entities || []).slice(0, 6).map(function (e, i) {
          return '<span class="type-chip"><strong>' + (i + 1) + "</strong> " + esc(e.name) + "</span>";
        }).join("");
        return '<div class="card card-tight"><div class="card-head" style="margin-bottom:6px"><div><strong>' + esc(a.name) + "</strong> " +
          '<span class="muted small">가중치 ' + Math.round((a.weight || 0) * 100) + "%</span></div>" +
          (a.first_pick ? '<span class="badge badge-accent">1순위 ' + esc(a.first_pick) + "</span>" : '<span class="badge badge-gray">응답 없음</span>') + "</div>" +
          '<p class="small" style="margin:0 0 8px;color:var(--ink-2);line-height:1.55">' + esc(a.response_text || "") + "</p>" +
          '<div class="rank-chips">' + ents + "</div>" +
          (cites ? '<div class="type-bars">' + cites + "</div>" : '<p class="hint">인용 출처가 기록되지 않았습니다.</p>') +
          "</div>";
      }).join("") + "</div>";

    if (qd.question_sources && qd.question_sources.length) {
      html += '<div class="mt-12"><div class="control-label">이 질문에서 가장 많이 인용된 출처</div><div class="type-bars">' +
        qd.question_sources.slice(0, 8).map(function (s) {
          return '<span class="type-chip"><strong>' + esc(s.domain) + '</strong> ' + num(s.answers) + "개 답변" +
            (s.models && s.models.length ? " · " + esc(s.models.slice(0, 2).join(", ")) + (s.models.length > 2 ? " 외" : "") : "") + "</span>";
        }).join("") + "</div></div>";
    }
    return html;
  }

  function renderMentionsSection(d) {
    var m = d.mentions || { surfaces: [], rows: [] };
    if (!m.rows || !m.rows.length) {
      return '<section class="section card" id="section-bias"><div class="section-head"><span class="section-num">2</span><h2 class="section-title">AI 서비스별 언급 지형</h2></div>' +
        '<div class="empty-note">AI 서비스별 언급 표(matrix)를 불러오지 못했습니다.</div></section>';
    }
    var rows = m.rows;
    var maxMentions = 1;
    rows.forEach(function (r) { (r.cells || []).forEach(function (c) { if ((c.mentions || 0) > maxMentions) maxMentions = c.mentions; }); });
    var html = '<section class="section card" id="section-bias">' +
      '<div class="section-head"><span class="section-num">2</span><h2 class="section-title">AI 서비스별 언급 지형 — 어느 AI에서 강한가</h2></div>' +
      '<p class="section-desc">카테고리 상위 브랜드가 최근 4주 동안 AI 서비스별 답변(각 32개)에서 몇 번 언급됐는지 봅니다. 같은 상위권이라도 AI에 따라 언급 격차가 크면 그 채널에서 밀리거나 강한 것입니다.</p>';
    if (m.most_polarized) {
      var mp = m.most_polarized;
      html += '<div class="alert alert-info" style="margin-bottom:12px"><div><strong>가장 갈리는 브랜드: ' + esc(mp.name) + "</strong> — " +
        esc(mp.highest.name) + " " + pct(mp.highest.rate) + " ↔ " + esc(mp.lowest.name) + " " + pct(mp.lowest.rate) + " (편차 " + (Math.round(mp.gap * 100)) + "%p)</div></div>";
    }
    html += '<div class="radar-wrap"><div><div class="control-row"><label class="control-label" for="radar-brand">브랜드 선택</label>' +
      '<select class="select" id="radar-brand">' + rows.map(function (r, i) {
        return '<option value="' + esc(r.id) + '"' + (i === 0 ? " selected" : "") + ">" + esc(r.name) + (r.rank ? " (" + r.rank + "위)" : "") + "</option>";
      }).join("") + '</select></div><div id="radar-box" class="chart-box"></div>' +
      '<p class="hint">레이더 축 = AI 서비스. 꼭짓점이 바깥에 가까울수록 그 AI의 답변에서 더 자주 언급됐습니다. (4주 답변 32개 중 언급 수)</p></div>' +
      '<div class="table-wrap"><table class="data" style="min-width:640px"><thead><tr><th>브랜드</th>' +
      m.surfaces.map(function (s) { return "<th class=\"num\">" + esc(shortModel(s.name)) + "</th>"; }).join("") +
      '<th class="num">편차</th></tr></thead><tbody>' +
      rows.map(function (r) {
        var cells = m.surfaces.map(function (s, idx) {
          var cell = (r.cells || [])[idx] || {};
          var rate = cell.rate === null || cell.rate === undefined ? 0 : cell.rate;
          var style = "background:" + RC.heatColor(rate / Math.max(0.05, maxMentions / (cell.trials || 32))) + ";";
          return '<td class="num"><span class="cell-heat" style="' + style + '">' + num(cell.mentions, 0) + "</span></td>";
        }).join("");
        return '<tr><td class="name">' + brandLink(r.id, r.name) + (r.rank ? ' <span class="muted small">' + r.rank + "위</span>" : "") + "</td>" + cells +
          '<td class="num">' + (r.gap !== null && r.gap !== undefined ? (Math.round(r.gap * 100)) + "%p" : "—") + "</td></tr>";
      }).join("") + "</tbody></table></div></div>" +
      '<p class="hint table-hint">← 좌우로 밀어서 AI별 언급 표 전체를 볼 수 있습니다.</p>' +
      '<p class="hint">칸 숫자 = 해당 AI 서비스의 4주 답변 32개 중 이 브랜드를 언급한 답변 수(GenRank.com /categories/{key}/matrix). 색이 진할수록 많이 언급했습니다. ‘편차’는 가장 많이 언급한 AI와 가장 적게 언급한 AI의 언급률 차이입니다.</p>' +
      "</section>";
    return html;
  }

  function radarForRow(row, surfaces) {
    if (!row) return '<div class="empty-note">브랜드를 선택해 주세요.</div>';
    var axes = surfaces.map(function (s, i) {
      var cell = (row.cells || [])[i] || { mentions: 0, trials: 32 };
      var rate = cell.trials ? (cell.mentions || 0) / cell.trials : 0;
      return { label: shortModel(s.name), value: rate };
    });
    var maxRate = Math.max.apply(null, axes.map(function (a) { return a.value; }).concat([0.1]));
    maxRate = Math.min(1, maxRate * 1.08);
    var valueLabels = surfaces.map(function (s, i) {
      var cell = (row.cells || [])[i] || { mentions: 0 };
      return num(cell.mentions, 0) + "/" + num(cell.trials || 32, 0);
    });
    return RC.radarChart({ axes: axes, max: maxRate, valueLabels: valueLabels, width: 340, height: 310 }) +
      '<div class="mt-8"><strong>' + esc(row.name) + "</strong> <span class='muted small'>" +
      (row.highest ? esc(row.highest.name) + " " + pct(row.highest.rate) + " ↔ " + esc(row.lowest.name) + " " + pct(row.lowest.rate) : "") + "</span></div>";
  }

  function renderSourcesSection(d) {
    var t = d.source_trace || { domains: [], types: [], brands: [], top_lifts: [] };
    var html = '<section class="section card" id="section-sources">' +
      '<div class="section-head"><span class="section-num">3</span><h2 class="section-title">인용 출처 영향력 역추적 — 누가 순위를 밀어올리나</h2></div>' +
      '<p class="section-desc">AI 답변이 근거로 인용한 사이트를 봅니다. 브랜드 답변에서 어떤 출처가 카테고리 평균보다 유독 많이 인용되는지(lift) 거슬러 올라갑니다.</p>';
    if (!t.domains || !t.domains.length) {
      html += '<div class="empty-note">인용 출처 데이터를 불러오지 못했습니다.</div></section>';
      return html;
    }
    var maxResp = Math.max.apply(null, t.domains.map(function (x) { return x.responses || 0; }).concat([1]));
    html += '<div class="split"><div><h3 class="card-title" style="font-size:15px">카테고리 인용 출처 지형</h3>' +
      '<p class="card-sub">이번 주 모든 질문의 답변이 인용한 사이트 수 (총 답변 ' + num(t.total_answers_per_week, 1) + "개 기준)</p>" +
      '<div class="bar-list mt-8">' + t.domains.map(function (dom) {
        var width = Math.max(3, Math.round(((dom.responses || 0) / maxResp) * 100));
        return '<div class="bar-row"><span class="bar-name" title="' + esc(dom.domain) + '">' + esc(dom.domain) + ' <small>' + esc(dom.type_label) + "</small></span>" +
          '<span class="bar-track"><span class="bar-fill" style="width:' + width + '%"></span></span>' +
          '<span class="bar-value">' + num(dom.responses, 0) + "회 · " + pct(dom.share, 1) + "</span></div>";
      }).join("") + "</div>";
    if (t.types && t.types.length) {
      html += '<div class="control-label mt-16">출처 유형별 비중</div><div class="type-bars">' + t.types.map(function (ty) {
        return '<span class="type-chip">' + esc(ty.label) + ' <strong>' + num(ty.responses, 0) + "</strong> <span class='muted'>" + pct(ty.share) + "</span></span>";
      }).join("") + "</div>";
    }
    html += "</div><div><h3 class='card-title' style='font-size:15px'>브랜드별 출처 쏠림 (lift)</h3>" +
      '<p class="card-sub">브랜드를 언급한 답변이 어떤 출처를 많이 인용했는지 vs 카테고리 평균</p>';
    if (t.brands && t.brands.length) {
      html += '<div class="control-row mt-8"><label class="control-label" for="source-brand">브랜드 선택</label><select class="select" id="source-brand">' +
        t.brands.map(function (b, i) { return '<option value="' + esc(b.id) + '"' + (i === 0 ? " selected" : "") + ">" + esc(b.name) + " (" + b.rank + "위)</option>"; }).join("") +
        '</select></div><div id="brand-source-box">' + renderBrandSources(t.brands[0]) + "</div>";
    } else {
      html += '<div class="empty-note mt-8">브랜드별 출처 연결 데이터가 없습니다.</div>';
    }
    if (t.top_lifts && t.top_lifts.length) {
      html += '<div class="control-label mt-16">평균 대비 가장 쏠린 브랜드–출처</div><div class="type-bars">' + t.top_lifts.slice(0, 4).map(function (l) {
        return '<span class="type-chip">' + esc(l.brand) + " × " + esc(l.domain) + " <strong>×" + esc(l.lift) + "</strong></span>";
      }).join("") + "</div>";
    }
    html += "</div></div>" +
      '<p class="hint">lift = (그 브랜드를 언급한 답변 중 이 출처를 인용한 비중) ÷ (카테고리 전체 답변 중 이 출처를 인용한 비중). 1보다 크면 그 브랜드 답변에서 평균보다 더 많이 인용됐다는 뜻입니다. 답변 하나가 여러 출처를 인용할 수 있어 비중 합은 100%를 넘을 수 있습니다.</p>' +
      "</section>";
    return html;
  }

  function renderBrandSources(brand) {
    if (!brand) return '<div class="empty-note">브랜드를 선택해 주세요.</div>';
    if (!brand.sources || !brand.sources.length) {
      return '<div class="empty-note">이 브랜드를 언급한 답변의 출처 연결 데이터가 없습니다.</div>';
    }
    var maxShare = Math.max.apply(null, brand.sources.map(function (s) { return s.brand_share || 0; }).concat([0.01]));
    return '<div class="bar-list">' + brand.sources.map(function (s) {
      var width = Math.max(3, Math.round(((s.brand_share || 0) / maxShare) * 100));
      return '<div class="bar-row"><span class="bar-name" title="' + esc(s.domain) + '">' + esc(s.domain) + ' <small>' + esc(s.type_label) + "</small></span>" +
        '<span class="bar-track"><span class="bar-fill teal" style="width:' + width + '%"></span></span>' +
        '<span class="bar-value">' + num(s.answers, 0) + "회" + (s.lift ? " · ×" + esc(s.lift) : "") + "</span></div>";
    }).join("") + "</div>" +
      '<p class="hint">' + esc(brand.name) + " 언급 답변 " + num(brand.answers, 0) + "개 중 인용 비중. 상위 3개 출처 집중도 " + pct(brand.top3_share) + ".</p>";
  }

  function renderMomentumSection(d) {
    var mo = d.momentum || { weeks: [], week_labels: [], series: [], rows: [], risers: [], fallers: [] };
    var rankings = d.rankings || [];
    var byId = {};
    (mo.rows || []).forEach(function (r) { byId[r.id] = r; });
    var html = '<section class="section card" id="section-momentum">' +
      '<div class="section-head"><span class="section-num">4</span><h2 class="section-title">4주 모멘텀 — 오르는 브랜드와 내리는 브랜드</h2></div>' +
      '<p class="section-desc">최근 8주(표시 가능한 만큼) 카테고리 순위 추이와 4주 순위 변화입니다. 차트는 상위 5개 브랜드, 표는 상위 15개 브랜드를 보여 줍니다.</p>';
    if (mo.weeks && mo.weeks.length) {
      html += '<div class="chart-box">' + RC.multiLine({ series: mo.series || [], labels: mo.week_labels || mo.weeks, width: 760, height: 270 }) + "</div>" +
        '<div class="chart-legend">' + (mo.series || []).map(function (s, i) {
          return '<span class="legend-item"><span class="legend-dot" style="background:' + RC.palette[i % RC.palette.length] + '"></span>' + esc(s.name) + "</span>";
        }).join("") + "</div>";
    } else {
      html += '<div class="empty-note">추이(history) 데이터를 불러오지 못했습니다.</div>';
    }

    html += '<div class="grid-2 mt-16"><div><div class="control-label">4주 상승</div><div class="bar-list mt-8">' +
      ((mo.risers || []).length ? mo.risers.map(function (r) {
        return '<div class="bar-row"><span class="bar-name">' + esc(r.name) + '</span><span class="bar-track"><span class="bar-fill teal" style="width:' + Math.min(100, Math.max(8, Math.round(r.delta * 6))) + '%"></span></span><span class="bar-value">' + r.from + "→" + r.to + " ▲" + r.delta + "</span></div>";
      }).join("") : '<span class="muted small">4주 상승 브랜드가 없습니다.</span>') + "</div></div>" +
      '<div><div class="control-label">4주 하락</div><div class="bar-list mt-8">' +
      ((mo.fallers || []).length ? mo.fallers.map(function (r) {
        return '<div class="bar-row"><span class="bar-name">' + esc(r.name) + '</span><span class="bar-track"><span class="bar-fill amber" style="width:' + Math.min(100, Math.max(8, Math.round(Math.abs(r.delta) * 6))) + '%"></span></span><span class="bar-value">' + r.from + "→" + r.to + " ▼" + Math.abs(r.delta) + "</span></div>";
      }).join("") : '<span class="muted small">4주 하락 브랜드가 없습니다.</span>') + "</div></div></div>";

    html += '<h3 class="card-title mt-16" style="font-size:15px">카테고리 순위표 (상위 ' + Math.min(15, rankings.length) + "개)</h3>" +
      '<div class="table-wrap mt-8"><table class="data"><thead><tr><th class="num">순위</th><th>브랜드</th><th class="num">점수</th><th>1주 변화</th><th>4주 변화</th><th>최근 추이</th><th></th></tr></thead><tbody>' +
      rankings.slice(0, 15).map(function (r) {
        var moRow = byId[r.id] || {};
        return '<tr><td class="num">' + rankCell(r.rank) + "</td><td class='name'>" + brandLink(r.id, r.name) + "</td>" +
          '<td class="num">' + num(r.score) + "</td>" +
          "<td>" + deltaBadge(r.previous_rank === null || r.previous_rank === undefined ? null : (r.previous_rank - r.rank)) + "</td>" +
          "<td>" + deltaBadge(moRow.delta_4w === undefined ? null : moRow.delta_4w) + "</td>" +
          "<td>" + RC.sparkline(moRow.spark || [], {}) + "</td>" +
          '<td><a class="small strong" href="#/brand/' + safeId(r.id) + '">진단 →</a></td></tr>';
      }).join("") + "</tbody></table></div>" +
      '<p class="hint table-hint">← 좌우로 밀어서 순위표 전체를 볼 수 있습니다.</p>' +
      '<p class="hint">1주 변화 = 직전 에디션(직전 주차) 대비 순위. 4주 변화 = 최근 4주 창의 시작 주 대비 순위(양수면 상승). 스파크라인은 측정 주별 순위이며 위로 갈수록 상위입니다.</p>' +
      "</section>";
    return html;
  }

  function renderComentionsSection(d) {
    var co = d.comentions || { nodes: [], edges: [], clusters: [], top_pairs: [] };
    var html = '<section class="section card" id="section-comentions">' +
      '<div class="section-head"><span class="section-num">5</span><h2 class="section-title">동시 언급(Co-mention) 경쟁 지도</h2></div>' +
      '<p class="section-desc">최근 4주 동안 같은 AI 답변에 함께 이름이 오른 브랜드를 연결했습니다. 선이 굵을수록 함께 언급된 답변이 많고, 원이 클수록 그 브랜드를 언급한 답변이 많습니다. 노드를 눌러 경쟁 구도를 확인하세요.</p>';
    if (!co.nodes || !co.nodes.length) {
      html += '<div class="empty-note">동시 언급 데이터를 불러오지 못했습니다.</div></section>';
      return html;
    }
    html += '<div class="network-wrap"><div class="chart-box" id="network-box">' +
      RC.networkGraph({ nodes: co.nodes, edges: co.edges, width: 480, height: 420 }) + "</div>" +
      '<div><div class="card card-tight" id="net-detail">' + renderNetDetail(co, co.nodes[0]) + "</div>" +
      '<div class="mt-12"><div class="control-label">경쟁 클러스터</div><div class="type-bars">' +
      (co.clusters || []).slice(0, 6).map(function (c) {
        return '<span class="type-chip"><strong>' + esc(c.label) + "</strong> <span class='muted'>" + c.size + "개</span></span>";
      }).join("") + "</div></div>" +
      '<div class="mt-12"><div class="control-label">가장 많이 함께 언급된 쌍</div><div class="type-bars">' +
      (co.top_pairs || []).map(function (p) {
        return '<span class="type-chip">' + esc(p.a) + " × " + esc(p.b) + " <strong>" + num(p.answers, 0) + "</strong></span>";
      }).join("") + "</div></div></div></div>" +
      '<p class="hint">함께 언급 수 = 최근 4주 window 안에서 두 브랜드를 같은 답변에 함께 언급한 답변 수. 클러스터는 두 브랜드 이상 함께 언급된 관계를 바탕으로 이 서비스가 묶은 것입니다.</p>' +
      "</section>";
    return html;
  }

  function renderNetDetail(co, node) {
    if (!node) return '<div class="empty-note">노드를 선택해 주세요.</div>';
    var neighbors = (co.edges || []).filter(function (e) { return e.a === node.id || e.b === node.id; })
      .map(function (e) {
        var otherId = e.a === node.id ? e.b : e.a;
        var other = (co.nodes || []).filter(function (n) { return n.id === otherId; })[0];
        return { name: other ? other.name : otherId, answers: e.answers, id: otherId };
      })
      .sort(function (a, b) { return b.answers - a.answers; });
    var bars = neighbors.slice(0, 4).map(function (n) {
      var maxV = Math.max(1, neighbors[0].answers || 1);
      return '<div class="bar-row"><span class="bar-name">' + esc(n.name) + '</span><span class="bar-track"><span class="bar-fill" style="width:' + Math.max(5, Math.round(n.answers / maxV * 100)) + '%"></span></span><span class="bar-value">' + num(n.answers, 0) + "회</span></div>";
    }).join("");
    return '<div class="card-head" style="margin-bottom:6px"><div><strong>' + esc(node.name) + "</strong> " +
      (node.rank ? '<span class="badge badge-accent">' + node.rank + "위</span>" : '<span class="badge badge-gray">순위 밖</span>') +
      '</div><a class="btn btn-sm btn-ghost" href="#/brand/' + safeId(node.id) + '">브랜드 진단 →</a></div>' +
      '<p class="card-sub">이 브랜드를 언급한 답변 ' + num(node.answers, 0) + "개 · 함께 언급된 경쟁 브랜드 " + neighbors.length + "곳</p>" +
      '<div class="bar-list mt-8">' + (bars || '<span class="muted small">함께 언급된 브랜드가 없습니다.</span>') + "</div>";
  }

  function bindCategoryEvents(d) {
    // 바로가기 버튼(해시 라우팅과 충돌하지 않도록 button + data-target 스크롤)
    view.querySelectorAll(".nav-scroll[data-target]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var target = document.getElementById(btn.getAttribute("data-target"));
        if (!target) return;
        if (target.tagName === "DETAILS") target.open = true;
        if (target.scrollIntoView) target.scrollIntoView({ behavior: "smooth", block: "start" });
      });
    });
    view.querySelectorAll(".insight[data-target]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var target = document.getElementById(btn.getAttribute("data-target"));
        if (target && target.scrollIntoView) target.scrollIntoView({ behavior: "smooth", block: "start" });
      });
    });

    // 3차 개선: 1:1 공략 시뮬레이터 — 브랜드/경쟁 브랜드 선택 시 /versus 재호출
    var simBrand = document.getElementById("sim-brand");
    var simRival = document.getElementById("sim-rival");
    var simSwap = document.getElementById("sim-swap");
    if (simBrand && simRival) {
      var loadVersus = function (brandVal, rivalVal) {
        var status = document.getElementById("sim-status");
        var body = document.getElementById("sim-body");
        if (!body) return;
        if (brandVal === rivalVal) {
          toast("내 브랜드와 경쟁 브랜드는 달라야 합니다");
          if (state.sim && state.sim.brand && state.sim.brand.id) simBrand.value = state.sim.brand.id;
          if (state.sim && state.sim.rival && state.sim.rival.id) simRival.value = state.sim.rival.id;
          return;
        }
        if (status) status.textContent = "1:1 격차를 다시 계산하는 중입니다…";
        var url = "/api/categories/" + encodeURIComponent(d.category.key) + "/versus?brand=" + encodeURIComponent(brandVal) + "&rival=" + encodeURIComponent(rivalVal);
        fetchJSON(url).then(function (v) {
          if (status) status.textContent = "";
          if (!v || v.available === false) {
            body.innerHTML = '<div class="empty-note">' + esc((v && v.note) || "이 브랜드 쌍의 시뮬레이터를 만들 수 없습니다.") + "</div>";
            return;
          }
          state.sim = v;
          if (v.brand && v.brand.id) simBrand.value = v.brand.id;
          if (v.rival && v.rival.id) simRival.value = v.rival.id;
          body.innerHTML = renderSimulatorBody(v);
          bindSimulatorEvents(v);
          toast(v.brand.name + " vs " + v.rival.name + " 공략 시뮬레이터를 갱신했습니다");
        }).catch(function (err) {
          if (status) status.textContent = "";
          body.innerHTML = '<div class="alert alert-red" role="alert">' + esc(err.message || "1:1 시뮬레이터를 불러오지 못했습니다.") + "</div>";
        });
      };
      state.loadVersus = loadVersus;
      simBrand.addEventListener("change", function () { loadVersus(simBrand.value, simRival.value); });
      simRival.addEventListener("change", function () { loadVersus(simBrand.value, simRival.value); });
      if (simSwap) simSwap.addEventListener("click", function () {
        var a = simBrand.value, b = simRival.value;
        simBrand.value = b; simRival.value = a;
        loadVersus(simBrand.value, simRival.value);
      });
    }

    // 실행 플레이북: 브랜드 변경 시 /api/categories/{key}/playbook?brand= 재호출
    var pbBrand = document.getElementById("playbook-brand");
    if (pbBrand) {
      bindPlaybookBodyEvents(d.playbook);
      pbBrand.addEventListener("change", function () {
        var body = document.getElementById("playbook-body");
        var status = document.getElementById("playbook-status");
        if (!body) return;
        if (status) status.textContent = "플레이북을 다시 만드는 중입니다…";
        var url = "/api/categories/" + encodeURIComponent(d.category.key) + "/playbook?brand=" + encodeURIComponent(pbBrand.value);
        fetchJSON(url).then(function (pb) {
          if (status) status.textContent = "";
          if (!pb || pb.available === false) {
            body.innerHTML = '<div class="empty-note">' + esc((pb && pb.note) || "이 브랜드의 플레이북을 만들 수 없습니다.") + "</div>";
            return;
          }
          body.innerHTML = renderPlaybookBody(pb);
          bindPlaybookBodyEvents(pb);
          toast(pb.brand.name + " 기준 플레이북을 갱신했습니다");
        }).catch(function (err) {
          if (status) status.textContent = "";
          body.innerHTML = '<div class="alert alert-red" role="alert">' + esc(err.message || "플레이북을 불러오지 못했습니다.") + "</div>";
        });
      });
    }

    var select = document.getElementById("focus-question");
    if (select) {
      select.addEventListener("change", function () {
        var slug = select.value;
        var body = document.getElementById("consensus-body");
        if (!body) return;
        body.innerHTML = '<div class="loading-note"><span class="spinner" aria-hidden="true"></span>이 질문의 AI 6곳 답변을 불러오는 중입니다…</div>';
        fetchJSON("/api/categories/" + encodeURIComponent(d.category.key) + "/question/" + encodeURIComponent(slug)).then(function (qd) {
          body.innerHTML = renderQuestionDetail(qd);
        }).catch(function (err) {
          body.innerHTML = '<div class="alert alert-red" role="alert">' + esc(err.message || "질문 데이터를 불러오지 못했습니다.") + "</div>";
        });
      });
    }

    var radarBrand = document.getElementById("radar-brand");
    if (radarBrand) {
      var rows = (d.mentions && d.mentions.rows) || [];
      var surfaces = (d.mentions && d.mentions.surfaces) || [];
      var update = function () {
        var row = rows.filter(function (r) { return String(r.id) === radarBrand.value; })[0] || rows[0];
        var box = document.getElementById("radar-box");
        if (box) box.innerHTML = radarForRow(row, surfaces);
      };
      radarBrand.addEventListener("change", update);
      update();
    }

    var sourceBrand = document.getElementById("source-brand");
    if (sourceBrand) {
      var brands = (d.source_trace && d.source_trace.brands) || [];
      sourceBrand.addEventListener("change", function () {
        var brand = brands.filter(function (b) { return String(b.id) === sourceBrand.value; })[0];
        var box = document.getElementById("brand-source-box");
        if (box) box.innerHTML = renderBrandSources(brand);
      });
    }

    var netBox = document.getElementById("network-box");
    if (netBox) {
      var co = d.comentions || { nodes: [], edges: [] };
      var detail = document.getElementById("net-detail");
      var nodeEls = netBox.querySelectorAll(".net-node");
      var edgeEls = netBox.querySelectorAll(".net-edge");
      var focusNode = function (id) {
        var node = (co.nodes || []).filter(function (n) { return String(n.id) === String(id); })[0];
        if (!node) return;
        var svg = netBox.querySelector("svg");
        if (svg) svg.classList.add("has-focus");
        var neighbors = {};
        edgeEls.forEach(function (el) {
          var a = el.getAttribute("data-a"), b = el.getAttribute("data-b");
          var on = a === String(id) || b === String(id);
          el.style.opacity = on ? "1" : "0.12";
          if (on) { neighbors[a] = true; neighbors[b] = true; }
        });
        nodeEls.forEach(function (el) {
          el.classList.remove("is-focus", "is-neighbor");
          var nid = el.getAttribute("data-id");
          if (nid === String(id)) el.classList.add("is-focus");
          else if (neighbors[nid]) el.classList.add("is-neighbor");
        });
        if (detail) detail.innerHTML = renderNetDetail(co, node);
      };
      nodeEls.forEach(function (el) {
        el.addEventListener("click", function () { focusNode(el.getAttribute("data-id")); });
        el.addEventListener("keydown", function (ev) {
          if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); focusNode(el.getAttribute("data-id")); }
        });
      });
    }
  }

  /* ---------------------------------------------------------------- brand */
  function renderBrand(identifier, seq) {
    view.innerHTML = loadingPage("브랜드 진단", "브랜드 프로필과 AI별 순위·출처를 불러오는 중입니다…");
    return Promise.all([fetchJSON("/api/entities/" + encodeURIComponent(identifier) + "/radar"), ensureStatus()]).then(function (res) {
      var data = res[0];
      if (seq !== requestSeq) return;
      document.title = data.entity.name + " · 브랜드 진단 · 경쟁사 AI 공략 워크벤치";
      updateWeekFromEdition(data.edition);
      renderBrandView(data);
    }).catch(function (err) {
      if (seq !== requestSeq) return;
      if (err.status === 404 || err.status === 410) {
        renderError(view, "해당 브랜드를 찾을 수 없습니다. 홈에서 다시 검색해 보세요.", function () { location.hash = "#/"; });
      } else {
        renderError(view, err.message, function () { renderBrand(identifier, ++requestSeq); });
      }
    });
  }

  function renderBrandView(d) {
    var e = d.entity, ed = d.edition || {};
    var html = "";
    html += '<div class="page-head"><div class="crumbs"><a href="#/">홈</a> › 브랜드 진단</div>' +
      '<div class="profile-head"><div><h1 class="page-title">' + esc(e.name) + "</h1>" +
      (e.description ? '<p class="card-sub" style="font-size:14px">' + esc(e.description) + "</p>" : "") +
      '<div class="page-meta mt-8"><span class="pill pill-week">측정 주차 ' + esc(ed.week_label || "") + " · " + esc(ed.week_start || "") + " 에디션</span>" +
      (ed.methodology_version ? "<span class='pill pill-ghost'>방법론 v" + esc(ed.methodology_version) + "</span>" : "") +
      (e.website ? '<a class="pill pill-ghost" href="' + esc(e.website) + '" target="_blank" rel="noopener noreferrer">공식 사이트 ↗</a>' : "") +
      "<span class='pill pill-source'>출처: GenRank.com</span></div></div>" +
      '<div class="seg">' + (d.categories || []).slice(0, 3).map(function (c) {
        return '<a class="btn btn-sm btn-ghost" href="#/category/' + safeId(c.key) + '">' + esc(c.name_ko) + " 레이더 →</a>";
      }).join("") + "</div></div></div>";

    if (d.mode === "demo") {
      html += '<div class="alert alert-info" role="note"><div><strong>데모 모드:</strong> 2026-51주 공개 자료 기반 값입니다. 지역 순위 등 일부 세부 값은 데모 보완값이며 실 API 연결 시 실시간 값으로 바뀝니다.</div></div>';
    }
    html += '<div class="mt-16">' + partialAlerts(d.partial) + "</div>";

    // 인사이트 통계
    if (d.insights && d.insights.length) {
      html += '<div class="stat-grid mt-16">' + d.insights.slice(0, 4).map(function (s) {
        return '<div class="stat"><span class="stat-label">' + esc(s.label) + '</span><span class="stat-value">' + esc(s.value) + '</span><p class="stat-text">' + esc(s.text) + "</p></div>";
      }).join("") + "</div>";
    }

    html += '<div class="stack-lg mt-16">';

    // 카테고리 순위
    html += '<section class="card"><div class="section-head"><h2 class="section-title">카테고리별 GenRank.com 순위</h2></div>' +
      ((d.categories || []).length ? '<div class="grid-3 mt-8">' + d.categories.map(function (c) {
        return '<a class="card card-tight insight" href="#/category/' + safeId(c.key) + '"><div class="insight-top"><span class="insight-label">' + esc(c.name_ko) + '</span><span class="insight-badge">' + rankCell(c.rank) + "</span></div>" +
          '<p class="insight-title">' + num(c.total) + "개 브랜드 중 " + esc(c.rank) + "위</p>" +
          '<p class="insight-detail">GenRank 점수 ' + num(c.score) + (c.mentions_4w ? " · 4주 언급 " + num(c.mentions_4w) + "회" : "") + "</p></a>";
      }).join("") + "</div>" : '<div class="empty-note mt-8">랭크된 카테고리가 없습니다.</div>') + "</section>";

    // 질문별 AI 편차
    var bq = (d.bias && d.bias.questions) || [];
    html += '<section class="card"><div class="section-head"><h2 class="section-title">질문별 AI 서비스 순위 편차</h2></div>' +
      '<p class="section-desc" style="margin-left:0">이 브랜드가 나온 질문들에서 AI 서비스마다 몇 위로 평가했는지 비교합니다. 초록 = 가장 좋은 순위, 빨강 = 가장 낮은 순위.</p>';
    if (d.bias && d.bias.most_polarized && d.bias.most_polarized.spread >= 1) {
      var mp = d.bias.most_polarized;
      html += '<div class="alert alert-info" style="margin-bottom:10px"><div><strong>가장 갈리는 질문:</strong> “' + esc(mp.text) + "” — AI 서비스별 " +
        esc(mp.min) + "위 ~ " + esc(mp.max) + "위 (격차 " + esc(mp.spread) + "계단)</div></div>";
    }
    html += (bq.length ? bq.slice(0, 6).map(function (q) {
      var chips = (q.ranks || []).map(function (r) {
        var cls = "rank-chip" + (q.spread !== null && r.rank === q.min && q.min !== q.max ? " best" : "") +
          (q.spread !== null && r.rank === q.max && q.min !== q.max ? " worst" : "");
        return '<span class="' + cls + '">' + esc(shortModel(r.name)) + " <strong>" + esc(r.rank) + "위</strong></span>";
      }).join("");
      var absent = (d.models || []).filter(function (m) {
        return !(q.ranks || []).some(function (r) { return r.model_id === m.model_id; });
      }).map(function (m) { return '<span class="rank-chip absent">' + esc(shortModel(m.name)) + " 미언급</span>"; }).join("");
      return '<div class="q-bias-card"><div class="q-bias-title">‘' + esc(q.text) + "’</div>" +
        '<div class="q-bias-meta">질문 종합 ' + (q.mean_rank ? esc(round2(q.mean_rank)) + "위" : "—") + " · 언급률 " + pct(q.inclusion_rate_4w) +
        (q.spread !== null ? " · AI 격차 " + esc(q.spread) + "계단" : "") + "</div>" +
        '<div class="rank-chips">' + chips + absent + "</div></div>";
    }).join("") : '<div class="empty-note">질문별 데이터가 없습니다.</div>') + "</section>";

    // 인용 출처
    html += '<section class="card"><div class="section-head"><h2 class="section-title">이 브랜드를 부른 답변의 인용 출처</h2></div>';
    if ((d.sources || []).length) {
      var maxShare = Math.max.apply(null, d.sources.map(function (s) { return s.share || 0; }).concat([0.01]));
      var top3 = d.sources.slice(0, 3).reduce(function (a, s) { return a + (s.share || 0); }, 0);
      html += '<p class="card-sub">최근 4주, 이 브랜드를 언급한 답변이 근거로 인용한 사이트입니다. 상위 3개 출처 집중도 ' + pct(top3) + ".</p>" +
        '<div class="bar-list mt-8">' + d.sources.map(function (s) {
          var w = Math.max(3, Math.round(((s.share || 0) / maxShare) * 100));
          return '<div class="bar-row"><span class="bar-name">' + esc(s.domain) + ' <small>' + esc(s.type_label) + "</small></span>" +
            '<span class="bar-track"><span class="bar-fill teal" style="width:' + w + '%"></span></span>' +
            '<span class="bar-value">' + num(s.answers, 0) + "회 · " + pct(s.share, 1) + "</span></div>";
        }).join("") + "</div>";
    } else {
      html += '<div class="empty-note"> 출처 연결 데이터가 없습니다.</div>';
    }
    html += "</section>";

    // 동시 언급
    html += '<section class="card"><div class="section-head"><h2 class="section-title">함께 언급된 경쟁 브랜드</h2></div>';
    if ((d.co_mentions || []).length) {
      var maxCo = Math.max.apply(null, d.co_mentions.map(function (c) { return c.answers || 0; }).concat([1]));
      html += '<div class="bar-list mt-8">' + d.co_mentions.map(function (c) {
        return '<div class="bar-row"><span class="bar-name">' + brandLink(c.id, c.name) + '</span><span class="bar-track"><span class="bar-fill" style="width:' + Math.max(4, Math.round((c.answers || 0) / maxCo * 100)) + '%"></span></span>' +
          '<span class="bar-value">' + num(c.answers, 0) + "회</span></div>";
      }).join("") + "</div>";
    } else {
      html += '<div class="empty-note">동시 언급 데이터가 없습니다.</div>';
    }
    html += "</section>";

    // 추이
    html += '<section class="card"><div class="section-head"><h2 class="section-title">최근 4주 순위 추이</h2></div>';
    var trend = (d.trend || []).filter(function (t) { return (t.points || []).length; });
    if (trend.length) {
      var labels = trend[0].points.map(function (p) { return p.week_label || p.week_start; });
      var series = trend.map(function (t) {
        return { name: t.category.name_ko || t.category.key, ranks: t.points.map(function (p) { return p.rank; }) };
      });
      html += '<div class="chart-box">' + RC.multiLine({ series: series, labels: labels, width: 680, height: 230 }) + "</div>" +
        '<div class="chart-legend">' + series.map(function (s, i) {
          return '<span class="legend-item"><span class="legend-dot" style="background:' + RC.palette[i % RC.palette.length] + '"></span>' + esc(s.name) + "</span>";
        }).join("") + "</div>";
    } else {
      html += '<div class="empty-note">순위 추이 데이터가 없습니다.</div>';
    }
    html += "</section>";

    // 지역
    html += '<section class="card"><div class="section-head"><h2 class="section-title">지역별 순위</h2>' +
      (d.demo_regions ? '<span class="badge badge-amber">데모 예시</span>' : "") + "</div>";
    if ((d.regions || []).length) {
      html += '<div class="region-grid mt-8">' + d.regions.map(function (r) {
        return '<div class="region-card"><span class="region-name">' + esc(r.name) + '</span><span class="region-rank">' + esc(r.rank) + "위</span></div>";
      }).join("") + "</div>" +
        '<p class="hint">지역 순위는 GenRank.com 지역 지수(/regions)의 해당 지역 질문에서의 순위입니다. ' + (d.demo_regions ? "데모 모드에서는 화면 구성을 위한 예시 값입니다." : "") + "</p>";
    } else {
      html += '<div class="empty-note mt-8">이 브랜드의 지역별 순위 데이터가 아직 없습니다.</div>';
    }
    html += "</section>";

    html += "</div>";
    html += '<p class="hint mt-16">측정 주차 ' + esc(ed.week_label || "") + " (" + esc(ed.week_start || "") + " 에디션) · 출처: GenRank.com. AI별 격차·언급률 등은 공개 카운트로 이 서비스가 계산한 값입니다.</p>";
    view.innerHTML = html;
  }

  function round2(v) { var n = Math.round(Number(v) * 100) / 100; return isNaN(n) ? "—" : String(n); }

  /* ---------------------------------------------------------------- start */
  bindVerifyModalEvents();
  window.addEventListener("hashchange", route);
  route();
})();
