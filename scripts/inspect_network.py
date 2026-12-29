r"""Inspect, validate, and visualize the downloaded AASTU road network.

Phase 2 script. Loads the GraphML file produced by download_network.py,
computes connectivity, road-length, and geographic statistics, runs the
reusable graph validations, and saves a static network preview image.

Run from the project root:
    .\.venv\Scripts\python.exe scripts\inspect_network.py
"""

import json
import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from graph.graph_validator import format_report, validate_graph  # noqa: E402

RAW_DIR = PROJECT_ROOT / "data" / "raw"
GRAPHML_PATH = RAW_DIR / "addis_ababa_roads.graphml"
STATS_PATH = RAW_DIR / "network_stats.json"
REPORT_PATH = RAW_DIR / "inspection_report.txt"
PREVIEW_PATH = RAW_DIR / "network_preview.png"

# Preview rendering can be skipped with INSPECT_SKIP_PLOT=1 (diagnostics aid).
SKIP_PLOT = os.getenv("INSPECT_SKIP_PLOT", "0") == "1"


def stage(message):
    """Print a flushed progress line so stalls are visible immediately."""
    print(f"[inspect] {message}", flush=True)

# Use a non-interactive backend so plotting works on headless Windows runs.
os.environ.setdefault("MPLBACKEND", "Agg")


def load_graph():
    """Load the saved GraphML as an OSMnx MultiDiGraph."""
    import osmnx as ox

    return ox.load_graphml(str(GRAPHML_PATH))


def connectivity_stats(graph):
    """Compute weak/strong component counts and largest weak component size."""
    import networkx as nx

    weak_components = list(nx.weakly_connected_components(graph))
    strong_count = nx.number_strongly_connected_components(graph)
    largest_weak = max((len(c) for c in weak_components), default=0)
    return len(weak_components), strong_count, largest_weak


def length_stats(graph):
    """Compute road-length statistics over valid edge lengths only."""
    lengths = []
    for _, _, _, data in graph.edges(keys=True, data=True):
        length = data.get("length")
        if isinstance(length, (int, float)) and length == length:  # NaN check.
            lengths.append(float(length))
    if not lengths:
        return {"edges_with_valid_length": 0}
    return {
        "edges_with_valid_length": len(lengths),
        "min_length_meters": min(lengths),
        "max_length_meters": max(lengths),
        "avg_length_meters": sum(lengths) / len(lengths),
    }


def geographic_bounds(graph):
    """Compute the bounding box of node coordinates."""
    lats = []
    lngs = []
    for _, data in graph.nodes(data=True):
        lat, lng = data.get("y"), data.get("x")
        if isinstance(lat, (int, float)) and isinstance(lng, (int, float)):
            lats.append(float(lat))
            lngs.append(float(lng))
    if not lats:
        return None
    return {
        "min_lat": min(lats),
        "max_lat": max(lats),
        "min_lng": min(lngs),
        "max_lng": max(lngs),
    }


def sample_nodes(graph, count=5):
    """Return a few nodes with their coordinates for the report."""
    samples = []
    for node, data in list(graph.nodes(data=True))[:count]:
        samples.append(
            {
                "node": int(node),
                "lat": float(data.get("y")),
                "lng": float(data.get("x")),
            }
        )
    return samples


def sample_edges(graph, count=5):
    """Return a few edges with key, length, and road type for the report."""
    samples = []
    for u, v, key, data in list(graph.edges(keys=True, data=True))[:count]:
        length = data.get("length")
        samples.append(
            {
                "source": int(u),
                "destination": int(v),
                "key": int(key),
                "length_meters": float(length) if length is not None else None,
                "highway": data.get("highway"),
            }
        )
    return samples


def render_preview(graph):
    """Save a static white-background preview of the network."""
    import osmnx as ox

    ox.plot_graph(
        graph,
        bgcolor="white",
        node_size=0,  # No node markers; roads only.
        edge_color="#333333",
        edge_linewidth=0.6,
        show=False,
        close=False,
        save=True,
        filepath=str(PREVIEW_PATH),
        dpi=300,
    )


def main():
    """Inspect the dataset and write machine- and human-readable outputs."""
    if not GRAPHML_PATH.exists():
        message = f"[ERROR] {GRAPHML_PATH} not found. Run download_network.py first."
        print(message, flush=True)
        sys.exit(1)

    stage("Loading GraphML")

    graph = load_graph()
    stage("GraphML loaded")

    weak_count, strong_count, largest_weak = connectivity_stats(graph)
    stage("Connectivity statistics computed")
    lengths = length_stats(graph)
    stage("Edge-length statistics computed")
    bounds = geographic_bounds(graph)
    stats = {
        "graph_type": type(graph).__name__,
        "directed": bool(graph.is_directed()),
        "multigraph": bool(graph.is_multigraph()),
        "nodes": graph.number_of_nodes(),
        "edges": graph.number_of_edges(),
        "weakly_connected_components": weak_count,
        "strongly_connected_components": strong_count,
        "largest_weak_component_nodes": largest_weak,
        **{k: v for k, v in lengths.items()},
        **(bounds or {}),
        "sample_nodes": sample_nodes(graph),
        "sample_edges": sample_edges(graph),
    }

    report = validate_graph(graph)
    stage("Validation finished")
    stats["validation_critical_errors"] = len(report["critical"])
    stats["validation_warnings"] = len(report["warnings"])

    STATS_PATH.write_text(json.dumps(stats, indent=2), encoding="utf-8")

    lines = [
        "AASTU road-network inspection report",
        "=" * 40,
        f"graph_type: {stats['graph_type']}",
        f"directed: {stats['directed']}",
        f"multigraph: {stats['multigraph']}",
        f"nodes: {stats['nodes']}",
        f"edges: {stats['edges']}",
        f"weakly_connected_components: {weak_count}",
        f"strongly_connected_components: {strong_count}",
        f"largest_weak_component_nodes: {largest_weak}",
    ]
    for key in (
        "edges_with_valid_length",
        "min_length_meters",
        "max_length_meters",
        "avg_length_meters",
    ):
        lines.append(f"{key}: {lengths.get(key, 'unavailable')}")
    if bounds:
        lines.append(f"min_lat: {bounds['min_lat']}")
        lines.append(f"max_lat: {bounds['max_lat']}")
        lines.append(f"min_lng: {bounds['min_lng']}")
        lines.append(f"max_lng: {bounds['max_lng']}")
    else:
        lines.append("geographic_bounds: unavailable")
    lines.append("sample_nodes:")
    lines.extend(f"  {item}" for item in stats["sample_nodes"])
    lines.append("sample_edges:")
    lines.extend(f"  {item}" for item in stats["sample_edges"])
    lines.append("validation:")
    lines.append(format_report(report))
    REPORT_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines), flush=True)

    if SKIP_PLOT:
        print("[inspect] preview skipped by INSPECT_SKIP_PLOT", flush=True)
        return
    try:
        stage("Rendering preview")
        render_preview(graph)
        stage(f"Network preview saved to {PREVIEW_PATH}")
    except Exception as exc:
        print(f"[WARNING] Preview rendering failed: {exc}", flush=True)

    print(f"Stats JSON written to {STATS_PATH}", flush=True)
    print(f"Inspection report written to {REPORT_PATH}", flush=True)


if __name__ == "__main__":
    main()
