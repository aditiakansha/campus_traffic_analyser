/* api.js — Thin API client for Flask backend */
"use strict";

const API = (() => {
  const BASE = "";   // same origin

  async function _get(path) {
    const r = await fetch(BASE + path);
    return r.json();
  }

  async function _post(path, body) {
    const r = await fetch(BASE + path, {
      method:  "POST",
      headers: { "Content-Type": "application/json" },
      body:    JSON.stringify(body),
    });
    return r.json();
  }

  return {
    graph:     ()             => _get("/api/graph"),
    nodes:     ()             => _get("/api/nodes"),
    route:     (src, dst)     => _get(`/api/route?src=${src}&dst=${dst}`),
    bfs:       (start)        => _get(`/api/bfs?start=${start}`),
    scc:       ()             => _get("/api/scc"),
    parking:   (from, type)   => _get(`/api/parking?from=${from}&type=${type}`),
    bellman:   (src)          => _get(`/api/bellman?src=${src}`),
    floyd:     ()             => _get("/api/floyd"),
    setLoad:   (node_id, load)=> _post("/api/load", { node_id, load }),
    scenario:  (s)            => _post("/api/scenario", { scenario: s }),
    randomise: ()             => _post("/api/randomise", {}),
  };
})();
