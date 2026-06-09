"""
graph_engine.py
═══════════════
Campus Traffic Analyser — Core DSA Engine

Data Structures:  Adjacency List (Graph), Min-Heap (Priority Queue),
                  Deque (BFS Queue), Stack (DFS/SCC), Hash Map (zone status),
                  Segment Tree (historical range queries)

Algorithms:       Dijkstra SSSP, BFS congestion sweep,
                  Tarjan SCC (loop detection), Greedy parking allocator,
                  Bellman-Ford (negative edges), Floyd-Warshall (offline)
"""

import heapq
from collections import defaultdict, deque
from dataclasses import dataclass, field
from typing import Optional


# ──────────────────────────────────────────────────────────────
# CONSTANTS
# ──────────────────────────────────────────────────────────────
CONGESTION_THRESHOLD = 0.75   # 75% capacity → congested
ALPHA = 5.0                   # congestion penalty weight
BETA  = 1.0                   # distance base weight

NODE_TYPES = {"gate", "intersection", "parking_2w", "parking_4w", "road_end"}


# ──────────────────────────────────────────────────────────────
# DATA CLASSES
# ──────────────────────────────────────────────────────────────
@dataclass
class ZoneNode:
    node_id:   str
    node_type: str          # gate | intersection | parking_2w | parking_4w
    capacity:  int
    load:      int = 0
    label:     str = ""

    @property
    def density(self) -> float:
        """Density ratio: 0.0 (empty) → 1.0 (full)"""
        return self.load / max(self.capacity, 1)

    @property
    def is_congested(self) -> bool:
        return self.density >= CONGESTION_THRESHOLD

    @property
    def status(self) -> str:
        d = self.density
        if d < 0.4:   return "free"
        if d < 0.75:  return "moderate"
        if d < 0.95:  return "congested"
        return "full"

    def to_dict(self):
        return {
            "id":          self.node_id,
            "type":        self.node_type,
            "capacity":    self.capacity,
            "load":        self.load,
            "density":     round(self.density, 3),
            "is_congested":self.is_congested,
            "status":      self.status,
            "label":       self.label or self.node_id,
        }


@dataclass
class Edge:
    src:      str
    dst:      str
    distance: float          # base road distance (metres ÷ 100)
    bidirect: bool = False

    def effective_weight(self, dst_density: float) -> float:
        """Edge weight = β·distance + α·destination_density"""
        return BETA * self.distance + ALPHA * dst_density


# ──────────────────────────────────────────────────────────────
# SEGMENT TREE  (historical range-max congestion queries)
# ──────────────────────────────────────────────────────────────
class SegmentTree:
    """
    Stores per-timestep peak congestion values.
    Range-max query in O(log n).
    """
    def __init__(self, size: int = 1024):
        self.n = size
        self.tree = [0.0] * (2 * size)
        self.ptr  = 0          # circular write pointer

    def update(self, value: float):
        pos = self.ptr % self.n
        pos += self.n
        self.tree[pos] = value
        pos >>= 1
        while pos >= 1:
            self.tree[pos] = max(self.tree[2*pos], self.tree[2*pos+1])
            pos >>= 1
        self.ptr += 1

    def query_max(self, l: int, r: int) -> float:
        """Max value in index range [l, r] (0-based, circular)."""
        res = 0.0
        l += self.n; r += self.n + 1
        while l < r:
            if l & 1: res = max(res, self.tree[l]); l += 1
            if r & 1: r -= 1; res = max(res, self.tree[r])
            l >>= 1; r >>= 1
        return res


