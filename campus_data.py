"""
campus_data.py
══════════════
Defines the campus road network graph.
Edit this file to match your actual college layout.

Node types:
  gate         — entry/exit points (sources/sinks)
  intersection — road junctions
  parking_2w   — two-wheeler parking lots
  parking_4w   — four-wheeler parking lots
"""

from graph_engine import CampusGraph
import random


def build_campus_graph() -> CampusGraph:
    """
    Constructs the campus directed weighted graph G = (V, E).

    Nodes  V = {gates, intersections, parking zones}
    Edges  E = roads; weight = β·distance + α·density
    """
    g = CampusGraph()

    # ── NODES ──────────────────────────────────────────────
    # Gates (entry/exit)
    g.add_node("gate_main",   "gate",         capacity=50,  label="Main Gate")
    g.add_node("gate_north",  "gate",         capacity=30,  label="North Gate")
    g.add_node("gate_service","gate",         capacity=20,  label="Service Gate")

    # Intersections
    g.add_node("int_A",  "intersection", capacity=100, label="Junction A")
    g.add_node("int_B",  "intersection", capacity=80,  label="Junction B")
    g.add_node("int_C",  "intersection", capacity=60,  label="Junction C")
    g.add_node("int_D",  "intersection", capacity=70,  label="Junction D")
    g.add_node("int_E",  "intersection", capacity=50,  label="Junction E (Narrow)")

    # Two-wheeler parking
    g.add_node("2w_p1",  "parking_2w",   capacity=200, label="2W Parking — Block A")
    g.add_node("2w_p2",  "parking_2w",   capacity=150, label="2W Parking — Dept Row")
    g.add_node("2w_p3",  "parking_2w",   capacity=100, label="2W Parking — Canteen")

    # Four-wheeler parking
    g.add_node("4w_p1",  "parking_4w",   capacity=60,  label="4W Parking — Admin")
    g.add_node("4w_p2",  "parking_4w",   capacity=80,  label="4W Parking — Sports")
    g.add_node("4w_p3",  "parking_4w",   capacity=40,  label="4W Parking — Hostel")

    # ── EDGES (directed roads, distance = relative cost) ──
    # Main Gate → internal junctions
    g.add_edge("gate_main",    "int_A",      distance=2.0)
    g.add_edge("gate_main",    "int_B",      distance=3.5)

    # North Gate → internal
    g.add_edge("gate_north",   "int_A",      distance=1.5)
    g.add_edge("gate_north",   "int_D",      distance=2.0)

    # Service Gate → internal
    g.add_edge("gate_service", "int_E",      distance=1.0)
    g.add_edge("gate_service", "int_B",      distance=2.5)

    # Junctions ↔ junctions (campus roads)
    g.add_edge("int_A",  "int_B",            distance=2.0, bidirect=True)
    g.add_edge("int_A",  "int_C",            distance=1.5, bidirect=True)
    g.add_edge("int_B",  "int_D",            distance=2.5, bidirect=True)
    g.add_edge("int_C",  "int_D",            distance=3.0, bidirect=True)
    g.add_edge("int_D",  "int_E",            distance=1.0, bidirect=True)
    g.add_edge("int_C",  "int_E",            distance=2.0)   # one-way narrow lane

    # Junction → 2W Parking
    g.add_edge("int_A",  "2w_p1",            distance=1.0)
    g.add_edge("int_C",  "2w_p2",            distance=1.5)
    g.add_edge("int_E",  "2w_p3",            distance=0.5)
    g.add_edge("int_B",  "2w_p1",            distance=2.0)   # alt route

    # Junction → 4W Parking
    g.add_edge("int_B",  "4w_p1",            distance=1.0)
    g.add_edge("int_D",  "4w_p2",            distance=1.5)
    g.add_edge("int_E",  "4w_p3",            distance=2.0)
    g.add_edge("int_C",  "4w_p1",            distance=2.5)   # alt route

    # Exit roads (parking → gate for departure)
    g.add_edge("2w_p1",  "gate_main",        distance=2.5)
    g.add_edge("4w_p1",  "gate_main",        distance=2.0)
    g.add_edge("2w_p2",  "gate_north",       distance=2.0)
    g.add_edge("4w_p2",  "gate_north",       distance=2.5)
    g.add_edge("2w_p3",  "gate_service",     distance=1.5)
    g.add_edge("4w_p3",  "gate_service",     distance=1.5)

    return g


def apply_scenario(g: CampusGraph, scenario: str = "normal"):
    """
    Load pre-defined traffic scenarios to demonstrate the algorithms.
    """
    scenarios = {
        "normal": {
            "gate_main":    15,
            "gate_north":   8,
            "gate_service": 5,
            "int_A":        30,
            "int_B":        20,
            "int_C":        15,
            "int_D":        18,
            "int_E":        12,
            "2w_p1":        80,
            "2w_p2":        60,
            "2w_p3":        30,
            "4w_p1":        20,
            "4w_p2":        25,
            "4w_p3":        10,
        },
        "morning_rush": {
            "gate_main":    45,   # nearly saturated
            "gate_north":   25,
            "gate_service": 18,
            "int_A":        90,   # congested
            "int_B":        70,   # congested
            "int_C":        55,   # congested
            "int_D":        60,   # congested
            "int_E":        45,
            "2w_p1":        190,  # almost full
            "2w_p2":        140,
            "2w_p3":        90,
            "4w_p1":        55,   # congested
            "4w_p2":        70,   # congested
            "4w_p3":        38,
        },
        "convocation": {
            "gate_main":    50,   # FULL
            "gate_north":   30,   # FULL
            "gate_service": 20,   # FULL
            "int_A":        95,   # severely congested
            "int_B":        78,   # congested
            "int_C":        55,
            "int_D":        65,   # congested
            "int_E":        48,
            "2w_p1":        195,
            "2w_p2":        148,
            "2w_p3":        98,
            "4w_p1":        58,   # almost full
            "4w_p2":        79,   # congested
            "4w_p3":        39,
        },
        "free": {
            "gate_main":    5,
            "gate_north":   3,
            "gate_service": 2,
            "int_A":        10,
            "int_B":        8,
            "int_C":        5,
            "int_D":        6,
            "int_E":        4,
            "2w_p1":        20,
            "2w_p2":        15,
            "2w_p3":        10,
            "4w_p1":        5,
            "4w_p2":        8,
            "4w_p3":        3,
        },
    }

    loads = scenarios.get(scenario, scenarios["normal"])
    for node_id, load in loads.items():
        g.set_load(node_id, load)


def randomise_loads(g: CampusGraph, seed: int = None):
    """Randomise loads for demo / simulation purposes."""
    if seed is not None:
        random.seed(seed)
    for node_id, zone in g.nodes.items():
        g.set_load(node_id, random.randint(0, zone.capacity))
