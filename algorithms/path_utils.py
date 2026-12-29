"""Shared path utilities and the standardized routing-result structure.

Both Dijkstra and A* return the same dictionary shape built here so that
services, tests, and the later comparison phase never special-case either
algorithm.

Metric definitions (identical for both algorithms):

- ``visited_nodes``  : unique nodes encountered during the search; the source
  plus every node that appeared as the neighbor of an examined edge.
- ``expanded_nodes``  : nodes whose outgoing adjacency edges were actually
  scanned. The goal is returned before its own edges are scanned, so it is
  counted as visited but not expanded.
- ``examined_edges``  : outgoing adjacency entries inspected during relaxation.
- ``execution_time_ms``: wall time measured with ``time.perf_counter()``
  around the search only. Graph loading, construction, endpoint validation,
  and weight validation happen outside the timed section.
- ``total_distance``  : sum of the selected adjacency-list edge weights along
  the returned path, in meters.
"""

import math
from typing import Any, Dict, List, Optional


def validate_endpoints(adjacency: Dict[Any, List[Dict[str, Any]]], source: Any, destination: Any) -> None:
    """Raise ValueError when source or destination is not a graph node."""
    if source not in adjacency:
        raise ValueError(f"Source node {source!r} is not present in the graph.")
    if destination not in adjacency:
        raise ValueError(
            f"Destination node {destination!r} is not present in the graph."
        )


def validate_adjacency_weights(adjacency: Dict[Any, List[Dict[str, Any]]]) -> None:
    """Reject malformed weights before any search runs.

    The graph builder already enforces this; the check exists so that a
    malformed graph supplied directly to an algorithm fails loudly instead of
    producing silently wrong shortest paths.
    """
    for source, entries in adjacency.items():
        for entry in entries:
            weight = entry.get("weight")
            if isinstance(weight, bool) or not isinstance(weight, (int, float)):
                raise ValueError(
                    f"Edge {source}->{entry.get('neighbor')!r} has a "
                    f"non-numeric weight {weight!r}."
                )
            if not math.isfinite(float(weight)):
                raise ValueError(
                    f"Edge {source}->{entry.get('neighbor')!r} has a "
                    f"non-finite weight {weight!r}."
                )
            if float(weight) < 0:
                raise ValueError(
                    f"Edge {source}->{entry.get('neighbor')!r} has a "
                    f"negative weight {weight!r}."
                )


def reconstruct_path(previous: Dict[Any, Any], source: Any, destination: Any) -> List[Any]:
    """Follow predecessors from destination back to source."""
    if destination == source:
        return [source]
    if destination not in previous:
        raise RuntimeError(
            f"Destination {destination!r} has no predecessor; path cannot be "
            "reconstructed."
        )
    path = [destination]
    current = destination
    while current != source:
        current = previous[current]
        path.append(current)
    path.reverse()
    return path


def edge_weight(adjacency: Dict[Any, List[Dict[str, Any]]], source: Any, destination: Any) -> float:
    """Return the selected directed edge weight u -> v or raise ValueError."""
    for entry in adjacency.get(source, []):
        if entry["neighbor"] == destination:
            return float(entry["weight"])
    raise ValueError(f"No directed edge {source!r}->{destination!r} in the adjacency list.")


def validate_path(adjacency: Dict[Any, List[Dict[str, Any]]], path: List[Any]) -> None:
    """Verify every consecutive pair of the path is a directed graph edge."""
    if not path:
        raise ValueError("Cannot validate an empty path.")
    for index in range(len(path) - 1):
        edge_weight(adjacency, path[index], path[index + 1])


def path_total_distance(adjacency: Dict[Any, List[Dict[str, Any]]], path: List[Any]) -> float:
    """Sum selected edge weights along the path, validating each hop."""
    validate_path(adjacency, path)
    return sum(
        edge_weight(adjacency, path[index], path[index + 1])
        for index in range(len(path) - 1)
    )


def no_route_result(
    algorithm: str,
    execution_time_ms: float,
    visited_nodes: int,
    expanded_nodes: int,
    examined_edges: int,
    extra: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Build the standardized result for an unreachable destination."""
    result: Dict[str, Any] = {
        "algorithm": algorithm,
        "found": False,
        "path": [],
        "total_distance": None,
        "execution_time_ms": execution_time_ms,
        "visited_nodes": visited_nodes,
        "expanded_nodes": expanded_nodes,
        "examined_edges": examined_edges,
    }
    if extra:
        result.update(extra)
    return result


def success_result(
    algorithm: str,
    path: List[Any],
    execution_time_ms: float,
    visited_nodes: int,
    expanded_nodes: int,
    examined_edges: int,
    extra: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Build the standardized result for a successfully found route."""
    result: Dict[str, Any] = {
        "algorithm": algorithm,
        "found": True,
        "path": path,
        "total_distance": None,  # Filled by the caller with the measured sum.
        "execution_time_ms": execution_time_ms,
        "visited_nodes": visited_nodes,
        "expanded_nodes": expanded_nodes,
        "examined_edges": examined_edges,
    }
    if extra:
        result.update(extra)
    return result
