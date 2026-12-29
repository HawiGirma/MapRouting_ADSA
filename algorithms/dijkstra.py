"""Independent implementation of Dijkstra's shortest-path algorithm.

Operates directly on the processed adjacency list produced in Phase 3 using
a binary min-heap from Python's ``heapq``. NetworkX is never used for path
computation.

Algorithm outline:

1. Every node starts with infinite distance; the source starts at zero.
2. A min-heap keyed by tentative distance yields the unsettled node with the
   smallest known distance.
3. Stale heap entries (a node re-inserted earlier with a worse distance) are
   detected by comparing the popped distance with the recorded best distance
   and skipped.
4. When the destination is popped, its distance is final; the search stops.
5. Otherwise each outgoing directed edge is relaxed; improving a neighbor
   updates its distance and predecessor and pushes a new heap entry.
6. The route is reconstructed by walking predecessors from destination to
   source and reversing.
"""

import heapq
import itertools
import math
import time
from typing import Any, Dict, List

from algorithms.path_utils import (
    no_route_result,
    path_total_distance,
    reconstruct_path,
    success_result,
    validate_adjacency_weights,
    validate_endpoints,
)

EPSILON = 1e-12


def dijkstra(processed_graph, start: Any, goal: Any) -> Dict[str, Any]:
    """Compute the shortest route from start to goal on the processed graph.

    Returns the standardized result dictionary documented in
    ``algorithms/path_utils.py``.

    Raises:
        ValueError: For an invalid source/destination or malformed weights.
    """
    adjacency: Dict[Any, List[Dict[str, Any]]] = processed_graph.adjacency

    # Validation happens outside the timed section.
    validate_endpoints(adjacency, start, goal)
    validate_adjacency_weights(adjacency)

    start_time = time.perf_counter()

    if start == goal:
        elapsed_ms = (time.perf_counter() - start_time) * 1000.0
        result = success_result(
            "Dijkstra", [start], elapsed_ms,
            visited_nodes=1, expanded_nodes=0, examined_edges=0,
        )
        result["total_distance"] = 0.0
        return result

    distances = {node: math.inf for node in adjacency}
    distances[start] = 0.0
    previous: Dict[Any, Any] = {}
    visited = {start}
    expanded_nodes = 0
    examined_edges = 0

    counter = itertools.count()  # Tie-breaker so heap never compares nodes.
    priority_queue: List[tuple] = [(0.0, next(counter), start)]

    while priority_queue:
        current_distance, _, node = heapq.heappop(priority_queue)

        # Skip stale entries left behind by later, better relaxations.
        if current_distance > distances[node] + EPSILON:
            continue

        if node == goal:
            elapsed_ms = (time.perf_counter() - start_time) * 1000.0
            path = reconstruct_path(previous, start, goal)
            total = path_total_distance(adjacency, path)
            if not math.isclose(total, distances[goal], rel_tol=1e-9, abs_tol=1e-6):
                raise RuntimeError(
                    "Dijkstra internal consistency failure: path weight sum "
                    f"{total} differs from settled distance {distances[goal]}."
                )
            result = success_result(
                "Dijkstra",
                path,
                elapsed_ms,
                visited_nodes=len(visited),
                expanded_nodes=expanded_nodes,
                examined_edges=examined_edges,
            )
            result["total_distance"] = total
            return result

        expanded_nodes += 1
        for entry in adjacency[node]:
            examined_edges += 1
            neighbor = entry["neighbor"]
            weight = float(entry["weight"])
            visited.add(neighbor)

            candidate = current_distance + weight
            if candidate < distances[neighbor] - EPSILON:
                distances[neighbor] = candidate
                previous[neighbor] = node
                heapq.heappush(
                    priority_queue, (candidate, next(counter), neighbor)
                )

    elapsed_ms = (time.perf_counter() - start_time) * 1000.0
    return no_route_result(
        "Dijkstra", elapsed_ms,
        visited_nodes=len(visited),
        expanded_nodes=expanded_nodes,
        examined_edges=examined_edges,
    )
