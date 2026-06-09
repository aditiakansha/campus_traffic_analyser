"""
app.py
══════
Campus Traffic Analyser — Flask Web Server

Routes:
  GET  /                     → dashboard HTML
  GET  /api/graph            → full graph snapshot (nodes + edges)
  GET  /api/route            → Dijkstra shortest path
  POST /api/load             → update zone vehicle count
  GET  /api/bfs              → BFS congestion sweep
  GET  /api/scc              → Tarjan SCC loop-trap detection
  GET  /api/parking          → greedy parking allocator
  GET  /api/bellman          → Bellman-Ford distances
  GET  /api/floyd            → Floyd-Warshall all-pairs matrix
  POST /api/scenario         → apply preset traffic scenario
  POST /api/randomise        → randomise loads
"""

from flask import Flask, jsonify, request, render_template
from flask_cors import CORS
from graph_engine import CampusGraph
from campus_data import build_campus_graph, apply_scenario, randomise_loads
import time

app = Flask(__name__)
CORS(app)

# ── Singleton graph instance ──────────────────────────────────
g: CampusGraph = build_campus_graph()
apply_scenario(g, "normal")


# ─────────────────────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────────────────────
def ok(data: dict) -> dict:
    return {**data, "ok": True, "ts": time.time()}

def err(msg: str, code: int = 400):
    return jsonify({"ok": False, "error": msg}), code


# ─────────────────────────────────────────────────────────────
# ROUTES
# ─────────────────────────────────────────────────────────────
@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/graph")
def api_graph():
    """Full graph snapshot — nodes, edges, congestion info."""
    return jsonify(ok(g.snapshot()))


@app.route("/api/route")
def api_route():
    """
    Dijkstra SSSP.
    ?src=gate_main&dst=4w_p1
    """
    src = request.args.get("src", "gate_main")
    dst = request.args.get("dst", "4w_p1")

    if src not in g.nodes:
        return err(f"Unknown source node: {src}")
    if dst not in g.nodes:
        return err(f"Unknown destination node: {dst}")

    result = g.best_route(src, dst)

    # Annotate path with node labels + density info
    path_info = []
    for nid in result["path"]:
        z = g.nodes[nid]
        path_info.append({
            "id":      nid,
            "label":   z.label or nid,
            "type":    z.node_type,
            "density": round(z.density, 3),
            "status":  z.status,
        })

    return jsonify(ok({**result, "path_info": path_info}))


@app.route("/api/load", methods=["POST"])
def api_set_load():
    """
    Update vehicle count on a zone.
    Body: { "node_id": "int_A", "load": 65 }
    """
    data = request.get_json(silent=True) or {}
    node_id = data.get("node_id")
    load    = data.get("load")

    if node_id not in g.nodes:
        return err(f"Unknown node: {node_id}")
    if not isinstance(load, int) or load < 0:
        return err("load must be a non-negative integer")

    g.set_load(node_id, load)
    return jsonify(ok({"node": g.nodes[node_id].to_dict()}))


@app.route("/api/bfs")
def api_bfs():
    """
    BFS congestion sweep from a given start node.
    ?start=gate_main
    """
    start = request.args.get("start", "gate_main")
    if start not in g.nodes:
        return err(f"Unknown node: {start}")

    result = g.bfs_congestion_sweep(start)
    return jsonify(ok(result))


@app.route("/api/scc")
def api_scc():
    """Tarjan SCC — returns all SCCs and flags loop traps."""
    sccs  = g.tarjan_scc()
    traps = g.find_loop_traps()
    return jsonify(ok({
        "all_sccs":   sccs,
        "loop_traps": traps,
        "trap_count": sum(1 for t in traps if t["is_trap"]),
    }))


@app.route("/api/parking")
def api_parking():
    """
    Greedy parking allocator.
    ?from=gate_main&type=4w
    type = 2w | 4w
    """
    from_node    = request.args.get("from", "gate_main")
    vehicle_type = request.args.get("type", "4w")

    if from_node not in g.nodes:
        return err(f"Unknown node: {from_node}")
    if vehicle_type not in ("2w", "4w"):
        return err("type must be '2w' or '4w'")

    result = g.allocate_parking(from_node, vehicle_type)
    return jsonify(ok(result))


@app.route("/api/bellman")
def api_bellman():
    """
    Bellman-Ford from a source (handles negative edges).
    ?src=gate_main
    """
    src = request.args.get("src", "gate_main")
    if src not in g.nodes:
        return err(f"Unknown node: {src}")

    result = g.bellman_ford(src)
    return jsonify(ok(result))


@app.route("/api/floyd")
def api_floyd():
    """Floyd-Warshall all-pairs shortest paths (offline)."""
    matrix = g.floyd_warshall()
    return jsonify(ok({"matrix": matrix, "nodes": list(g.nodes.keys())}))


@app.route("/api/scenario", methods=["POST"])
def api_scenario():
    """
    Apply a preset traffic scenario.
    Body: { "scenario": "morning_rush" }
    Scenarios: normal | morning_rush | convocation | free
    """
    data     = request.get_json(silent=True) or {}
    scenario = data.get("scenario", "normal")
    valid    = {"normal", "morning_rush", "convocation", "free"}
    if scenario not in valid:
        return err(f"Unknown scenario. Choose from: {', '.join(valid)}")

    apply_scenario(g, scenario)
    return jsonify(ok({
        "scenario": scenario,
        "snapshot": g.snapshot(),
    }))


@app.route("/api/randomise", methods=["POST"])
def api_randomise():
    """Randomise zone loads for live demo."""
    randomise_loads(g)
    return jsonify(ok({"snapshot": g.snapshot()}))


@app.route("/api/nodes")
def api_nodes():
    """List all nodes (for dropdowns)."""
    return jsonify(ok({
        "nodes": [z.to_dict() for z in g.nodes.values()]
    }))


# ─────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("━" * 52)
    print("  Campus Traffic Analyser  —  Flask Server")
    print("  http://127.0.0.1:5000")
    print("━" * 52)
    app.run(debug=True, port=5000)
