"""Haversine great-circle heuristic for A* search.

All graph edge weights are road distances in meters, so the heuristic must
also return meters. The Haversine distance between two nodes is the
straight-line (great-circle) geographic distance between their coordinates.

Admissibility assumption, stated explicitly: no real road between two points
can be shorter than the straight-line distance between those points, so the
Haversine value never overestimates the remaining road cost. Under that
assumption h(n) is admissible; because triangle-inequality-style consistency
also holds for great-circle distances and road distances, h(n) is consistent
as well. The heuristic is never multiplied by any scaling factor.
"""

import math
from typing import Any, Callable, Dict, Tuple

EARTH_RADIUS_METERS = 6_371_000.0

LAT_RANGE = (-90.0, 90.0)
LNG_RANGE = (-180.0, 180.0)


def _validated_coordinates(coordinates: Dict[str, float]) -> Tuple[float, float]:
    """Return (latitude, longitude) after range validation."""
    lat = coordinates.get("lat")
    lng = coordinates.get("lng")
    for name, value, bounds in (
        ("latitude", lat, LAT_RANGE),
        ("longitude", lng, LNG_RANGE),
    ):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"Node coordinate {name} is non-numeric: {value!r}")
        if not math.isfinite(float(value)):
            raise ValueError(f"Node coordinate {name} is non-finite: {value!r}")
        if not (bounds[0] <= float(value) <= bounds[1]):
            raise ValueError(
                f"Node coordinate {name} {value} is outside {bounds}"
            )
    return float(lat), float(lng)


def haversine_distance(node_a: Any, node_b: Any, coordinates: Dict[Any, Dict[str, float]]) -> float:
    """Return the great-circle distance between two nodes in meters.

    Args:
        node_a, node_b: Graph node identifiers.
        coordinates: Mapping node -> {"lat": float, "lng": float}.

    Raises:
        ValueError: When either node is missing coordinates or has invalid
            coordinate values.
    """
    if node_a == node_b:
        return 0.0

    coords_a = coordinates.get(node_a)
    coords_b = coordinates.get(node_b)
    if coords_a is None or coords_b is None:
        missing = node_a if coords_a is None else node_b
        raise ValueError(f"Node {missing!r} has no stored coordinates.")

    lat_a, lng_a = _validated_coordinates(coords_a)
    lat_b, lng_b = _validated_coordinates(coords_b)

    phi_a = math.radians(lat_a)
    phi_b = math.radians(lat_b)
    delta_phi = math.radians(lat_b - lat_a)
    delta_lambda = math.radians(lng_b - lng_a)

    a = (
        math.sin(delta_phi / 2.0) ** 2
        + math.cos(phi_a) * math.cos(phi_b) * math.sin(delta_lambda / 2.0) ** 2
    )
    # Clamp to [0, 1] to protect arctan2/sqrt against floating-point drift.
    a = min(1.0, max(0.0, a))
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    distance = EARTH_RADIUS_METERS * c

    if not math.isfinite(distance) or distance < 0.0:
        raise ValueError(f"Haversine produced an invalid distance {distance!r}.")
    return distance


def make_goal_heuristic(
    coordinates: Dict[Any, Dict[str, float]], goal: Any
) -> Tuple[Callable[[Any], float], str]:
    """Build h(n) toward the goal and report the heuristic mode.

    Returns (heuristic_function, mode):

    - mode "haversine": the goal has valid coordinates; h(n) is the Haversine
      distance to the goal. A node with missing or invalid coordinates gets
      h = 0, which can never overestimate and therefore preserves optimality.
    - mode "zero-fallback": the goal itself lacks usable coordinates, so no
      geographic guidance is possible; h(n) = 0 for every node, which makes
      A* behave exactly like Dijkstra while remaining optimal.
    """
    try:
        if goal in coordinates:
            _validated_coordinates(coordinates[goal])
        else:
            return (lambda node: 0.0), "zero-fallback"
    except ValueError:
        return (lambda node: 0.0), "zero-fallback"

    def heuristic(node: Any) -> float:
        try:
            return haversine_distance(node, goal, coordinates)
        except ValueError:
            # Missing/invalid node coordinates: use the admissible zero.
            return 0.0

    return heuristic, "haversine"
