/* GenRank AI 편향·합의 레이더 — 자체 완결 SVG 차트 (외부 라이브러리 없음) */
(function () {
  "use strict";

  var PALETTE = ["#3d4fe0", "#0e9f8a", "#d97706", "#c93b4b", "#6b46c1", "#0e7490", "#be185d", "#4d7c0f"];

  function esc(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }

  function shortName(name, max) {
    var text = String(name || "");
    max = max || 9;
    return text.length > max ? text.slice(0, max) + "…" : text;
  }

  /* 순위 스파크라인: 1위가 위쪽 */
  function sparkline(ranks, opts) {
    opts = opts || {};
    var w = opts.width || 96, h = opts.height || 28, pad = 4;
    var vals = (ranks || []).map(function (v) { return (typeof v === "number" && isFinite(v)) ? v : null; });
    var nums = vals.filter(function (v) { return v !== null; });
    if (!nums.length) {
      return '<span class="muted small">—</span>';
    }
    var minR = Math.min.apply(null, nums), maxR = Math.max.apply(null, nums);
    if (minR === maxR) { minR -= 1; maxR += 1; }
    var n = vals.length;
    var points = [];
    vals.forEach(function (v, i) {
      if (v === null) return;
      var x = pad + (n <= 1 ? (w - 2 * pad) / 2 : (i / (n - 1)) * (w - 2 * pad));
      var y = pad + ((v - minR) / (maxR - minR)) * (h - 2 * pad);
      points.push({ x: x, y: y, v: v });
    });
    var path = points.map(function (p, i) { return (i === 0 ? "M" : "L") + p.x.toFixed(1) + " " + p.y.toFixed(1); }).join(" ");
    var last = points[points.length - 1];
    var color = opts.color || "#3d4fe0";
    return '<svg class="spark" width="' + w + '" height="' + h + '" viewBox="0 0 ' + w + " " + h + '" role="img" aria-label="최근 순위 추이: ' +
      esc(points.map(function (p) { return p.v + "위"; }).join(" → ")) + '">' +
      '<path d="' + path + '" fill="none" stroke="' + color + '" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"></path>' +
      '<circle cx="' + last.x.toFixed(1) + '" cy="' + last.y.toFixed(1) + '" r="3" fill="' + color + '"></circle>' +
      "</svg>";
  }

  /* 다중 선 그래프: 순위(낮을수록 위) 추이 */
  function multiLine(options) {
    var series = options.series || [];
    var labels = options.labels || [];
    var width = options.width || 720, height = options.height || 260;
    var padL = 40, padR = 110, padT = 16, padB = 30;
    if (!series.length || !labels.length) {
      return '<div class="empty-note">표시할 추이 데이터가 없습니다.</div>';
    }
    var n = labels.length;
    var allRanks = [];
    series.forEach(function (s) {
      (s.ranks || []).forEach(function (r) { if (typeof r === "number" && isFinite(r) && r > 0) allRanks.push(r); });
    });
    if (!allRanks.length) {
      return '<div class="empty-note">표시할 순위 데이터가 없습니다.</div>';
    }
    var maxRank = Math.max.apply(null, allRanks);
    maxRank = Math.max(10, Math.min(60, maxRank));
    var plotW = width - padL - padR, plotH = height - padT - padB;
    function xAt(i) { return padL + (n <= 1 ? plotW / 2 : (i / (n - 1)) * plotW); }
    function yAt(rank) { return padT + ((Math.min(rank, maxRank) - 1) / (maxRank - 1)) * plotH; }

    var parts = [];
    parts.push('<svg class="chart-svg" viewBox="0 0 ' + width + " " + height + '" role="img" aria-label="최근 순위 추이 선 그래프" preserveAspectRatio="xMidYMid meet">');

    var ticks = [1];
    [0.33, 0.66].forEach(function (f) { var t = Math.round(1 + f * (maxRank - 1)); if (t > 1 && t < maxRank) ticks.push(t); });
    ticks.push(maxRank);
    ticks = ticks.filter(function (v, i, a) { return a.indexOf(v) === i; });
    ticks.forEach(function (t) {
      var y = yAt(t);
      parts.push('<line x1="' + padL + '" y1="' + y.toFixed(1) + '" x2="' + (width - padR) + '" y2="' + y.toFixed(1) + '" stroke="#e2e7f0" stroke-width="1"></line>');
      parts.push('<text x="' + (padL - 6) + '" y="' + (y + 4).toFixed(1) + '" text-anchor="end" font-size="10.5" fill="#667089">' + t + "위</text>");
    });
    labels.forEach(function (label, i) {
      parts.push('<text x="' + xAt(i).toFixed(1) + '" y="' + (height - 9) + '" text-anchor="middle" font-size="10.5" fill="#667089">' + esc(label) + "</text>");
    });

    series.forEach(function (s, idx) {
      var color = s.color || PALETTE[idx % PALETTE.length];
      var ranks = s.ranks || [];
      var seg = [];
      var lastPoint = null;
      ranks.forEach(function (r, i) {
        if (typeof r === "number" && isFinite(r) && r > 0) {
          var x = xAt(i), y = yAt(r);
          seg.push((seg.length ? "L" : "M") + x.toFixed(1) + " " + y.toFixed(1));
          lastPoint = { x: x, y: y, rank: r, name: s.name };
        }
      });
      if (seg.length) {
        parts.push('<path d="' + seg.join(" ") + '" fill="none" stroke="' + color + '" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"></path>');
      }
      ranks.forEach(function (r, i) {
        if (typeof r === "number" && isFinite(r) && r > 0) {
          parts.push('<circle cx="' + xAt(i).toFixed(1) + '" cy="' + yAt(r).toFixed(1) + '" r="3.2" fill="#fff" stroke="' + color + '" stroke-width="2"></circle>');
        }
      });
      if (lastPoint) {
        parts.push('<text x="' + (lastPoint.x + 7).toFixed(1) + '" y="' + (lastPoint.y + 4).toFixed(1) + '" font-size="11" font-weight="700" fill="' + color + '">' + esc(shortName(s.name, 8)) + " " + lastPoint.rank + "위</text>");
      }
    });
    parts.push("</svg>");
    return parts.join("");
  }

  /* 레이더 차트: AI 서비스별 언급률 */
  function radarChart(options) {
    var axes = options.axes || [];
    var width = options.width || 340, height = options.height || 310;
    var cx = width / 2, cy = height / 2 + 2, radius = Math.min(width, height) / 2 - 48;
    var n = axes.length;
    if (!n) return '<div class="empty-note">표시할 언급 지형이 없습니다.</div>';
    var max = options.max || 1;
    function point(i, value) {
      var angle = (-Math.PI / 2) + (i / n) * Math.PI * 2;
      var r = Math.max(0, Math.min(1, value / max)) * radius;
      return { x: cx + Math.cos(angle) * r, y: cy + Math.sin(angle) * r, angle: angle };
    }
    var parts = [];
    parts.push('<svg class="chart-svg" viewBox="0 0 ' + width + " " + height + '" role="img" aria-label="AI 서비스별 언급률 레이더 차트">');
    [0.25, 0.5, 0.75, 1].forEach(function (level) {
      var pts = [];
      for (var i = 0; i < n; i++) { var p = point(i, max * level); pts.push(p.x.toFixed(1) + "," + p.y.toFixed(1)); }
      parts.push('<polygon points="' + pts.join(" ") + '" fill="none" stroke="#e2e7f0" stroke-width="1"></polygon>');
    });
    for (var i = 0; i < n; i++) {
      var end = point(i, max);
      parts.push('<line x1="' + cx + '" y1="' + cy + '" x2="' + end.x.toFixed(1) + '" y2="' + end.y.toFixed(1) + '" stroke="#e2e7f0" stroke-width="1"></line>');
      var labelPos = point(i, max * 1.2);
      var anchor = Math.abs(labelPos.x - cx) < 8 ? "middle" : (labelPos.x > cx ? "start" : "end");
      var label = axes[i].label || "";
      var valueText = options.valueLabels ? options.valueLabels[i] : "";
      parts.push('<text x="' + labelPos.x.toFixed(1) + '" y="' + (labelPos.y + 3).toFixed(1) + '" text-anchor="' + anchor + '" font-size="10.5" font-weight="700" fill="#3a425a">' + esc(shortName(label, 8)) + "</text>");
      if (valueText) {
        var dy = labelPos.y > cy ? 14 : -8;
        parts.push('<text x="' + labelPos.x.toFixed(1) + '" y="' + (labelPos.y + dy).toFixed(1) + '" text-anchor="' + anchor + '" font-size="10" fill="#667089">' + esc(valueText) + "</text>");
      }
    }
    var dataPts = [];
    for (var j = 0; j < n; j++) {
      var p2 = point(j, axes[j].value || 0);
      dataPts.push(p2.x.toFixed(1) + "," + p2.y.toFixed(1));
    }
    parts.push('<polygon points="' + dataPts.join(" ") + '" fill="rgba(61,79,224,.22)" stroke="#3d4fe0" stroke-width="2.2" stroke-linejoin="round"></polygon>');
    for (var k = 0; k < n; k++) {
      var p3 = point(k, axes[k].value || 0);
      parts.push('<circle cx="' + p3.x.toFixed(1) + '" cy="' + p3.y.toFixed(1) + '" r="3.4" fill="#3d4fe0"></circle>');
    }
    parts.push("</svg>");
    return parts.join("");
  }

  /* 동시 언급 네트워크: 원형 배치 + 클러스터 색 */
  function networkGraph(options) {
    var nodes = (options.nodes || []).slice().sort(function (a, b) {
      if ((a.group || 0) !== (b.group || 0)) return (a.group || 0) - (b.group || 0);
      return (b.answers || 0) - (a.answers || 0);
    });
    var edges = options.edges || [];
    var width = options.width || 480, height = options.height || 420;
    if (!nodes.length) {
      return '<div class="empty-note">표시할 동시 언급 데이터가 없습니다.</div>';
    }
    var cx = width / 2, cy = height / 2, ring = Math.min(width, height) / 2 - 62;
    var pos = {};
    var maxAnswers = Math.max.apply(null, nodes.map(function (n) { return n.answers || 0; }).concat([1]));
    nodes.forEach(function (node, i) {
      var angle = (-Math.PI / 2) + (i / nodes.length) * Math.PI * 2;
      var r = 10 + Math.sqrt((node.answers || 0) / maxAnswers) * 22;
      pos[node.id] = { x: cx + Math.cos(angle) * ring, y: cy + Math.sin(angle) * ring, r: r, angle: angle };
    });
    var parts = [];
    parts.push('<svg class="chart-svg net-svg" viewBox="0 0 ' + width + " " + height + '" role="img" aria-label="함께 언급된 브랜드 경쟁 지도">');
    edges.forEach(function (edge) {
      var pa = pos[edge.a], pb = pos[edge.b];
      if (!pa || !pb) return;
      var w = Math.max(1, Math.min(6, 1 + (edge.answers || 0) / 7));
      var op = Math.max(0.18, Math.min(0.7, 0.18 + (edge.answers || 0) / 70));
      parts.push('<line class="net-edge" data-a="' + esc(edge.a) + '" data-b="' + esc(edge.b) + '" x1="' + pa.x.toFixed(1) + '" y1="' + pa.y.toFixed(1) +
        '" x2="' + pb.x.toFixed(1) + '" y2="' + pb.y.toFixed(1) + '" stroke="#9aa6c0" stroke-width="' + w.toFixed(1) + '" stroke-opacity="' + op.toFixed(2) + '" stroke-linecap="round"></line>');
    });
    var groupIndex = {};
    nodes.forEach(function (node) {
      var g = node.group || 0;
      if (!(g in groupIndex)) groupIndex[g] = Object.keys(groupIndex).length;
      var color = PALETTE[groupIndex[g] % PALETTE.length];
      var p = pos[node.id];
      var labelY = p.y + p.r + 13;
      var anchor = "middle";
      parts.push('<g class="net-node" data-id="' + esc(node.id) + '" tabindex="0" role="button" aria-label="' + esc(node.name + " " + (node.rank ? node.rank + "위" : "") + " 함께 언급 " + node.answers + "회") + '">');
      parts.push("<title>" + esc(node.name + " · 언급 답변 " + node.answers + " · " + (node.rank ? node.rank + "위" : "순위 밖")) + "</title>");
      parts.push('<circle cx="' + p.x.toFixed(1) + '" cy="' + p.y.toFixed(1) + '" r="' + p.r.toFixed(1) + '" fill="' + color + '" fill-opacity="0.86" stroke="#fff" stroke-width="2"></circle>');
      parts.push('<text x="' + p.x.toFixed(1) + '" y="' + labelY.toFixed(1) + '" text-anchor="' + anchor + '" font-size="10.5" font-weight="700" fill="#232a44">' + esc(shortName(node.name, 7)) + "</text>");
      parts.push("</g>");
    });
    parts.push("</svg>");
    return parts.join("");
  }

  function heatColor(rate) {
    var r = Math.max(0, Math.min(1, rate || 0));
    return "rgba(61, 79, 224, " + (0.08 + r * 0.5).toFixed(2) + ")";
  }

  window.RadarCharts = {
    esc: esc,
    sparkline: sparkline,
    multiLine: multiLine,
    radarChart: radarChart,
    networkGraph: networkGraph,
    heatColor: heatColor,
    palette: PALETTE
  };
})();
