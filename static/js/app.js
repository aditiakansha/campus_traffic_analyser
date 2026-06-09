/* app.js — Main application controller */
"use strict";

// ── Init ─────────────────────────────────────────────────────
document.addEventListener("DOMContentLoaded", async () => {
  GraphRenderer.init(document.getElementById("graph-canvas"));
  await refreshGraph();
  await populateDropdowns();

  // Tab switching
  document.querySelectorAll(".tab").forEach(btn => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".tab").forEach(b => b.classList.remove("active"));
      document.querySelectorAll(".tab-content").forEach(c => c.classList.remove("active"));
      btn.classList.add("active");
      document.getElementById("tab-" + btn.dataset.tab).classList.add("active");
    });
  });

  // Auto-refresh every 30 s
  setInterval(refreshGraph, 30_000);

  // Node popup hook
  window.__showNodePopup = showNodePopup;
});

// ── Graph Refresh ─────────────────────────────────────────────
async function refreshGraph() {
  const data = await API.graph();
  if (!data.ok) return;
  GraphRenderer.setData(data);

  // Stats bar
  document.getElementById("tv").textContent = data.stats.total_vehicles;
  document.getElementById("cz").textContent = data.stats.congested_count;

  // Sync edit-node dropdown load display
  const en = document.getElementById("edit-node");
  if (en && en.value && data.nodes) {
    const n = data.nodes.find(x => x.id === en.value);
    if (n) document.getElementById("edit-load").value = n.load;
  }
}

// ── Dropdowns ─────────────────────────────────────────────────
async function populateDropdowns() {
  const data = await API.nodes();
  if (!data.ok) return;
  const nodes = data.nodes;

  const gates   = nodes.filter(n => n.type === "gate");
  const allNodes = nodes;

  fillSelect("dijk-src",  gates,    n => n.id, n => n.label);
  fillSelect("dijk-dst",  allNodes, n => n.id, n => n.label);
  fillSelect("bfs-start", gates,    n => n.id, n => n.label);
  fillSelect("park-from", gates,    n => n.id, n => n.label);
  fillSelect("edit-node", allNodes, n => n.id, n => `${n.label} [${n.load}/${n.capacity}]`);

  // Default destinations to parking
  const dstSel = document.getElementById("dijk-dst");
  const firstParking = allNodes.find(n => n.type.startsWith("parking"));
  if (firstParking) dstSel.value = firstParking.id;
}

function fillSelect(id, items, valFn, labelFn) {
  const sel = document.getElementById(id);
  if (!sel) return;
  sel.innerHTML = "";
  items.forEach(item => {
    const opt = document.createElement("option");
    opt.value = valFn(item);
    opt.textContent = labelFn(item);
    sel.appendChild(opt);
  });
}

// ── ALGORITHM RUNNERS ─────────────────────────────────────────

// 1. Dijkstra
async function runDijkstra() {
  const src = document.getElementById("dijk-src").value;
  const dst = document.getElementById("dijk-dst").value;
  const box = document.getElementById("dijk-result");

  box.innerHTML = '<span style="color:var(--muted)">Running Dijkstra…</span>';
  box.classList.remove("hidden", "error");

  const d = await API.route(src, dst);
  if (!d.ok) { showError(box, d.error); return; }

  // Highlight path on graph
  GraphRenderer.setHighlight(d.path);

  // Build path pills
  const pills = d.path_info.map((n, i) => {
    const arrow = i < d.path_info.length - 1 ? '<span class="path-arrow">→</span>' : "";
    const density = (n.density * 100).toFixed(0);
    return `<span class="path-node ${n.type}" title="${n.status} · ${density}% load">${n.label}</span>${arrow}`;
  }).join(" ");

  box.innerHTML = `
    ${resultRow("Source",      d.src,                              "cyan")}
    ${resultRow("Destination", d.dst,                              "cyan")}
    ${resultRow("Total Cost",  d.cost,                             d.reachable ? "green" : "coral")}
    ${resultRow("Reachable",   d.reachable ? "Yes ✓" : "No ✗",   d.reachable ? "green" : "coral")}
    ${resultRow("Hops",        d.path.length - 1,                  "")}
    <div class="path-row">${pills}</div>
  `;
}

