r"""Verify Dijkstra and A* on the real AASTU road-network dataset.

Phase 4 verification script. Loads the original GraphML through the existing
Phase 3 interfaces, builds the processed graph once, selects a source and
destination pair with a confirmed directed route near AASTU, runs both
algorithms, validates both paths, compares their distances, and reports the
pytest suite outcome. Every printed number comes from actual execution.

Run from the project root:
    .\.venv\Scripts\python.exe -u scripts\test_routing.py
"""

import re
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from algorithms.astar import astar  # noqa: E402
from algorithms.dijkstra import dijkstra  # noqa: E402
from algorithms.path_utils import validate_path  # noqa: E402
from graph.graph_builder import build_adjacency_list  # noqa: E402
from graph.graph_loader import load_road_network  # noqa: E402
from graph.node_finder import find_nearest_node  # noqa: E402

REPORT_PATH = PROJECT_ROOT / "data" / "processed" / "phase4_routing_verification.txt"

# Deterministic destination probes around the AASTU center, in degrees.
DESTINATION_OFFSETS = [
    (0.025, 0.020),
    (0.030, 0.025),
    (-0.020, 0.030),
    (0.015, -0.035),
    (0.040, 0.000),
]


def read_center_from_download_report():
    """Return (lat, lng) recorded by the Phase 2 download report."""
    report = PROJECT_ROOT / "data" / "raw" / "download_report.txt"
    lat = lng = None
    for line in report.read_text(encoding="utf-8").splitlines():
        if line.startswith("center_lat:"):
            lat = float(line.split(":", 1)[1])
        elif line.startswith("center_lng:"):
            lng = float(line.split(":", 1)[1])
    if lat is None or lng is None:
        raise RuntimeError("Could not read the AASTU center from the download report.")
    return lat, lng


def run_unit_tests():
    """Run the pytest suite and return (passed, failed)."""
    completed = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "--no-header"],
        cwd=str(PROJECT_ROOT),
        capture_output=True,
        text=True,
        timeout=900,
    )
    output = completed.stdout + completed.stderr
    passed_match = re.search(r"(\d+) passed", output)
    failed_match = re.search(r"(\d+) failed", output)
    error_match = re.search(r"(\d+) error", output)
    passed = int(passed_match.group(1)) if passed_match else 0
    failed = (int(failed_match.group(1)) if failed_match else 0) + (
        int(error_match.group(1)) if error_match else 0
    )
    return passed, failed


def format_result(label, result):
    """Return report lines for one algorithm result."""
    return [
        f"{label}:",
        f"Route found: {result['found']}",
        f"Route distance: {result['total_distance']} meters",
        f"Execution time: {result['execution_time_ms']} ms",
        f"Visited nodes: {result['visited_nodes']}",
        f"Expanded nodes: {result['expanded_nodes']}",
        f"Examined edges: {result['examined_edges']}",
        f"Path length: {len(result['path'])}",
    ]


def main():
    """Execute the Phase 4 real-dataset verification."""
    original = load_road_network()
    processed = build_adjacency_list(original)

    center_lat, center_lng = read_center_from_download_report()
    source_node, _, _ = find_nearest_node(original, center_lat, center_lng)

    destination_node = None
    for lat_offset, lng_offset in DESTINATION_OFFSETS:
        candidate, _, _ = find_nearest_node(
            original, center_lat + lat_offset, center_lng + lng_offset
        )
        if candidate == source_node:
            continue
        probe = dijkstra(processed, source_node, candidate)
        if probe["found"]:
            destination_node = candidate
            break
    if destination_node is None:
        raise RuntimeError(
            "No destination with a confirmed directed route from the source; "
            "adjust DESTINATION_OFFSETS."
        )

    dijkstra_result = dijkstra(processed, source_node, destination_node)
    astar_result = astar(processed, source_node, destination_node)

    dijkstra_path_valid = True
    astar_path_valid = True
    try:
        validate_path(processed.adjacency, dijkstra_result["path"])
    except ValueError:
        dijkstra_path_valid = False
    try:
        validate_path(processed.adjacency, astar_result["path"])
    except ValueError:
        astar_path_valid = False

    both_found = bool(dijkstra_result["found"] and astar_result["found"])
    distances_equivalent = bool(
        both_found
        and dijkstra_result["total_distance"] is not None
        and astar_result["total_distance"] is not None
        and abs(dijkstra_result["total_distance"] - astar_result["total_distance"])
        <= max(1e-6, 1e-9 * abs(dijkstra_result["total_distance"]))
    )

    passed, failed = run_unit_tests()

    lines = [
        "PHASE 4 — ROUTING ALGORITHM VERIFICATION",
        "========================================",
        "",
        "Dataset:",
        f"Original nodes: {original.number_of_nodes()}",
        f"Processed nodes: {processed.node_count}",
        f"Processed directed edges: {processed.selected_edge_count}",
        "",
        "SOURCE:",
        f"{source_node}",
        "",
        "DESTINATION:",
        f"{destination_node}",
        "",
    ]
    lines.extend(format_result("DIJKSTRA", dijkstra_result))
    lines.append("")
    lines.extend(format_result("A*", astar_result))
    lines.extend(
        [
            "",
            "CORRECTNESS:",
            f"Both algorithms found a route: {both_found}",
            f"Route distances equivalent: {distances_equivalent}",
            f"Dijkstra path valid: {dijkstra_path_valid}",
            f"A* path valid: {astar_path_valid}",
            "",
            "UNIT TESTS:",
            f"{passed}",
            f"{failed}",
            "",
        ]
    )

    phase4_pass = bool(
        both_found
        and distances_equivalent
        and dijkstra_path_valid
        and astar_path_valid
        and failed == 0
    )
    lines.append(f"PHASE 4: {'PASS' if phase4_pass else 'FAIL'}")

    output = "\n".join(lines) + "\n"
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(output, encoding="utf-8")
    print(output, flush=True)
    print(f"Verification report written to {REPORT_PATH}", flush=True)

    if not phase4_pass:
        sys.exit(1)


if __name__ == "__main__":
    main()
