"""Adjacency-list construction from the original OSMnx MultiDiGraph.

The processed graph keeps every original node and one minimum-length edge per
ordered node pair, together with the selected original edge key so the real
road geometry and attributes can still be fetched from the original graph.

Representation:

    adjacency   = {node_id: [{"neighbor": id, "weight": meters,
                              "edge_key": original_key}, ...]}
    coordinates = {node_id: {"lat": float, "lng": float}}

The original MultiDiGraph itself stays the authoritative store for edge
attributes and geometries; the adjacency list only references it.
"""

import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

Weight = float


@dataclass
class ProcessedGraph:
    """Routing-ready view over the original road-network graph."""

    adjacency: Dict[Any, List[Dict[str, Any]]]
    coordinates: Dict[Any, Dict[str, float]]
    original_graph: Any = None
    edge_keys: Dict[Tuple[Any, Any], int] = field(default_factory=dict)
    nodes_missing_coordinates: List[Any] = field(default_factory=list)
    original_edge_count: int = 0

    @property
    def node_count(self) -> int:
        return len(self.adjacency)

    @property
    def selected_edge_count(self) -> int:
        return sum(len(entries) for entries in self.adjacency.values())

    @property
    def parallel_edge_reductions(self) -> int:
        return self.original_edge_count - self.selected_edge_count

    def get_edge_attributes(self, source: Any, destination: Any) -> Optional[Dict[str, Any]]:
        """Return the original attributes of the selected edge, if any."""
        key = self.edge_keys.get((source, destination))
        if key is None:
            return None
        data = self.original_graph.get_edge_data(source, destination)
        if not data or key not in data:
            return None
        return data[key]

    def get_edge_geometry(self, source: Any, destination: Any) -> Optional[Any]:
        """Return the original Shapely geometry of the selected edge.

        Returns None when the selected edge carries no geometry attribute;
        callers then fall back to endpoint coordinates when rendering.
        """
        attributes = self.get_edge_attributes(source, destination)
        if attributes is None:
            return None
        return attributes.get("geometry")


def _validate_weight(source: Any, destination: Any, key: Any, weight: Any) -> Optional[str]:
    """Return an error message when an edge length is unusable, else None."""
    if weight is None:
        return f"edge {source}->{destination} (key {key}) has no length attribute"
    if isinstance(weight, bool) or not isinstance(weight, (int, float)):
        return (
            f"edge {source}->{destination} (key {key}) has non-numeric "
            f"length {weight!r}"
        )
    if not math.isfinite(float(weight)):
        return (
            f"edge {source}->{destination} (key {key}) has non-finite "
            f"length {weight!r}"
        )
    if float(weight) < 0:
        return (
            f"edge {source}->{destination} (key {key}) has negative "
            f"length {weight!r}"
        )
    return None


def build_adjacency_list(original_graph: Any) -> ProcessedGraph:
    """Convert a directed MultiDiGraph into the routing adjacency list.

    Every original node is kept, including isolated nodes and nodes outside
    the largest connected component. For each ordered node pair, the parallel
    edge with the minimum length is selected; its original key is recorded so
    geometry and attributes remain retrievable. Directionality is never
    invented: an adjacency entry exists only for an edge that exists in the
    original directed graph.

    Raises:
        ValueError: If any edge carries a missing, non-numeric, non-finite,
            or negative length. Invalid weights are never silently replaced.
    """
    invalid: List[str] = []
    best: Dict[Tuple[Any, Any], Tuple[Weight, int]] = {}

    for source, destination, key, data in original_graph.edges(keys=True, data=True):
        weight = data.get("length")
        error = _validate_weight(source, destination, key, weight)
        if error is not None:
            invalid.append(error)
            continue

        weight = float(weight)
        pair = (source, destination)
        current = best.get(pair)
        if current is None or weight < current[0]:
            best[pair] = (weight, int(key))

    if invalid:
        preview = "; ".join(invalid[:5])
        raise ValueError(f"Invalid edge length(s) in road network: {preview}")

    adjacency: Dict[Any, List[Dict[str, Any]]] = {
        node: [] for node in original_graph.nodes()
    }
    edge_keys: Dict[Tuple[Any, Any], int] = {}
    for (source, destination), (weight, key) in best.items():
        adjacency[source].append(
            {"neighbor": destination, "weight": weight, "edge_key": key}
        )
        edge_keys[(source, destination)] = key
    for entries in adjacency.values():
        entries.sort(key=lambda entry: entry["neighbor"])

    coordinates: Dict[Any, Dict[str, float]] = {}
    missing_coordinates: List[Any] = []
    for node, data in original_graph.nodes(data=True):
        lat, lng = data.get("y"), data.get("x")
        if (
            isinstance(lat, (int, float))
            and isinstance(lng, (int, float))
            and math.isfinite(float(lat))
            and math.isfinite(float(lng))
        ):
            coordinates[node] = {"lat": float(lat), "lng": float(lng)}
        else:
            missing_coordinates.append(node)

    return ProcessedGraph(
        adjacency=adjacency,
        coordinates=coordinates,
        original_graph=original_graph,
        edge_keys=edge_keys,
        nodes_missing_coordinates=missing_coordinates,
        original_edge_count=original_graph.number_of_edges(),
    )


def save_processed_snapshot(processed: ProcessedGraph, path: Path) -> None:
    """Persist adjacency, coordinates, and selected edge keys as JSON.

    Shapely geometries are intentionally not serialized; the original
    GraphML remains the geometry source. JSON object keys are strings, so
    node IDs are stored as strings and converted back on load.
    """
    import json

    snapshot = {
        "node_count": processed.node_count,
        "original_edge_count": processed.original_edge_count,
        "selected_edge_count": processed.selected_edge_count,
        "parallel_edge_reductions": processed.parallel_edge_reductions,
        "nodes_missing_coordinates": [
            str(node) for node in processed.nodes_missing_coordinates
        ],
        "coordinates": {
            str(node): coords for node, coords in processed.coordinates.items()
        },
        "adjacency": {
            str(node): [
                {
                    "neighbor": str(entry["neighbor"]),
                    "weight": entry["weight"],
                    "edge_key": entry["edge_key"],
                }
                for entry in entries
            ]
            for node, entries in processed.adjacency.items()
        },
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(snapshot, indent=2), encoding="utf-8")


def load_processed_snapshot(path: Path) -> Dict[str, Any]:
    """Load a saved snapshot with node IDs restored to integers.

    The returned mapping contains `adjacency` and `coordinates` ready for
    routing; geometry still requires the original GraphML.
    """
    import json

    raw = json.loads(path.read_text(encoding="utf-8"))
    adjacency: Dict[int, List[Dict[str, Any]]] = {}
    for node, entries in raw["adjacency"].items():
        adjacency[int(node)] = [
            {
                "neighbor": int(entry["neighbor"]),
                "weight": float(entry["weight"]),
                "edge_key": int(entry["edge_key"]),
            }
            for entry in entries
        ]
    coordinates: Dict[int, Dict[str, float]] = {
        int(node): {"lat": float(item["lat"]), "lng": float(item["lng"])}
        for node, item in raw["coordinates"].items()
    }
    return {
        "adjacency": adjacency,
        "coordinates": coordinates,
        "node_count": raw["node_count"],
        "original_edge_count": raw["original_edge_count"],
        "selected_edge_count": raw["selected_edge_count"],
        "parallel_edge_reductions": raw["parallel_edge_reductions"],
    }
