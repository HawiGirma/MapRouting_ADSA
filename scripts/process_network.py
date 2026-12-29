r"""Build and validate the processed routing graph from the raw dataset.

Phase 3 verification script. Loads the original GraphML, constructs the
adjacency-list graph, validates it, persists a JSON snapshot without Shapely
geometry, and prints a processing summary computed from the real dataset.

Run from the project root:
    .\.venv\Scripts\python.exe -u scripts\process_network.py
"""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from graph.graph_builder import build_adjacency_list, save_processed_snapshot  # noqa: E402
from graph.graph_loader import load_road_network  # noqa: E402
from graph.graph_validator import validate_processed_graph  # noqa: E402

PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
SNAPSHOT_PATH = PROCESSED_DIR / "processed_graph.json"
SUMMARY_PATH = PROCESSED_DIR / "processing_summary.txt"


def main():
    """Load, build, validate, persist, and summarize the routing graph."""
    original = load_road_network()
    original_nodes = original.number_of_nodes()
    original_edges = original.number_of_edges()
    print(f"[process] original graph loaded: {original_nodes} nodes, {original_edges} edges", flush=True)

    processed = build_adjacency_list(original)
    print("[process] adjacency list built", flush=True)

    report = validate_processed_graph(processed)
    valid_coordinates = len(processed.coordinates)
    missing_coordinates = len(processed.nodes_missing_coordinates)

    save_processed_snapshot(processed, SNAPSHOT_PATH)
    print(f"[process] snapshot saved to {SNAPSHOT_PATH}", flush=True)

    lines = [
        "PHASE 3 — GRAPH PROCESSING SUMMARY",
        "==================================",
        "",
        "Original graph:",
        f"Nodes: {original_nodes}",
        f"Edges: {original_edges}",
        f"Type: {type(original).__name__}",
        f"Directed: {original.is_directed()}",
        "",
        "Processed graph:",
        f"Nodes: {processed.node_count}",
        f"Directed adjacency edges: {processed.selected_edge_count}",
        f"Parallel edges reduced: {processed.parallel_edge_reductions}",
        "",
        "Validation:",
        f"Critical errors: {len(report['critical'])}",
        f"Warnings: {len(report['warnings'])}",
        f"Status: {report['status']}",
        "",
        "Coordinates:",
        f"Valid coordinate count: {valid_coordinates}",
        f"Missing coordinate nodes: {missing_coordinates}",
        "",
        f"Phase 3: {report['status']}",
    ]
    for message in report["critical"]:
        lines.append(f"[CRITICAL] {message}")
    for message in report["warnings"]:
        lines.append(f"[WARNING] {message}")

    summary = "\n".join(lines) + "\n"
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    SUMMARY_PATH.write_text(summary, encoding="utf-8")
    print(summary, flush=True)
    print(f"Summary written to {SUMMARY_PATH}", flush=True)

    if report["status"] != "PASS":
        sys.exit(1)


if __name__ == "__main__":
    main()
