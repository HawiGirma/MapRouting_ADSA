"""Nearest road-node lookup for coordinates coming from the frontend.

OSMnx nearest-node search expects X = longitude and Y = latitude; this module
enforces that convention, validates the input ranges, and falls back to a
vectorized Haversine scan when the OSMnx path cannot run (its unprojected
nearest-node search needs the optional scikit-learn dependency, which this
project deliberately avoids installing).
"""

import math
from typing import Any, Tuple

LAT_RANGE = (-90.0, 90.0)
LNG_RANGE = (-180.0, 180.0)


def _validate_coordinates(latitude: float, longitude: float) -> None:
    """Raise ValueError for non-numeric or out-of-range coordinates."""
    for name, value, bounds in (
        ("latitude", latitude, LAT_RANGE),
        ("longitude", longitude, LNG_RANGE),
    ):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"{name} must be numeric, got {value!r}")
        if not math.isfinite(float(value)):
            raise ValueError(f"{name} must be finite, got {value!r}")
        if not (bounds[0] <= float(value) <= bounds[1]):
            raise ValueError(
                f"{name} {value} is outside the valid range {bounds}"
            )


def _nearest_node_haversine(graph: Any, latitude: float, longitude: float) -> Any:
    """Return the graph node closest to the point by great-circle distance."""
    import numpy as np

    nodes = list(graph.nodes())
    node_lats = np.array(
        [float(graph.nodes[node]["y"]) for node in nodes], dtype=float
    )
    node_lngs = np.array(
        [float(graph.nodes[node]["x"]) for node in nodes], dtype=float
    )

    lat_rad = math.radians(latitude)
    lng_rad = math.radians(longitude)
    node_lat_rad = np.radians(node_lats)
    node_lng_rad = np.radians(node_lngs)

    cos_sigma = (
        math.sin(lat_rad) * np.sin(node_lat_rad)
        + math.cos(lat_rad) * np.cos(node_lat_rad) * np.cos(node_lng_rad - lng_rad)
    )
    np.clip(cos_sigma, -1.0, 1.0, out=cos_sigma)
    angular_distance = np.arccos(cos_sigma)
    return nodes[int(angular_distance.argmin())]


def find_nearest_node(graph: Any, latitude: float, longitude: float) -> Tuple[Any, float, float]:
    """Return (nearest node ID, node latitude, node longitude).

    Args:
        graph: The original OSMnx MultiDiGraph.
        latitude: Client-selected latitude (Y).
        longitude: Client-selected longitude (X).

    Raises:
        ValueError: For invalid coordinate inputs.
        RuntimeError: If no node can be resolved.
    """
    _validate_coordinates(latitude, longitude)

    node_id = None
    try:
        import osmnx as ox

        # OSMnx convention: X is longitude, Y is latitude.
        resolved = ox.nearest_nodes(graph, X=longitude, Y=latitude)
        node_id = int(resolved)
    except Exception:
        # Documented fallback: OSMnx's unprojected nearest-node search needs
        # the optional scikit-learn dependency, which we do not install.
        node_id = _nearest_node_haversine(graph, latitude, longitude)

    try:
        data = graph.nodes[node_id]
    except KeyError as exc:
        raise RuntimeError(f"Nearest-node lookup returned unknown node {node_id}.") from exc

    node_lat = data.get("y")
    node_lng = data.get("x")
    if node_lat is None or node_lng is None:
        raise RuntimeError(f"Nearest node {node_id} lacks coordinates.")

    return node_id, float(node_lat), float(node_lng)
