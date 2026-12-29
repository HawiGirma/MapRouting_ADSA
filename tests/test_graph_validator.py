"""Unit tests for processed-graph validation in graph.graph_validator."""

import networkx as nx

from graph.graph_builder import build_adjacency_list
from graph.graph_validator import validate_processed_graph


def build_processed(edges, nodes=(1, 2, 3)):
    graph = nx.MultiDiGraph()
    for node in nodes:
        graph.add_node(node, y=8.90 + node / 1000.0, x=38.80 + node / 1000.0)
    for source, destination, length in edges:
        graph.add_edge(source, destination, length=length)
    return build_adjacency_list(graph)


def test_valid_processed_graph_passes():
    processed = build_processed([(1, 2, 10.0), (2, 3, 20.0), (1, 2, 5.0)])
    report = validate_processed_graph(processed)

    assert report["status"] == "PASS"
    assert report["critical"] == []
    assert report["node_count"] == 3
    assert report["processed_edge_count"] == 2
    assert report["parallel_edge_reductions"] == 1
    assert report["warnings"] == []


def test_duplicate_ordered_pair_fails():
    processed = build_processed([(1, 2, 10.0)])
    processed.adjacency[1].append(
        {"neighbor": 2, "weight": 10.0, "edge_key": 0}
    )
    report = validate_processed_graph(processed)

    assert report["status"] == "FAIL"
    assert any("Duplicate ordered pair" in message for message in report["critical"])


def test_negative_weight_fails():
    processed = build_processed([(1, 2, 10.0)])
    processed.adjacency[1][0]["weight"] = -3.0
    report = validate_processed_graph(processed)

    assert report["status"] == "FAIL"
    assert any("negative weight" in message for message in report["critical"])


def test_unknown_neighbor_fails():
    processed = build_processed([(1, 2, 10.0)])
    processed.adjacency[1].append(
        {"neighbor": 99, "weight": 4.0, "edge_key": 0}
    )
    report = validate_processed_graph(processed)

    assert report["status"] == "FAIL"
    assert any("not a node in the adjacency list" in message for message in report["critical"])


def test_artificial_edge_fails():
    processed = build_processed([(1, 2, 10.0)])
    # Simulate a fabricated adjacency entry with no original directed edge.
    processed.adjacency[2].append(
        {"neighbor": 3, "weight": 7.0, "edge_key": 0}
    )
    report = validate_processed_graph(processed)

    assert report["status"] == "FAIL"
    assert any(
        "no original edge" in message or "does not exist in the original"
        in message
        for message in report["critical"]
    )


def test_missing_original_node_fails():
    processed = build_processed([(1, 2, 10.0)])
    processed.original_graph.remove_node(3)
    report = validate_processed_graph(processed)

    assert report["status"] == "FAIL"
    assert any(
        "not in the original graph" in message for message in report["critical"]
    )


def test_missing_coordinates_warn_but_do_not_fail():
    processed = build_processed([(1, 2, 10.0)])
    del processed.coordinates[3]
    report = validate_processed_graph(processed)

    assert report["status"] == "PASS"
    assert any("no stored coordinates" in message for message in report["warnings"])


def test_empty_processed_graph_fails():
    processed = build_processed([])
    processed.adjacency = {}
    report = validate_processed_graph(processed)

    assert report["status"] == "FAIL"
    assert report["node_count"] == 0
