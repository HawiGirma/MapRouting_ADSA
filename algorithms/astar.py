"""Independent implementation of the A* search algorithm.

Operates on the Phase 3 adjacency list with a ``heapq`` binary min-heap and
the Haversine heuristic from ``algorithms/heuristics.py``. NetworkX is never
used for path computation.

Evaluation function: f(n) = g(n) + h(n), where g(n) is the accumulated road
distance from the source and h(n) is the Haversine straight-line estimate to
the goal, both in meters. The heap is keyed by f.

Implementation properties:

- Stale heap entries are skipped by comparing the popped f-value with the
  recorded best f-score.
- There is no permanently closed set: if a shorter g-score is discovered for
  a previously expanded node, the node is re-opened and re-expanded. This
  keeps the implementation correct as a graph search even under weaker
  heuristic assumptions than the consistent-Haversine guarantee.
- The search terminates when the goal is selected for expansion with its
  current best score.
"""

import heapq
import itertools
import math
import time
from typing import Any, Dict, List

from algorithms.heuristics import make_goal_heuristic
from algorithms.path_utils import (
    no_route_result,
    path_total_distance,
    reconstruct_path,
    success_result,
    validate_adjacency_weights,
    validate_endpoints,
)

EPSILON = 1e-12


def astar(processed_graph, start: Any, goal: Any) -> Dict[str, Any]:
    """Compute the shortest route from start to goal using A* search.

    Returns the standardized result dictionary documented in
    ``algorithms/path_utils.py``, extended with ``heuristic_mode``.

    Raises:
        ValueError: For an invalid source/destination or malformed weights.
    """
    adjacency: Dict[Any, List[Dict[str, Any]]] = processed_graph.adjacency
    coordinates = getattr(processed_graph, "coordinates", {})

    # Validation happens outside the timed section.
    validate_endpoints(adjacency, start, goal)
    validate_adjacency_weights(adjacency)

    heuristic, heuristic_mode = make_goal_heuristic(coordinates, goal)

    start_time = time.perf_counter()

    if start == goal:
        elapsed_ms = (time.perf_counter() - start_time) * 1000.0
        result = success_result(
            "A*", [start], elapsed_ms,
            visited_nodes=1, expanded_nodes=0, examined_edges=0,
        )
        result["total_distance"] = 0.0
        result["heuristic_mode"] = heuristic_mode
        return result

    g_score = {node: math.inf for node in adjacency}
    f_score = {node: math.inf for node in adjacency}
    g_score[start] = 0.0
    f_score[start] = heuristic(start)

    previous: Dict[Any, Any] = {}
    visited = {start}
    expanded_nodes = 0
    examined_edges = 0

    counter = itertools.count()  # Tie-breaker so heap never compares nodes.
    priority_queue: List[tuple] = [(f_score[start], next(counter), start)]

    while priority_queue:
        current_f, _, node = heapq.heappop(priority_queue)

        # Skip stale entries superseded by a better discovered path.
        if current_f > f_score[node] + EPSILON:
            continue

        if node == goal:
            elapsed_ms = (time.perf_counter() - start_time) * 1000.0
            path = reconstruct_path(previous, start, goal)
            total = path_total_distance(adjacency, path)
            if not math.isclose(total, g_score[goal], rel_tol=1e-9, abs_tol=1e-6):
                raise RuntimeError(
                    "A* internal consistency failure: path weight sum "
                    f"{total} differs from settled g-score {g_score[goal]}."
                )
            result = success_result(
                "A*",
                path,
                elapsed_ms,
                visited_nodes=len(visited),
                expanded_nodes=expanded_nodes,
                examined_edges=examined_edges,
            )
            result["total_distance"] = total
            result["heuristic_mode"] = heuristic_mode
            return result

        expanded_nodes += 1
        current_g = g_score[node]
        for entry in adjacency[node]:
            examined_edges += 1
            neighbor = entry["neighbor"]
            weight = float(entry["weight"])
            visited.add(neighbor)

            tentative_g = current_g + weight
            if tentative_g < g_score[neighbor] - EPSILON:
                g_score[neighbor] = tentative_g
                previous[neighbor] = node
                f_score[neighbor] = tentative_g + heuristic(neighbor)
                heapq.heappush(
                    priority_queue, (f_score[neighbor], next(counter), neighbor)
                )

    elapsed_ms = (time.perf_counter() - start_time) * 1000.0
    result = no_route_result(
        "A*", elapsed_ms,
        visited_nodes=len(visited),
        expanded_nodes=expanded_nodes,
        examined_edges=examined_edges,
    )
    result["heuristic_mode"] = heuristic_mode
    return result
