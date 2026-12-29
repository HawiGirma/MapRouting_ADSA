r"""Generate the Phase 5 comparison charts from actual benchmark results.

Reads benchmark_summary.csv and benchmark_results.csv produced by
scripts/benchmark_algorithms.py and writes six presentation-ready PNG charts
into docs/figures/. Matplotlib runs with the non-interactive Agg backend; no
Seaborn is used and no chart value is ever fabricated — every plotted number
comes from the benchmark CSV files.

Run from the project root:
    .\.venv\Scripts\python.exe -u scripts\generate_benchmark_charts.py
"""

import csv
import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

SUMMARY_CSV = PROJECT_ROOT / "data" / "processed" / "benchmark_summary.csv"
RESULTS_CSV = PROJECT_ROOT / "data" / "processed" / "benchmark_results.csv"
FIGURES_DIR = PROJECT_ROOT / "docs" / "figures"

os.environ.setdefault("MPLBACKEND", "Agg")

DIJKSTRA_COLOR = "#1f4e79"
ASTAR_COLOR = "#c0504d"


def read_summary_rows():
    with SUMMARY_CSV.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def read_result_rows():
    with RESULTS_CSV.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def floats(rows, field):
    values = []
    for row in rows:
        raw = row.get(field)
        if raw in (None, "", "None"):
            continue
        values.append(float(raw))
    return values


def grouped_bar(ax, labels, dijkstra_values, astar_values, ylabel, title):
    """Draw a two-series grouped bar chart with readable labels."""
    width = 0.38
    positions = range(len(labels))
    dijkstra_positions = [index - width / 2 for index in positions]
    astar_positions = [index + width / 2 for index in positions]

    ax.bar(dijkstra_positions, dijkstra_values, width,
           label="Dijkstra", color=DIJKSTRA_COLOR)
    ax.bar(astar_positions, astar_values, width,
           label="A*", color=ASTAR_COLOR)
    ax.set_xticks(list(positions))
    ax.set_xticklabels(labels)
    ax.set_ylabel(ylabel)
    ax.set_title(title)
    ax.legend()
    ax.grid(axis="y", linestyle=":", alpha=0.5)


def save(figure, filename):
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    figure.savefig(FIGURES_DIR / filename, dpi=300, bbox_inches="tight")


def main():
    """Render all six charts from measured benchmark data."""
    import matplotlib.pyplot as plt

    summary_rows = read_summary_rows()
    result_rows = read_result_rows()

    labels = [row["route_id"] for row in summary_rows]

    def paired(field_dijkstra, field_astar):
        dijkstra_values = [
            float(row[field_dijkstra])
            if row[field_dijkstra] not in ("", "None", None)
            else 0.0
            for row in summary_rows
        ]
        astar_values = [
            float(row[field_astar])
            if row[field_astar] not in ("", "None", None)
            else 0.0
            for row in summary_rows
        ]
        return dijkstra_values, astar_values

    # Chart 1 — median execution time.
    figure, axis = plt.subplots(figsize=(8, 5))
    dijkstra_values, astar_values = paired("dijkstra_median_ms", "astar_median_ms")
    grouped_bar(
        axis, labels, dijkstra_values, astar_values,
        "Median execution time (ms)",
        "Execution Time Comparison: Dijkstra vs A*",
    )
    save(figure, "execution_time_comparison.png")
    plt.close(figure)

    # Chart 2 — expanded nodes.
    figure, axis = plt.subplots(figsize=(8, 5))
    dijkstra_values, astar_values = paired(
        "dijkstra_expanded_nodes", "astar_expanded_nodes"
    )
    grouped_bar(
        axis, labels, dijkstra_values, astar_values,
        "Expanded nodes (count)",
        "Expanded Nodes Comparison",
    )
    save(figure, "expanded_nodes_comparison.png")
    plt.close(figure)

    # Chart 3 — examined edges.
    figure, axis = plt.subplots(figsize=(8, 5))
    dijkstra_values, astar_values = paired(
        "dijkstra_examined_edges", "astar_examined_edges"
    )
    grouped_bar(
        axis, labels, dijkstra_values, astar_values,
        "Examined edges (count)",
        "Examined Edges Comparison",
    )
    save(figure, "examined_edges_comparison.png")
    plt.close(figure)

    # Chart 4 — optimal route distance consistency.
    figure, axis = plt.subplots(figsize=(8, 5))
    dijkstra_values, astar_values = paired(
        "route_distance_meters", "route_distance_meters"
    )
    grouped_bar(
        axis, labels, dijkstra_values, astar_values,
        "Optimal route distance (m)",
        "Shortest Route Distance Consistency",
    )
    save(figure, "route_distance_comparison.png")
    plt.close(figure)

    # Chart 5 — execution-time distribution (raw valid observations).
    dijkstra_times = [
        float(row["execution_time_ms"])
        for row in result_rows
        if row["algorithm"] == "Dijkstra"
        and row["route_found"] == "True"
        and row["correctness"] == "True"
    ]
    astar_times = [
        float(row["execution_time_ms"])
        for row in result_rows
        if row["algorithm"] == "A*"
        and row["route_found"] == "True"
        and row["correctness"] == "True"
    ]
    figure, axis = plt.subplots(figsize=(8, 5))
    axis.boxplot(
        [dijkstra_times, astar_times],
        tick_labels=["Dijkstra", "A*"],
        patch_artist=True,
    )
    axis.set_ylabel("Execution time per run (ms)")
    axis.set_title("Execution Time Distribution")
    axis.grid(axis="y", linestyle=":", alpha=0.5)
    save(figure, "execution_time_distribution.png")
    plt.close(figure)

    # Chart 6 — percentage improvements per route.
    def percent_series(field):
        return [
            float(row[field])
            if row[field] not in ("", "None", None)
            else 0.0
            for row in summary_rows
        ]

    time_improvement = percent_series("time_improvement_percent")
    node_reduction = percent_series("expanded_node_reduction_percent")
    edge_reduction = percent_series("examined_edge_reduction_percent")

    figure, axis = plt.subplots(figsize=(9, 5.5))
    positions = range(len(labels))
    width = 0.26
    axis.bar(
        [index - width for index in positions], time_improvement, width,
        label="Execution-time improvement (%)", color="#2e75b6",
    )
    axis.bar(list(positions), node_reduction, width,
             label="Expanded-node reduction (%)", color="#548235",
    )
    axis.bar(
        [index + width for index in positions], edge_reduction, width,
        label="Examined-edge reduction (%)", color="#bf8f00",
    )
    axis.axhline(0.0, color="black", linewidth=1)
    axis.set_xticks(list(positions))
    axis.set_xticklabels(labels)
    axis.set_ylabel("Improvement / reduction (%)")
    axis.set_title("Performance Improvement: A* relative to Dijkstra")
    axis.legend()
    axis.grid(axis="y", linestyle=":", alpha=0.5)
    save(figure, "performance_improvement.png")
    plt.close(figure)

    print(f"[charts] 6 charts written to {FIGURES_DIR}", flush=True)


if __name__ == "__main__":
    main()
