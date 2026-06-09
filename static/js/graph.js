/* graph.js — Canvas-based graph renderer */
"use strict";

const GraphRenderer = (() => {
  let canvas, ctx;
  let nodes = [];   // { id, label, type, x, y, density, status }
  let edges = [];   // { src, dst, weight, congested }
  let highlightPath = [];   // array of node IDs to highlight
  let highlightEdges = [];  // highlighted edges as [src,dst] pairs
  let selectedNode = null;

  // ── Fixed layout positions (x,y in 0-1 normalised space) ──
  const LAYOUT = {
    gate_main:    { x: 0.05, y: 0.50 },
    gate_north:   { x: 0.05, y: 0.18 },
    gate_service: { x: 0.05, y: 0.82 },
    int_A:        { x: 0.30, y: 0.28 },
    int_B:        { x: 0.30, y: 0.60 },
    int_C:        { x: 0.55, y: 0.30 },
    int_D:        { x: 0.55, y: 0.65 },
    int_E:        { x: 0.45, y: 0.82 },
    "2w_p1":      { x: 0.78, y: 0.18 },
    "2w_p2":      { x: 0.78, y: 0.42 },
    "2w_p3":      { x: 0.78, y: 0.82 },
    "4w_p1":      { x: 0.92, y: 0.30 },
    "4w_p2":      { x: 0.92, y: 0.58 },
    "4w_p3":      { x: 0.92, y: 0.82 },
  };

  const STATUS_COLORS = {
    free:      "#00d68f",
    moderate:  "#f5a623",
    congested: "#ff5f4f",
    full:      "#c62828",
  };

  const TYPE_ICONS = {
    gate:         "G",
    intersection: "✦",
    parking_2w:   "2W",
    parking_4w:   "4W",
  };

  function init(canvasEl) {
    canvas = canvasEl;
    ctx = canvas.getContext("2d");
    resize();
    window.addEventListener("resize", resize);
    canvas.addEventListener("click", onClick);
    canvas.addEventListener("mousemove", onMouseMove);
  }

  function resize() {
    const rect = canvas.parentElement.getBoundingClientRect();
    canvas.width  = rect.width;
    canvas.height = rect.height - 48; // subtract legend height
    draw();
  }

  function worldXY(node) {
    const pos = LAYOUT[node.id] || { x: 0.5, y: 0.5 };
    return {
      x: pos.x * canvas.width,
      y: pos.y * canvas.height,
    };
  }

  function setData(graphData) {
    nodes = graphData.nodes.map(n => ({
      ...n,
      ...worldXY(n),
    }));
    edges = graphData.edges;
    draw();
  }

  function setHighlight(pathIds, edgePairs = []) {
    highlightPath  = pathIds || [];
    highlightEdges = edgePairs || [];
    draw();
  }

  function clearHighlight() {
    highlightPath  = [];
    highlightEdges = [];
    draw();
  }

  // ── Draw ──────────────────────────────────────────────────
  function draw() {
    if (!ctx) return;
    ctx.clearRect(0, 0, canvas.width, canvas.height);

    drawGrid();
    drawEdges();
    drawNodes();
  }

  function drawGrid() {
    ctx.strokeStyle = "rgba(26,36,96,0.4)";
    ctx.lineWidth = 0.5;
    for (let x = 0; x < canvas.width; x += 40) {
      ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, canvas.height); ctx.stroke();
    }
    for (let y = 0; y < canvas.height; y += 40) {
      ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(canvas.width, y); ctx.stroke();
    }
  }

  function getNodePos(id) {
    const n = nodes.find(n => n.id === id);
    return n ? { x: n.x, y: n.y } : null;
  }

  function isHighlightedEdge(src, dst) {
    if (!highlightPath.length) return false;
    const idx = highlightPath.indexOf(src);
    return idx >= 0 && highlightPath[idx + 1] === dst;
  }

  function drawArrow(x1, y1, x2, y2, color, width, dashed = false, glowing = false) {
    // Shorten line so arrowhead doesn't overlap node circle
    const dx = x2 - x1, dy = y2 - y1;
    const len = Math.sqrt(dx * dx + dy * dy);
    const R = 22; // node radius
    const ux = dx / len, uy = dy / len;
    const sx = x1 + ux * R, sy = y1 + uy * R;
    const ex = x2 - ux * R, ey = y2 - uy * R;

    ctx.save();
    if (glowing) {
      ctx.shadowColor = color;
      ctx.shadowBlur  = 12;
    }
    ctx.strokeStyle = color;
    ctx.lineWidth   = width;
    if (dashed) ctx.setLineDash([5, 4]);
    else        ctx.setLineDash([]);

    ctx.beginPath();
    ctx.moveTo(sx, sy);
    ctx.lineTo(ex, ey);
    ctx.stroke();

    // Arrowhead
    const angle = Math.atan2(ey - sy, ex - sx);
    const aw = 8;
    ctx.setLineDash([]);
    ctx.fillStyle = color;
    ctx.beginPath();
    ctx.moveTo(ex, ey);
    ctx.lineTo(ex - aw * Math.cos(angle - 0.4), ey - aw * Math.sin(angle - 0.4));
    ctx.lineTo(ex - aw * Math.cos(angle + 0.4), ey - aw * Math.sin(angle + 0.4));
    ctx.closePath();
    ctx.fill();
    ctx.restore();

    // Weight label
    const mx = (sx + ex) / 2, my = (sy + ey) / 2;
    ctx.save();
    ctx.font = "9px JetBrains Mono";
    ctx.fillStyle = color;
    ctx.globalAlpha = 0.7;
    ctx.fillText("w=" + (width > 1.5 ? width.toFixed(0) : ""), mx + 3, my - 3);
    ctx.restore();
  }

  function drawEdges() {
    edges.forEach(e => {
      const s = getNodePos(e.src);
      const d = getNodePos(e.dst);
      if (!s || !d) return;

      const isHL = isHighlightedEdge(e.src, e.dst);
      let color = e.congested ? "rgba(255,95,79,0.35)" : "rgba(0,200,232,0.18)";
      let width = e.congested ? 2.5 : 1;
      let glow  = false;

      if (isHL) {
        color = "#00e5d0";
        width = 3;
        glow  = true;
      }

      drawArrow(s.x, s.y, d.x, d.y, color, width, false, glow);

      // Edge weight label
      const mx = (s.x + d.x) / 2, my = (s.y + d.y) / 2;
      ctx.save();
      ctx.font = "9px JetBrains Mono";
      ctx.fillStyle = isHL ? "#00e5d0" : (e.congested ? "rgba(255,95,79,0.7)" : "rgba(98,114,164,0.8)");
      ctx.fillText(e.weight, mx + 4, my - 4);
      ctx.restore();
    });
  }

  function drawNodes() {
    nodes.forEach(n => {
      const { x, y } = n;
      const R = 22;
      const isHL = highlightPath.includes(n.id);
      const isSel = selectedNode && selectedNode.id === n.id;
      const color = STATUS_COLORS[n.status] || "#6272a4";

      ctx.save();
      if (isHL) {
        ctx.shadowColor = "#00e5d0";
        ctx.shadowBlur  = 20;
      } else if (isSel) {
        ctx.shadowColor = color;
        ctx.shadowBlur  = 15;
      }

      // Outer ring (status color)
      ctx.beginPath();
      ctx.arc(x, y, R, 0, Math.PI * 2);
      ctx.strokeStyle = isHL ? "#00e5d0" : color;
      ctx.lineWidth   = isHL ? 2.5 : (isSel ? 2 : 1);
      ctx.fillStyle   = isHL
        ? "rgba(0,229,208,0.15)"
        : `${color}22`;
      ctx.fill();
      ctx.stroke();

      // Icon text
      ctx.font = `bold ${n.node_type === "intersection" ? 13 : 10}px Space Grotesk`;
      ctx.fillStyle = isHL ? "#00e5d0" : color;
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.fillText(TYPE_ICONS[n.node_type] || "?", x, y - 2);

      // Density bar underneath icon
      const barW = 28, barH = 3;
      const bx = x - barW / 2, by = y + 9;
      ctx.fillStyle = "rgba(255,255,255,0.1)";
      ctx.beginPath();
      ctx.roundRect(bx, by, barW, barH, 2);
      ctx.fill();
      ctx.fillStyle = color;
      ctx.beginPath();
      ctx.roundRect(bx, by, barW * n.density, barH, 2);
      ctx.fill();

      ctx.restore();

      // Label below node
      ctx.save();
      ctx.font = "9px Space Grotesk";
      ctx.fillStyle = isHL ? "#fff" : "rgba(136,146,176,0.85)";
      ctx.textAlign = "center";
      ctx.textBaseline = "top";
      const shortLabel = n.label.replace("Parking — ", "").replace("Junction ", "J.").replace(" Gate", "");
      ctx.fillText(shortLabel, x, y + R + 3);
      ctx.restore();
    });
  }

  // ── Interaction ───────────────────────────────────────────
  function getNodeAt(cx, cy) {
    return nodes.find(n => {
      const dx = n.x - cx, dy = n.y - cy;
      return Math.sqrt(dx * dx + dy * dy) <= 24;
    });
  }

  function onClick(e) {
    const rect = canvas.getBoundingClientRect();
    const x = e.clientX - rect.left;
    const y = e.clientY - rect.top;
    const hit = getNodeAt(x, y);
    if (hit) {
      selectedNode = hit;
      draw();
      window.__showNodePopup && window.__showNodePopup(hit);
    }
  }

  function onMouseMove(e) {
    const rect = canvas.getBoundingClientRect();
    const x = e.clientX - rect.left;
    const y = e.clientY - rect.top;
    canvas.style.cursor = getNodeAt(x, y) ? "pointer" : "default";
  }

  return { init, setData, setHighlight, clearHighlight, draw };
})();
