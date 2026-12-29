"""Small artificial directed graphs for algorithm unit tests.

Builds MultiDiGraphs in the same shape as the OSMnx dataset (node attributes
`y`/`x`, edge attribute `length`) and converts them through the real Phase 3
builder so Dijkstra and A* are tested against genuine processed graphs.
"""

from typing import Iterable, List, Optional, Tuple

import networkx as nx

from graph.graph_builder import build_adjacency_list


def make_processed(
    nodes: Iterable,
    edges: Iterable,
) -> object:
    """Build a ProcessedGraph from compact test specifications.

    Node specs:
        (node_id, lat, lng)           -> node with coordinates
        (node_id, None, None)         -> node without coordinates
        node_id                       -> node without coordinates

    Edge specs:
        (source, destination, length)
        (source, destination, length, geometry)
    """
    graph = nx.MultiDiGraph()

    for spec in nodes:
        if isinstance(spec, tuple):
            node, lat, lng = spec
            graph.add_node(node, y=lat, x=lng)
        else:
            graph.add_node(spec)

    for spec in edges:
        source, destination, length = spec[0], spec[1], spec[2]
        geometry = spec[3] if len(spec) > 3 else None
        attributes = {"length": length}
        if geometry is not None:
            attributes["geometry"] = geometry
        graph.add_edge(source, destination, **attributes)

    return build_adjacency_list(graph)


def coordinated_nodes(count: int, base_lat: float = 8.90, base_lng: float = 38.80) -> List[Tuple[int, float, float]]:
    """Return node specs with coordinates spread deterministically.

    The spacing (~1.1 m per 0.00001 degree) is chosen so straight-line
    distances stay well below the tens-of-meters edge weights used in the
    algorithm tests; that keeps the Haversine heuristic admissible for these
    artificial graphs exactly as it is for real road lengths.
    """
    return [
        (index + 1, base_lat + index * 0.00001, base_lng + index * 0.00001)
        for index in range(count)
    ]
