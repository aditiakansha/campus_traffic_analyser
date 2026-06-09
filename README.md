# Campus Traffic Analyser
### Design & Analysis of Algorithms — Project

A real-time campus traffic monitoring system backed by graph algorithms.
Runs a Flask web server with a Canvas-based visualisation dashboard.

---

## Project Structure

```
campus_traffic/
│
├── graph_engine.py      ← Core DSA: all data structures + algorithms
├── campus_data.py       ← Campus graph definition + traffic scenarios
├── app.py               ← Flask web server + REST API routes
├── requirements.txt     ← Python dependencies
│
├── templates/
│   └── index.html       ← Dashboard HTML
│
└── static/
    ├── css/
    │   └── style.css    ← Dashboard styles
    └── js/
        ├── graph.js     ← Canvas graph renderer
        ├── api.js       ← API client (fetch wrappers)
        └── app.js       ← UI controller + result rendering
```

---

## How to Run

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Start the server
python app.py

# 3. Open in browser
# http://127.0.0.1:5000
```

---

## API Endpoints

| Method | Route              | Description                          |
|--------|--------------------|--------------------------------------|
| GET    | `/api/graph`       | Full graph snapshot (nodes + edges)  |
| GET    | `/api/route`       | Dijkstra shortest path               |
| GET    | `/api/bfs`         | BFS congestion sweep                 |
| GET    | `/api/scc`         | Tarjan SCC loop detection            |
| GET    | `/api/parking`     | Greedy parking slot allocator        |
| GET    | `/api/bellman`     | Bellman-Ford (negative edges)        |
| GET    | `/api/floyd`       | Floyd-Warshall all-pairs matrix      |
| POST   | `/api/load`        | Update zone vehicle count            |
| POST   | `/api/scenario`    | Apply preset traffic scenario        |
| POST   | `/api/randomise`   | Randomise zone loads                 |

---

## DSA Concepts Used

| Concept               | File              | Location                     |
|-----------------------|-------------------|------------------------------|
| Directed Weighted Graph | graph_engine.py | `CampusGraph` class          |
| Adjacency List        | graph_engine.py   | `self.adj` dict              |
| Min-Heap / Priority Q | graph_engine.py   | `dijkstra()` method          |
| FIFO Queue (deque)    | graph_engine.py   | `bfs_congestion_sweep()`     |
| Stack (DFS)           | graph_engine.py   | `tarjan_scc()` method        |
| Hash Map              | graph_engine.py   | `self.nodes` dict            |
| Segment Tree          | graph_engine.py   | `SegmentTree` class          |
| Dijkstra SSSP         | graph_engine.py   | `dijkstra()`                 |
| BFS                   | graph_engine.py   | `bfs_congestion_sweep()`     |
| Tarjan SCC            | graph_engine.py   | `tarjan_scc()`               |
| Greedy + Heap         | graph_engine.py   | `allocate_parking()`         |
| Bellman-Ford          | graph_engine.py   | `bellman_ford()`             |
| Floyd-Warshall        | graph_engine.py   | `floyd_warshall()`           |

---

## Traffic Scenarios

- **Normal** — typical weekday load
- **Morning Rush** — 8–9 AM peak, most zones congested
- **Convocation** — all gates full, parent vehicles
- **Campus Free** — weekend / holiday, minimal load
