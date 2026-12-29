"""Statistical analysis for the Phase 5 Dijkstra-versus-A* benchmark.

Pure functions over small observation dictionaries; nothing here touches the
road network, so every routine is unit-testable with artificial data.

Observation field contract (one measured algorithm run):

    execution_time_ms   float >= 0
    route_distance_meters  float or None
    visited_nodes       int >= 0
    expanded_nodes      int >= 0
    examined_edges      int >= 0
    path_length         int >= 1 when a route was found
    route_found         bool
    correctness        bool

Statistics use the sample standard deviation (statistics.stdev) because the
measured repetitions are treated as a sample of the algorithm's timing
behavior, not as an exhaustive population.
"""

import math
import statistics
from typing import Any, Dict, List, Optional, Sequence

TIME_FIELDS = ("execution_time_ms",)


def validate_observation(record: Dict[str, Any]) -> List[str]:
    """Return a list of problems found in one benchmark observation."""
    issues: List[str] = []

    required = [
        "algorithm", "route_id", "execution_time_ms", "visited_nodes",
        "expanded_nodes", "examined_edges", "path_length", "route_found",
        "correctness",
    ]
    for field in required:
        if field not in record:
            issues.append(f"missing field {field}")

    time_value = record.get("execution_time_ms")
    if time_value is not None:
        if isinstance(time_value, bool) or not isinstance(time_value, (int, float)):
            issues.append("execution_time_ms is non-numeric")
        elif not math.isfinite(float(time_value)) or float(time_value) < 0:
            issues.append("execution_time_ms is negative or non-finite")

    for field in ("visited_nodes", "expanded_nodes", "examined_edges"):
        value = record.get(field)
        if value is not None and (isinstance(value, bool) or not isinstance(value, int) or value < 0):
            issues.append(f"{field} must be a non-negative integer")

    if record.get("route_found") is True:
        if not isinstance(record.get("path_length"), int) or record.get("path_length", 0) < 1:
            issues.append("path_length must be >= 1 for a found route")
        if record.get("route_distance_meters") is None:
            issues.append("route_distance_meters missing for a found route")

    return issues


def _valid_times(runs: Sequence[Dict[str, Any]]) -> List[float]:
    """Extract usable timing observations, ignoring failed or malformed runs."""
    times: List[float] = []
    for run in runs:
        if not run.get("route_found") or not run.get("correctness"):
            continue
        value = run.get("execution_time_ms")
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            continue
        if not math.isfinite(float(value)) or float(value) < 0:
            continue
        times.append(float(value))
    return times


def summarize_times(times: Sequence[float]) -> Dict[str, Optional[float]]:
    """Summarize timing observations with mean, median, sample stdev, min/max.

    An observation is accepted only when it is a numeric, finite,
    non-negative, non-boolean value; zero is valid. Invalid observations are
    excluded from the count and from every statistic.
    """
    values: List[float] = []
    for value in times:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            continue
        numeric = float(value)
        if not math.isfinite(numeric) or numeric < 0:
            continue
        values.append(numeric)
    if not values:
        return {
            "count": 0, "mean": None, "median": None, "stdev": None,
            "min": None, "max": None,
        }
    return {
        "count": len(values),
        "mean": statistics.mean(values),
        "median": statistics.median(values),
        "stdev": statistics.stdev(values) if len(values) >= 2 else 0.0,
        "min": min(values),
        "max": max(values),
    }


def _mean_of_field(runs: Sequence[Dict[str, Any]], field: str) -> Optional[float]:
    """Mean of a deterministic metric over successful runs, else None."""
    values = [
        float(run[field])
        for run in runs
        if run.get("route_found") and run.get("correctness")
        and isinstance(run.get(field), (int, float))
        and not isinstance(run.get(field), bool)
    ]
    return statistics.mean(values) if values else None


def _distance_of_successful(runs: Sequence[Dict[str, Any]]) -> Optional[float]:
    for run in runs:
        if run.get("route_found") and run.get("correctness"):
            distance = run.get("route_distance_meters")
            if isinstance(distance, (int, float)):
                return float(distance)
    return None