// 2. BFS
async function runBFS() {
  const start = document.getElementById("bfs-start").value;
  const box   = document.getElementById("bfs-result");

  box.innerHTML = '<span style="color:var(--muted)">Running BFS sweep…</span>';
  box.classList.remove("hidden", "error");

  const d = await API.bfs(start);
  if (!d.ok) { showError(box, d.error); return; }

  // Highlight congested on graph
  GraphRenderer.setHighlight(d.congested_zones);

  const zoneRows = d.traversal.map(z =>
    `<div class="bfs-zone">
       <span class="bfs-label">L${z.bfs_level} · ${z.label}</span>
       <span class="bfs-badge ${z.status}">${z.status} ${(z.density * 100).toFixed(0)}%</span>
     </div>`
  ).join("");

  box.innerHTML = `
    ${resultRow("Total Zones",       d.total_visited,              "")}
    ${resultRow("Congested Zones",   d.congested_zones.length,     d.congested_zones.length > 0 ? "coral" : "green")}
    ${resultRow("At-Risk Zones",     d.at_risk_zones.length,       d.at_risk_zones.length > 0 ? "amber" : "green")}
    <div style="margin-top:8px;max-height:200px;overflow-y:auto;">${zoneRows}</div>
  `;
}

// 3. Tarjan SCC
async function runSCC() {
  const box = document.getElementById("scc-result");
  box.innerHTML = '<span style="color:var(--muted)">Running Tarjan SCC…</span>';
  box.classList.remove("hidden", "error");

  const d = await API.scc();
  if (!d.ok) { showError(box, d.error); return; }

  const sccItems = d.all_sccs.map((scc, i) => {
    const isTrap = d.loop_traps.some(t => t.nodes.join(",") === scc.join(",") && t.is_trap);
    return `<div class="scc-item ${isTrap ? "scc-trap" : ""}">
      <div class="scc-title">SCC #${i + 1} ${isTrap ? "⚠ LOOP TRAP" : "(safe)"} · size=${scc.length}</div>
      <div class="scc-nodes">${scc.join(" → ")}</div>
    </div>`;
  }).join("");

  box.innerHTML = `
    ${resultRow("Total SCCs",    d.all_sccs.length,  "")}
    ${resultRow("Loop Traps",    d.trap_count,        d.trap_count > 0 ? "coral" : "green")}
    <div style="margin-top:8px;max-height:220px;overflow-y:auto;">${sccItems}</div>
  `;
}

// 4. Parking Allocator
async function runParking() {
  const from = document.getElementById("park-from").value;
  const type = document.getElementById("park-type").value;
  const box  = document.getElementById("park-result");

  box.innerHTML = '<span style="color:var(--muted)">Allocating parking slot…</span>';
  box.classList.remove("hidden", "error");

  const d = await API.parking(from, type);
  if (!d.ok) { showError(box, d.error); return; }

  if (!d.success) {
    showError(box, d.reason);
    return;
  }

  GraphRenderer.setHighlight(d.path);

  const pills = d.path.map((nid, i) => {
    const arrow = i < d.path.length - 1 ? '<span class="path-arrow">→</span>' : "";
    return `<span class="path-node intersection">${nid}</span>${arrow}`;
  }).join(" ");

  box.innerHTML = `
    ${resultRow("Assigned Slot", d.assigned_slot,                          "green")}
    ${resultRow("Route Cost",    d.cost,                                    "cyan")}
    ${resultRow("Slot Load",     `${d.slot_load} / ${d.slot_cap}`,          "")}
    ${resultRow("Occupancy",     ((d.slot_load / d.slot_cap) * 100).toFixed(0) + "%", "")}
    <div class="path-row" style="margin-top:8px;">${pills}</div>
  `;

  await refreshGraph();
}