# ──────────────────────────────────────────────────────────────
# MAIN GRAPH ENGINE
# ──────────────────────────────────────────────────────────────
class CampusGraph:
    """
    Directed weighted graph: G = (V, E)
    V = campus zones (gates, junctions, parking lots)
    E = roads; weight = f(distance, density)
    """

    def __init__(self):
        # Adjacency list: node_id → list of Edge
        self.adj: dict[str, list[Edge]] = defaultdict(list)
        # Hash map: O(1) zone status lookup
        self.nodes: dict[str, ZoneNode] = {}
        # Segment tree per node for historical data
        self.seg_trees: dict[str, SegmentTree] = {}
        # History log (timestep → snapshot)
        self.history: list[dict] = []

    # ── Graph Construction ─────────────────────────────────
    def add_node(self, node_id: str, node_type: str, capacity: int, label: str = "") -> ZoneNode:
        z = ZoneNode(node_id, node_type, capacity, label=label)
        self.nodes[node_id] = z
        self.seg_trees[node_id] = SegmentTree()
        return z

    def add_edge(self, src: str, dst: str, distance: float, bidirect: bool = False):
        e = Edge(src, dst, distance, bidirect)
        self.adj[src].append(e)
        if bidirect:
            self.adj[dst].append(Edge(dst, src, distance, False))

    # ── Dynamic Load Updates ───────────────────────────────
    def set_load(self, node_id: str, load: int):
        if node_id in self.nodes:
            self.nodes[node_id].load = max(0, min(load, self.nodes[node_id].capacity))
            # Record in segment tree
            self.seg_trees[node_id].update(self.nodes[node_id].density)

    def increment_load(self, node_id: str, delta: int = 1):
        if node_id in self.nodes:
            n = self.nodes[node_id]
            self.set_load(node_id, n.load + delta)

    # ── ALGORITHM 1: Dijkstra SSSP ─────────────────────────
    def dijkstra(self, src: str) -> tuple[dict, dict]:
        """
        Single-source shortest path from src.
        Edge weights are dynamic (density-aware).
        Returns: (dist dict, prev dict for path reconstruction)
        Time:  O((V+E) log V)
        Space: O(V)
        """
        INF = float("inf")
        dist: dict[str, float] = defaultdict(lambda: INF)
        prev: dict[str, Optional[str]] = {}
        dist[src] = 0.0

        # Min-heap: (cost, node_id)
        heap: list[tuple[float, str]] = [(0.0, src)]

        while heap:
            d, u = heapq.heappop(heap)
            if d > dist[u]:          # stale entry — skip
                continue
            for edge in self.adj.get(u, []):
                v = edge.dst
                if v not in self.nodes:
                    continue
                w = edge.effective_weight(self.nodes[v].density)
                nd = dist[u] + w
                if nd < dist[v]:
                    dist[v] = nd
                    prev[v] = u
                    heapq.heappush(heap, (nd, v))

        return dict(dist), prev

    def reconstruct_path(self, prev: dict, dst: str) -> list[str]:
        """Walk prev[] back to reconstruct shortest path. O(V)"""
        path = []
        cur = dst
        while cur in prev:
            path.append(cur)
            cur = prev[cur]
        path.append(cur)
        return list(reversed(path))

    def best_route(self, src: str, dst: str) -> dict:
        """Convenience: run Dijkstra and return structured result."""
        dist, prev = self.dijkstra(src)
        path = self.reconstruct_path(prev, dst) if dst in prev else [src]
        return {
            "src":       src,
            "dst":       dst,
            "path":      path,
            "cost":      round(dist.get(dst, float("inf")), 2),
            "reachable": dst in dist and dist[dst] < float("inf"),
        }

    # ── ALGORITHM 2: BFS Congestion Sweep ─────────────────
    def bfs_congestion_sweep(self, start: str) -> dict:
        """
        BFS from start: find ALL reachable zones,
        classify each as free / moderate / congested / full.
        Returns level-order traversal with congestion data.
        Time:  O(V + E)
        Space: O(V)
        """
        visited: set[str] = {start}
        queue: deque[tuple[str, int]] = deque([(start, 0)])
        levels: list[dict] = []
        congested_zones: list[str] = []
        at_risk_zones:   list[str] = []

        while queue:
            node_id, level = queue.popleft()
            z = self.nodes.get(node_id)
            if not z:
                continue

            entry = {**z.to_dict(), "bfs_level": level}
            levels.append(entry)

            if z.is_congested:
                congested_zones.append(node_id)
            elif z.density >= 0.5:
                at_risk_zones.append(node_id)

            for edge in self.adj.get(node_id, []):
                if edge.dst not in visited:
                    visited.add(edge.dst)
                    queue.append((edge.dst, level + 1))

        return {
            "traversal":       levels,
            "congested_zones": congested_zones,
            "at_risk_zones":   at_risk_zones,
            "total_visited":   len(visited),
        }

    # ── ALGORITHM 3: Tarjan SCC (DFS-based) ───────────────
    def tarjan_scc(self) -> list[list[str]]:
        """
        Find all strongly connected components.
        SCCs with size > 1 AND no exit edge = loop trap.
        Time:  O(V + E)
        Space: O(V)
        """
        index_counter = [0]
        index:   dict[str, int]  = {}
        lowlink: dict[str, int]  = {}
        on_stack: set[str] = set()
        stack: list[str] = []
        sccs: list[list[str]] = []

        def strongconnect(v: str):
            index[v] = lowlink[v] = index_counter[0]
            index_counter[0] += 1
            stack.append(v)
            on_stack.add(v)

            for edge in self.adj.get(v, []):
                w = edge.dst
                if w not in index:
                    strongconnect(w)
                    lowlink[v] = min(lowlink[v], lowlink.get(w, lowlink[v]))
                elif w in on_stack:
                    lowlink[v] = min(lowlink[v], index[w])

            if lowlink[v] == index[v]:
                scc = []
                while True:
                    w = stack.pop()
                    on_stack.discard(w)
                    scc.append(w)
                    if w == v:
                        break
                sccs.append(scc)

        for v in self.nodes:
            if v not in index:
                strongconnect(v)

        return sccs

    def find_loop_traps(self) -> list[dict]:
        """Return SCCs that have no outgoing exit edge (dead-end loops)."""
        sccs = self.tarjan_scc()
        traps = []
        for scc in sccs:
            if len(scc) < 2:
                continue
            scc_set = set(scc)
            # Check if any edge leaves this SCC
            has_exit = any(
                edge.dst not in scc_set
                for node in scc
                for edge in self.adj.get(node, [])
            )
            traps.append({
                "nodes":    scc,
                "is_trap":  not has_exit,
                "size":     len(scc),
            })
        return traps

    # ── ALGORITHM 4: Greedy Parking Allocator ─────────────
    def allocate_parking(self, from_node: str, vehicle_type: str) -> dict:
        """
        Greedy: find nearest available parking slot for given vehicle type.
        Uses Dijkstra distances + min-heap.
        Time:  O((V+E) log V) for Dijkstra + O(n log n) for allocation
        """
        required_type = f"parking_{vehicle_type}"   # parking_2w or parking_4w
        dist, prev = self.dijkstra(from_node)

        # Build min-heap of (cost, node_id) for compatible, non-full lots
        candidates: list[tuple[float, str]] = []
        for nid, zone in self.nodes.items():
            if zone.node_type == required_type and zone.load < zone.capacity:
                d = dist.get(nid, float("inf"))
                if d < float("inf"):
                    heapq.heappush(candidates, (d, nid))

        if not candidates:
            return {"success": False, "reason": f"No available {vehicle_type} parking reachable from {from_node}"}

        cost, slot = heapq.heappop(candidates)
        path = self.reconstruct_path(prev, slot)
        self.increment_load(slot)    # assign the vehicle

        return {
            "success":      True,
            "assigned_slot":slot,
            "path":         path,
            "cost":         round(cost, 2),
            "slot_load":    self.nodes[slot].load,
            "slot_cap":     self.nodes[slot].capacity,
        }

    # ── ALGORITHM 5: Bellman-Ford ──────────────────────────
    def bellman_ford(self, src: str) -> dict:
        """
        Handles negative-weight edges (e.g. incentive discounts).
        Detects negative cycles.
        Time:  O(V · E)
        Space: O(V)
        """
        INF = float("inf")
        dist = {n: INF for n in self.nodes}
        dist[src] = 0.0
        prev: dict[str, str] = {}

        V = len(self.nodes)
        all_edges = [(e.src, e.dst, e.effective_weight(self.nodes[e.dst].density))
                     for s in self.adj for e in self.adj[s]
                     if e.dst in self.nodes]

        for _ in range(V - 1):
            for u, v, w in all_edges:
                if dist[u] + w < dist[v]:
                    dist[v] = dist[u] + w
                    prev[v] = u

        # Detect negative cycles
        neg_cycles = []
        for u, v, w in all_edges:
            if dist[u] + w < dist[v]:
                neg_cycles.append((u, v))

        return {
            "distances":      {k: (round(v, 2) if v < INF else None) for k, v in dist.items()},
            "negative_cycles": neg_cycles,
            "has_neg_cycle":  len(neg_cycles) > 0,
        }

    # ── ALGORITHM 6: Floyd-Warshall (offline) ─────────────
    def floyd_warshall(self) -> dict:
        """
        All-pairs shortest paths. Used for offline infrastructure planning.
        Time:  O(V³)
        Space: O(V²)
        """
        nodes = list(self.nodes.keys())
        n = len(nodes)
        idx = {v: i for i, v in enumerate(nodes)}
        INF = float("inf")
        dp = [[INF] * n for _ in range(n)]

        for i in range(n):
            dp[i][i] = 0.0
        for src in self.adj:
            for edge in self.adj[src]:
                if src in idx and edge.dst in idx:
                    i, j = idx[src], idx[edge.dst]
                    w = edge.effective_weight(self.nodes[edge.dst].density)
                    dp[i][j] = min(dp[i][j], w)

        for k in range(n):
            for i in range(n):
                for j in range(n):
                    if dp[i][k] + dp[k][j] < dp[i][j]:
                        dp[i][j] = dp[i][k] + dp[k][j]

        result = {}
        for i, u in enumerate(nodes):
            result[u] = {}
            for j, v in enumerate(nodes):
                result[u][v] = round(dp[i][j], 2) if dp[i][j] < INF else None

        return result

    # ── Snapshot / Serialisation ───────────────────────────
    def snapshot(self) -> dict:
        """Full graph state for frontend rendering."""
        nodes_out = [z.to_dict() for z in self.nodes.values()]

        edges_out = []
        for src in self.adj:
            for e in self.adj[src]:
                if e.dst in self.nodes:
                    w = e.effective_weight(self.nodes[e.dst].density)
                    edges_out.append({
                        "src": e.src, "dst": e.dst,
                        "distance": e.distance,
                        "weight": round(w, 2),
                        "congested": self.nodes[e.dst].is_congested,
                    })

        bfs   = self.bfs_congestion_sweep(
            next((n for n, z in self.nodes.items() if z.node_type == "gate"), list(self.nodes)[0])
        )
        traps = self.find_loop_traps()

        return {
            "nodes":           nodes_out,
            "edges":           edges_out,
            "congested_zones": bfs["congested_zones"],
            "at_risk_zones":   bfs["at_risk_zones"],
            "loop_traps":      traps,
            "stats": {
                "total_vehicles": sum(z.load for z in self.nodes.values()),
                "total_capacity": sum(z.capacity for z in self.nodes.values()),
                "congested_count": sum(1 for z in self.nodes.values() if z.is_congested),
            }
        }