def time_improvement_percent(dijkstra_ms: Optional[float], astar_ms: Optional[float]) -> Optional[float]:
    """(T_D - T_A) / T_D * 100; None when inputs are missing or T_D is zero."""
    if dijkstra_ms is None or astar_ms is None:
        return None
    if dijkstra_ms == 0:
        return None
    return (dijkstra_ms - astar_ms) / dijkstra_ms * 100.0


def node_reduction_percent(dijkstra_nodes: Optional[float], astar_nodes: Optional[float]) -> Optional[float]:
    """(N_D - N_A) / N_D * 100; None when inputs are missing or N_D is zero."""
    if dijkstra_nodes is None or astar_nodes is None or dijkstra_nodes == 0:
        return None
    return (dijkstra_nodes - astar_nodes) / dijkstra_nodes * 100.0


def edge_reduction_percent(dijkstra_edges: Optional[float], astar_edges: Optional[float]) -> Optional[float]:
    """(E_D - E_A) / E_D * 100; None when inputs are missing or E_D is zero."""
    if dijkstra_edges is None or astar_edges is None or dijkstra_edges == 0:
        return None
    return (dijkstra_edges - astar_edges) / dijkstra_edges * 100.0


def speedup_ratio(dijkstra_ms: Optional[float], astar_ms: Optional[float]) -> Optional[float]:
    """T_D / T_A; None when inputs are missing or T_A is zero."""
    if dijkstra_ms is None or astar_ms is None or astar_ms == 0:
        return None
    return dijkstra_ms / astar_ms


def distances_equivalent(
    dijkstra_distance: Optional[float], astar_distance: Optional[float]
) -> bool:
    """Compare optimal distances with a documented floating-point tolerance."""
    if dijkstra_distance is None or astar_distance is None:
        return False
    return math.isclose(dijkstra_distance, astar_distance, rel_tol=1e-9, abs_tol=1e-6)


def summarize_route_pair(
    route_id: str,
    source: Any,
    destination: Any,
    dijkstra_runs: Sequence[Dict[str, Any]],
    astar_runs: Sequence[Dict[str, Any]],
) -> Dict[str, Any]:
    """Aggregate one route pair's raw runs into the route-level summary."""
    dijkstra_stats = summarize_times(_valid_times(dijkstra_runs))
    astar_stats = summarize_times(_valid_times(astar_runs))

    dijkstra_distance = _distance_of_successful(dijkstra_runs)
    astar_distance = _distance_of_successful(astar_runs)

    dijkstra_expanded = _mean_of_field(dijkstra_runs, "expanded_nodes")
    astar_expanded = _mean_of_field(astar_runs, "expanded_nodes")
    dijkstra_edges = _mean_of_field(dijkstra_runs, "examined_edges")
    astar_edges = _mean_of_field(astar_runs, "examined_edges")
    dijkstra_visited = _mean_of_field(dijkstra_runs, "visited_nodes")
    astar_visited = _mean_of_field(astar_runs, "visited_nodes")

    successful_dijkstra = sum(
        1 for run in dijkstra_runs if run.get("route_found") and run.get("correctness")
    )
    successful_astar = sum(
        1 for run in astar_runs if run.get("route_found") and run.get("correctness")
    )

    return {
        "route_id": route_id,
        "source": source,
        "destination": destination,
        "successful_dijkstra_runs": successful_dijkstra,
        "successful_astar_runs": successful_astar,
        "dijkstra_median_ms": dijkstra_stats["median"],
        "astar_median_ms": astar_stats["median"],
        "dijkstra_mean_ms": dijkstra_stats["mean"],
        "astar_mean_ms": astar_stats["mean"],
        "dijkstra_std_ms": dijkstra_stats["stdev"],
        "astar_std_ms": astar_stats["stdev"],
        "dijkstra_min_ms": dijkstra_stats["min"],
        "dijkstra_max_ms": dijkstra_stats["max"],
        "astar_min_ms": astar_stats["min"],
        "astar_max_ms": astar_stats["max"],
        "dijkstra_expanded_nodes": dijkstra_expanded,
        "astar_expanded_nodes": astar_expanded,
        "dijkstra_visited_nodes": dijkstra_visited,
        "astar_visited_nodes": astar_visited,
        "dijkstra_examined_edges": dijkstra_edges,
        "astar_examined_edges": astar_edges,
        "dijkstra_route_distance_meters": dijkstra_distance,
        "astar_route_distance_meters": astar_distance,
        "distances_equivalent": distances_equivalent(dijkstra_distance, astar_distance),
        "time_improvement_percent": time_improvement_percent(
            dijkstra_stats["median"], astar_stats["median"]
        ),
        "expanded_node_reduction_percent": node_reduction_percent(
            dijkstra_expanded, astar_expanded
        ),
        "examined_edge_reduction_percent": edge_reduction_percent(
            dijkstra_edges, astar_edges
        ),
        "speedup_ratio": speedup_ratio(
            dijkstra_stats["median"], astar_stats["median"]
        ),
    }


