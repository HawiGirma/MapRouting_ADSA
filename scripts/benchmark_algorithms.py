r"""Execute the Phase 5 Dijkstra-versus-A* benchmark.

The benchmark loads the graph once, reuses one processed-graph instance for
every run, alternates algorithm order between repetitions to reduce ordering
bias, measures only the algorithm call with time.perf_counter(), verifies
correctness for every accepted run, and writes raw CSV rows, a route-level
summary CSV, an overall JSON summary, and environment metadata. A separate
tracemalloc pass records Python-traced peak memory per algorithm after all
timing runs so instrumentation never contaminates the timings.

Run from the project root:
    .\.venv\Scripts\python.exe -u scripts\benchmark_algorithms.py
"""

import csv
import json
import math
import os
import platform
import re
import subprocess
import sys
import time
import tracemalloc
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from algorithms.astar import astar  # noqa: E402
from algorithms.dijkstra import dijkstra  # noqa: E402
from algorithms.path_utils import validate_path  # noqa: E402
from graph.graph_builder import build_adjacency_list  # noqa: E402
from graph.graph_loader import load_road_network  # noqa: E402
from services.benchmark_analysis import (  # noqa: E402
    overall_summary,
    summarize_route_pair,
)

ROUTES_PATH = PROJECT_ROOT / "data" / "processed" / "benchmark_routes.json"
RESULTS_CSV = PROJECT_ROOT / "data" / "processed" / "benchmark_results.csv"
SUMMARY_CSV = PROJECT_ROOT / "data" / "processed" / "benchmark_summary.csv"
OVERALL_JSON = PROJECT_ROOT / "data" / "processed" / "benchmark_overall.json"
METADATA_JSON = PROJECT_ROOT / "data" / "processed" / "benchmark_metadata.json"
SUMMARY_TXT = PROJECT_ROOT / "data" / "processed" / "phase5_summary.txt"

NUMBER_OF_REPETITIONS = int(os.getenv("BENCHMARK_REPETITIONS", "10"))
NUMBER_OF_WARMUPS = int(os.getenv("BENCHMARK_WARMUPS", "2"))
MEASURE_MEMORY = os.getenv("BENCHMARK_MEMORY", "1") == "1"

ALGORITHMS = (
    ("Dijkstra", dijkstra),
    ("A*", astar),
)

RESULT_COLUMNS = [
    "route_id", "algorithm", "repetition", "source", "destination",
    "execution_time_ms", "route_distance_meters", "visited_nodes",
    "expanded_nodes", "examined_edges", "path_length", "route_found",
    "correctness",
]

SUMMARY_COLUMNS = [
    "route_id", "source", "destination",
    "dijkstra_median_ms", "astar_median_ms",
    "dijkstra_mean_ms", "astar_mean_ms",
    "dijkstra_std_ms", "astar_std_ms",
    "dijkstra_expanded_nodes", "astar_expanded_nodes",
    "dijkstra_examined_edges", "astar_examined_edges",
    "route_distance_meters",
    "time_improvement_percent",
    "expanded_node_reduction_percent",
    "examined_edge_reduction_percent",
    "speedup_ratio",
]


def timed_call(algorithm_function, processed, source, destination):
    """Run one algorithm call and return (result, measured_ms)."""
    start = time.perf_counter()
    result = algorithm_function(processed, source, destination)
    end = time.perf_counter()
    return result, (end - start) * 1000.0


def correctness_of(result, adjacency, source, destination, expected_distance):
    """Validate one run: found, valid directed path, equivalent distance."""
    if not result["found"]:
        return False
    path = result["path"]
    if path[0] != source or path[-1] != destination:
        return False
    try:
        validate_path(adjacency, path)
    except ValueError:
        return False
    return math.isclose(
        result["total_distance"], expected_distance, rel_tol=1e-9, abs_tol=1e-6
    )


def observation(route, algorithm_name, repetition, result, measured_ms, correct):
    """Build one CSV-ready raw observation row."""
    return {
        "route_id": route["route_id"],
        "algorithm": algorithm_name,
        "repetition": repetition,
        "source": route["source"],
        "destination": route["destination"],
        "execution_time_ms": measured_ms,
        "route_distance_meters": result["total_distance"],
        "visited_nodes": result["visited_nodes"],
        "expanded_nodes": result["expanded_nodes"],
        "examined_edges": result["examined_edges"],
        "path_length": len(result["path"]),
        "route_found": result["found"],
        "correctness": correct,
    }


def run_memory_pass(processed_graph, routes):
    """Measure Python-traced peak memory once per algorithm per route.

    Executed strictly after all timed repetitions so tracemalloc overhead
    cannot contaminate the timing results.
    """
    peaks = {"Dijkstra": [], "A*": []}
    for route in routes:
        for name, function in ALGORITHMS:
            tracemalloc.start()
            function(processed_graph, route["source"], route["destination"])
            peaks[name].append(tracemalloc.get_traced_memory()[1])
            tracemalloc.stop()
    return {
        name: (sum(values) / len(values)) if values else None
        for name, values in peaks.items()
    }


