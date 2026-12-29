"""Unit tests for graph.graph_builder using small artificial graphs."""

import math

import networkx as nx
import pytest
from shapely.geometry import LineString

from graph.graph_builder import build_adjacency_list


def make_graph(nodes, edges):
    """Build a small directed MultiDiGraph like an OSMnx graph.

    nodes: iterable of (id, lat, lng)
    edges: iterable of (source, destination, length, geometry=None)
    """
    graph = nx.MultiDiGraph()
    for node, lat, lng in nodes:
        graph.add_node(node, y=lat, x=lng)
    for source, destination, length, *rest in edges:
        geometry = rest[0] if rest else None
        attributes = {"length": length}
        if geometry is not None:
            attributes["geometry"] = geometry
        graph.add_edge(source, destination, **attributes)
    return graph


def node_ids(adjacency):
    return set(adjacency)


def neighbors(processed, node):
    return {entry["neighbor"] for entry in processed.adjacency[node]}


def entry_for(processed, source, destination):
    for entry in processed.adjacency[source]:
        if entry["neighbor"] == destination:
            return entry
    return None


def test_basic_construction():
    graph = make_graph(
        nodes=[(1, 8.90, 38.80), (2, 8.91, 38.81), (3, 8.92, 38.82)],
        edges=[(1, 2, 100.0), (2, 3, 50.0)],
    )
    processed = build_adjacency_list(graph)

    assert node_ids(processed.adjacency) == {1, 2, 3}
    assert neighbors(processed, 1) == {2}
    assert neighbors(processed, 2) == {3}
    assert neighbors(processed, 3) == set()
    assert entry_for(processed, 1, 2)["weight"] == 100.0
    assert entry_for(processed, 2, 3)["weight"] == 50.0


def test_parallel_edges_select_minimum():
    graph = make_graph(
        nodes=[("A", 8.90, 38.80), ("B", 8.91, 38.81)],
        edges=[("A", "B", 120.0), ("A", "B", 95.0), ("A", "B", 110.0)],
    )
    processed = build_adjacency_list(graph)

    entries = processed.adjacency["A"]
    assert len(entries) == 1
    assert entries[0]["weight"] == 95.0
    assert entries[0]["edge_key"] == 1  # 95 m edge was added second.
    assert processed.parallel_edge_reductions == 2


def test_selected_edge_metadata_and_geometry_retrieval():
    geometry = LineString([(38.80, 8.90), (38.805, 8.905), (38.81, 8.91)])
    graph = make_graph(
        nodes=[(1, 8.90, 38.80), (2, 8.91, 38.81)],
        edges=[(1, 2, 130.0), (1, 2, 95.0, geometry)],
    )
    processed = build_adjacency_list(graph)

    attributes = processed.get_edge_attributes(1, 2)
    assert attributes is not None
    assert math.isclose(attributes["length"], 95.0)
    assert processed.get_edge_geometry(1, 2) is geometry
    assert processed.get_edge_geometry(2, 1) is None  # No reverse edge exists.


def test_one_way_road_preserved():
    graph = make_graph(
        nodes=[(1, 8.90, 38.80), (2, 8.91, 38.81)],
        edges=[(1, 2, 75.0)],  # Only the forward direction exists.
    )
    processed = build_adjacency_list(graph)

    assert neighbors(processed, 1) == {2}
    assert neighbors(processed, 2) == set()  # No artificial B -> A edge.


def test_reverse_directions_processed_independently():
    graph = make_graph(
        nodes=[(1, 8.90, 38.80), (2, 8.91, 38.81)],
        edges=[(1, 2, 80.0), (2, 1, 65.0)],
    )
    processed = build_adjacency_list(graph)

    assert entry_for(processed, 1, 2)["weight"] == 80.0
    assert entry_for(processed, 2, 1)["weight"] == 65.0
    assert processed.selected_edge_count == 2


def test_isolated_node_retained():
    graph = make_graph(
        nodes=[(1, 8.90, 38.80), (2, 8.91, 38.81), (3, 8.92, 38.82)],
        edges=[(1, 2, 40.0)],
    )
    processed = build_adjacency_list(graph)

    assert 3 in processed.adjacency
    assert processed.adjacency[3] == []
    assert 3 in processed.coordinates
    assert processed.node_count == 3


@pytest.mark.parametrize(
    "length",
    [None, -5.0, float("inf"), float("nan"), "not-a-number"],
)
def test_invalid_weights_rejected(length):
    graph = make_graph(
        nodes=[(1, 8.90, 38.80), (2, 8.91, 38.81)],
        edges=[(1, 2, length)],
    )
    with pytest.raises(ValueError):
        build_adjacency_list(graph)


def test_coordinate_extraction():
    graph = make_graph(
        nodes=[(1, 8.8972, 38.7467), (2, 8.8973, 38.7468)],
        edges=[(1, 2, 10.0)],
    )
    processed = build_adjacency_list(graph)

    assert processed.coordinates[1] == {"lat": 8.8972, "lng": 38.7467}
    assert processed.coordinates[2] == {"lat": 8.8973, "lng": 38.7468}
    assert processed.nodes_missing_coordinates == []


def test_missing_coordinates_recorded_not_dropped():
    graph = nx.MultiDiGraph()
    graph.add_node(1, y=8.90, x=38.80)
    graph.add_node(2)  # No coordinates.
    graph.add_edge(1, 2, length=12.0)
    processed = build_adjacency_list(graph)

    assert 2 in processed.adjacency
    assert processed.coordinates == {1: {"lat": 8.90, "lng": 38.80}}
    assert processed.nodes_missing_coordinates == [2]