// 5. Floyd-Warshall
async function runFloyd() {
  const box = document.getElementById("floyd-result");
  box.innerHTML = '<span style="color:var(--muted)">Computing O(V³) matrix…</span>';
  box.classList.remove("hidden", "error");

  const d = await API.floyd();
  if (!d.ok) { showError(box, d.error); return; }

  const nodes = d.nodes;
  const mat   = d.matrix;
  const shorts = nodes.map(n => n.split("_").pop().toUpperCase().slice(0,5));

  let html = '<div class="matrix-scroll"><table class="matrix-table"><tr><th></th>';
  shorts.forEach(s => { html += `<th>${s}</th>`; });
  html += "</tr>";

  nodes.forEach((u, i) => {
    html += `<tr><th>${shorts[i]}</th>`;
    nodes.forEach(v => {
      const val = mat[u][v];
      const cls = u === v ? "diag" : (val !== null && val > 15 ? "high" : "");
      html += `<td class="${cls}">${val === null ? "∞" : val}</td>`;
    });
    html += "</tr>";
  });
  html += "</table></div>";

  box.innerHTML = `
    ${resultRow("Nodes",       nodes.length,          "")}
    ${resultRow("Complexity",  "O(V³) = O(" + Math.pow(nodes.length, 3) + ")", "amber")}
    ${html}
  `;
}

// ── Scenario / Randomise ──────────────────────────────────────
async function applyScenario() {
  const s = document.getElementById("scenario-select").value;
  const d = await API.scenario(s);
  if (d.ok) {
    GraphRenderer.setData(d.snapshot);
    GraphRenderer.clearHighlight();
    updateStatsBar(d.snapshot.stats);
  }
}

async function randomise() {
  const d = await API.randomise();
  if (d.ok) {
    GraphRenderer.setData(d.snapshot);
    GraphRenderer.clearHighlight();
    updateStatsBar(d.snapshot.stats);
  }
}

async function updateLoad() {
  const node_id = document.getElementById("edit-node").value;
  const load    = parseInt(document.getElementById("edit-load").value, 10);
  if (isNaN(load)) return;
  const d = await API.setLoad(node_id, load);
  if (d.ok) await refreshGraph();
}

function updateStatsBar(stats) {
  document.getElementById("tv").textContent = stats.total_vehicles;
  document.getElementById("cz").textContent = stats.congested_count;
}

// ── Node Popup ────────────────────────────────────────────────
function showNodePopup(node) {
  const popup   = document.getElementById("node-popup");
  const overlay = document.getElementById("popup-overlay");
  const content = document.getElementById("popup-content");

  const pct = (node.density * 100).toFixed(1);
  content.innerHTML = `
    <div class="popup-node-type">${node.type.replace("_", " ")}</div>
    <div class="popup-node-name">${node.label}</div>
    <div class="popup-meter">
      <div class="pm-label">
        <span>Vehicle Load</span>
        <span>${node.load} / ${node.capacity} (${pct}%)</span>
      </div>
      <div class="pm-bar"><div class="pm-fill ${node.status}" style="width:${pct}%"></div></div>
    </div>
    ${resultRow("Status",   node.status.toUpperCase(), statusClass(node.status))}
    ${resultRow("Node ID",  node.id, "")}
    ${resultRow("Density",  node.density, "")}
  `;

  popup.classList.remove("hidden");
  overlay.classList.remove("hidden");
}

function closePopup() {
  document.getElementById("node-popup").classList.add("hidden");
  document.getElementById("popup-overlay").classList.add("hidden");
}

// ── Helpers ───────────────────────────────────────────────────
function resultRow(key, val, colorClass) {
  return `<div class="result-row">
    <span class="rr-key">${key}</span>
    <span class="rr-val ${colorClass}">${val}</span>
  </div>`;
}

function showError(box, msg) {
  box.classList.add("error");
  box.innerHTML = `<span style="color:var(--coral)">Error: ${msg}</span>`;
}

function statusClass(s) {
  return { free: "green", moderate: "amber", congested: "coral", full: "coral" }[s] || "";
}