def run_unit_tests():
    """Run the pytest suite and return (passed, failed)."""
    completed = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "--no-header"],
        cwd=str(PROJECT_ROOT),
        capture_output=True,
        text=True,
        timeout=1200,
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


def main():
    """Execute the full benchmark and persist all artifacts."""
    original = load_road_network()
    processed = build_adjacency_list(original)

    routes_payload = json.loads(ROUTES_PATH.read_text(encoding="utf-8"))
    routes = routes_payload["routes"]

    raw_rows = []
    route_summaries = []

    for route in routes:
        source = route["source"]
        destination = route["destination"]
        expected_distance = route["verified_route_distance_meters"]

        # Warm-up runs are discarded and never compared with measured runs.
        for _ in range(NUMBER_OF_WARMUPS):
            for _, function in ALGORITHMS:
                function(processed, source, destination)

        route_dijkstra_runs = []
        route_astar_runs = []

        # Pre-run correctness gate for this route pair.
        gate_results = {}
        route_valid = True
        for name, function in ALGORITHMS:
            result, _ = timed_call(function, processed, source, destination)
            gate_results[name] = result
            if not correctness_of(result, processed.adjacency, source, destination, expected_distance):
                route_valid = False

        if route_valid:
            dijkstra_distance = gate_results["Dijkstra"]["total_distance"]
            astar_distance = gate_results["A*"]["total_distance"]
            distances_match = math.isclose(
                dijkstra_distance, astar_distance, rel_tol=1e-9, abs_tol=1e-6
            )
            if not distances_match:
                route_valid = False

        if not route_valid:
            print(
                f"[benchmark] Route {route['route_id']} FAILED correctness "
                "verification; recorded as invalid, no measured runs taken.",
                flush=True,
            )
            for name, function in ALGORITHMS:
                result, _ = timed_call(function, processed, source, destination)
                raw_rows.append(
                    observation(route, name, 0, result, 0.0, False)
                )
                (route_dijkstra_runs if name == "Dijkstra" else route_astar_runs).append(
                    raw_rows[-1]
                )
            route_summaries.append(
                summarize_route_pair(
                    route["route_id"], source, destination,
                    route_dijkstra_runs, route_astar_runs,
                )
            )
            continue

        for repetition in range(1, NUMBER_OF_REPETITIONS + 1):
            order = ALGORITHMS if repetition % 2 == 1 else tuple(reversed(ALGORITHMS))
            for name, function in order:
                result, measured_ms = timed_call(
                    function, processed, source, destination
                )
                correct = correctness_of(
                    result, processed.adjacency, source, destination,
                    expected_distance,
                )
                row = observation(route, name, repetition, result, measured_ms, correct)
                raw_rows.append(row)
                (route_dijkstra_runs if name == "Dijkstra" else route_astar_runs).append(row)

        route_summaries.append(
            summarize_route_pair(
                route["route_id"], source, destination,
                route_dijkstra_runs, route_astar_runs,
            )
        )
        summary = route_summaries[-1]
        print(
            f"[benchmark] {route['route_id']}: Dijkstra median "
            f"{summary['dijkstra_median_ms']:.4f} ms, A* median "
            f"{summary['astar_median_ms']:.4f} ms, expansions "
            f"{summary['dijkstra_expanded_nodes']:.0f} vs "
            f"{summary['astar_expanded_nodes']:.0f}",
            flush=True,
        )

    overall = overall_summary(route_summaries)
    memory_peaks = (
        run_memory_pass(processed, routes) if MEASURE_MEMORY else None
    )
    overall["python_traced_peak_memory_bytes"] = memory_peaks

    RESULTS_CSV.parent.mkdir(parents=True, exist_ok=True)
    with RESULTS_CSV.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=RESULT_COLUMNS)
        writer.writeheader()
        writer.writerows(raw_rows)

    with SUMMARY_CSV.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=SUMMARY_COLUMNS)
        writer.writeheader()
        for summary in route_summaries:
            row = {column: summary.get(column) for column in SUMMARY_COLUMNS}
            row["route_distance_meters"] = summary.get(
                "dijkstra_route_distance_meters"
            )
            writer.writerow(row)

    OVERALL_JSON.write_text(json.dumps(overall, indent=2), encoding="utf-8")

    processor = platform.processor() or "unavailable"
    metadata = {
        "python_version": sys.version,
        "operating_system": platform.platform(),
        "machine_architecture": platform.machine(),
        "processor": processor,
        "benchmark_datetime_utc": time.strftime(
            "%Y-%m-%dT%H:%M:%SZ", time.gmtime()
        ),
        "dataset_identifier": "addis_ababa_roads.graphml (AASTU 4 km radius)",
        "original_graph_nodes": original.number_of_nodes(),
        "processed_graph_nodes": processed.node_count,
        "processed_directed_edges": processed.selected_edge_count,
        "route_pair_count": len(routes),
        "warmup_runs_per_algorithm_per_route": NUMBER_OF_WARMUPS,
        "measured_repetitions_per_algorithm_per_route": NUMBER_OF_REPETITIONS,
        "algorithms": ["Dijkstra", "A*"],
        "timing_method": "time.perf_counter() around the algorithm call only",
        "metric_definitions": (
            "visited_nodes: unique nodes encountered; expanded_nodes: nodes "
            "whose outgoing edges were scanned; examined_edges: outgoing "
            "adjacency entries inspected; identical definitions for both "
            "algorithms as documented in algorithms/path_utils.py"
        ),
        "execution_order": "algorithm order alternated between repetitions",
        "memory_measurement": (
            "tracemalloc Python-traced peak bytes, measured in a separate "
            "pass after all timing runs"
            if MEASURE_MEMORY
            else "disabled"
        ),
        "aggregation_method": (
            "per-route medians first; overall time is the mean of per-route "
            "medians with equal weight per route; node/edge figures are means "
            "of per-route deterministic counts"
        ),
        "selection_seed": routes_payload.get("selection_seed"),
    }
    METADATA_JSON.write_text(json.dumps(metadata, indent=2), encoding="utf-8")

    passed, failed = run_unit_tests()

    figures_dir = PROJECT_ROOT / "docs" / "figures"
    chart_count = (
        len(list(figures_dir.glob("*.png"))) if figures_dir.exists() else 0
    )
    report_path = PROJECT_ROOT / "docs" / "phase5_performance_report.md"
    report_status = "written" if report_path.exists() else "pending generation"

    invalid_routes = overall["invalid_route_pairs"]
    phase5_pass = bool(
        invalid_routes == 0
        and overall["equivalent_route_distances"]
        and failed == 0
        and RESULTS_CSV.exists()
        and SUMMARY_CSV.exists()
        and OVERALL_JSON.exists()
        and METADATA_JSON.exists()
    )

    lines = [
        "PHASE 5 — PERFORMANCE EXPERIMENT SUMMARY",
        "=========================================",
        "",
        "DATASET:",
        f"Original nodes: {original.number_of_nodes()}",
        f"Processed nodes: {processed.node_count}",
        f"Processed directed edges: {processed.selected_edge_count}",
        "",
        "EXPERIMENT CONFIGURATION:",
        f"Route pairs: {len(routes)}",
        f"Warm-up runs per algorithm per route: {NUMBER_OF_WARMUPS}",
        f"Measured repetitions: {NUMBER_OF_REPETITIONS}",
        "",
        "CORRECTNESS:",
        f"Successful Dijkstra runs: {overall['successful_dijkstra_runs']}",
        f"Successful A* runs: {overall['successful_astar_runs']}",
        f"Equivalent route distances: {overall['equivalent_route_distances']}",
        f"Invalid routes: {invalid_routes}",
        "",
        "OVERALL RESULTS:",
        "",
        "Dijkstra:",
        f"Mean per-route median time: {overall['dijkstra']['mean_per_route_median_ms']} ms",
        f"Mean expanded nodes: {overall['dijkstra']['mean_expanded_nodes']}",
        f"Mean examined edges: {overall['dijkstra']['mean_examined_edges']}",
        "",
        "A*:",
        f"Mean per-route median time: {overall['astar']['mean_per_route_median_ms']} ms",
        f"Mean expanded nodes: {overall['astar']['mean_expanded_nodes']}",
        f"Mean examined edges: {overall['astar']['mean_examined_edges']}",
        "",
        "PERFORMANCE COMPARISON:",
        f"Median-based time improvement: {overall['median_based_time_improvement_percent']} %",
        f"Expanded-node reduction: {overall['mean_expanded_node_reduction_percent']} %",
        f"Examined-edge reduction: {overall['mean_examined_edge_reduction_percent']} %",
        f"Speedup ratio: {overall['median_based_speedup_ratio']}",
        "",
        "GENERATED OUTPUTS:",
        f"Raw CSV: {'written' if RESULTS_CSV.exists() else 'missing'}",
        f"Summary CSV: {'written' if SUMMARY_CSV.exists() else 'missing'}",
        f"Overall JSON: {'written' if OVERALL_JSON.exists() else 'missing'}",
        f"Metadata JSON: {'written' if METADATA_JSON.exists() else 'missing'}",
        f"Charts: {chart_count}",
        f"Performance report: {report_status}",
        "",
        "UNIT TESTS:",
        f"Passed: {passed}",
        f"Failed: {failed}",
        "",
        f"PHASE 5: {'PASS' if phase5_pass else 'FAIL'}",
    ]
    text = "\n".join(lines) + "\n"
    SUMMARY_TXT.write_text(text, encoding="utf-8")
    print(text, flush=True)
    print(f"Summary written to {SUMMARY_TXT}", flush=True)

    if not phase5_pass:
        sys.exit(1)


if __name__ == "__main__":
    main()