def overall_summary(route_summaries: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """Aggregate route-level summaries with equal weight per route.

    Aggregation method, stated explicitly: per-route medians are computed
    first, then the overall execution-time figure is the arithmetic mean of
    those per-route medians (with the median of medians also reported); node
    and edge figures are arithmetic means of the per-route deterministic
    counts. Raw runs are never pooled across routes, so every route
    contributes equally regardless of repetition count.
    """
    valid_routes = [
        summary
        for summary in route_summaries
        if summary.get("dijkstra_median_ms") is not None
        and summary.get("astar_median_ms") is not None
    ]

    def _mean(field: str, algorithm: str) -> Optional[float]:
        values = [
            summary[field]
            for summary in valid_routes
            if summary.get(field) is not None
        ]
        return statistics.mean(values) if values else None

    def _median(field: str) -> Optional[float]:
        values = [
            summary[field]
            for summary in valid_routes
            if summary.get(field) is not None
        ]
        return statistics.median(values) if values else None

    dijkstra_mean_of_medians = _mean("dijkstra_median_ms", "dijkstra")
    astar_mean_of_medians = _mean("astar_median_ms", "astar")

    return {
        "route_pairs_considered": len(route_summaries),
        "route_pairs_with_valid_measurements": len(valid_routes),
        "invalid_route_pairs": len(route_summaries) - len(valid_routes),
        "successful_dijkstra_runs": sum(
            summary.get("successful_dijkstra_runs", 0)
            for summary in route_summaries
        ),
        "successful_astar_runs": sum(
            summary.get("successful_astar_runs", 0)
            for summary in route_summaries
        ),
        "equivalent_route_distances": bool(
            valid_routes
            and all(summary.get("distances_equivalent") for summary in valid_routes)
        ),
        "dijkstra": {
            "mean_per_route_median_ms": dijkstra_mean_of_medians,
            "median_of_route_medians_ms": _median("dijkstra_median_ms"),
            "mean_expanded_nodes": _mean("dijkstra_expanded_nodes", "dijkstra"),
            "mean_visited_nodes": _mean("dijkstra_visited_nodes", "dijkstra"),
            "mean_examined_edges": _mean("dijkstra_examined_edges", "dijkstra"),
        },
        "astar": {
            "mean_per_route_median_ms": astar_mean_of_medians,
            "median_of_route_medians_ms": _median("astar_median_ms"),
            "mean_expanded_nodes": _mean("astar_expanded_nodes", "astar"),
            "mean_visited_nodes": _mean("astar_visited_nodes", "astar"),
            "mean_examined_edges": _mean("astar_examined_edges", "astar"),
        },
        "median_based_time_improvement_percent": time_improvement_percent(
            dijkstra_mean_of_medians, astar_mean_of_medians
        ),
        "mean_expanded_node_reduction_percent": node_reduction_percent(
            _mean("dijkstra_expanded_nodes", "dijkstra"),
            _mean("astar_expanded_nodes", "astar"),
        ),
        "mean_examined_edge_reduction_percent": edge_reduction_percent(
            _mean("dijkstra_examined_edges", "dijkstra"),
            _mean("astar_examined_edges", "astar"),
        ),
        "median_based_speedup_ratio": speedup_ratio(
            dijkstra_mean_of_medians, astar_mean_of_medians
        ),
    }
