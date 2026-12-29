"""Unit tests for the independent Dijkstra implementation."""

import pytest

from algorithms.dijkstra import dijkstra
from algorithms.path_utils import path_total_distance, validate_path
from tests.graph_factory import coordinated_nodes, make_processed


def basic_graph():
    nodes = coordinated_nodes(4)
    edges = [
        (1, 2, 10.0),
        (2, 3, 10.0),
        (1, 3, 25.0),
        (1, 4, 40.0),
    ]
    return make_processed(nodes, edges)


def test_basic_shortest_route():
    result = dijkstra(basic_graph(), 1, 3)
    assert result["algorithm"] == "Dijkstra"
    assert result["found"] is True
    assert result["path"] == [1, 2, 3]
    assert result["total_distance"] == pytest.approx(20.0)
    assert result["execution_time_ms"] >= 0.0


def test_indirect_route_preferred_over_direct():
    result = dijkstra(basic_graph(), 1, 3)
    assert result["path"] == [1, 2, 3]  # 20 m beats the direct 25 m edge.


def test_multiple_alternative_routes_choose_minimum():
    nodes = coordinated_nodes(4)
    edges = [
        (1, 2, 5.0),
        (2, 4, 5.0),
        (1, 3, 3.0),
        (3, 4, 4.0),
    ]
    processed = make_processed(nodes, edges)
    result = dijkstra(processed, 1, 4)
    assert result["found"] is True
    assert result["path"] == [1, 3, 4]
    assert result["total_distance"] == pytest.approx(7.0)


def test_total_distance_equals_sum_of_selected_edge_weights():
    processed = basic_graph()
    result = dijkstra(processed, 1, 3)
    assert result["total_distance"] == pytest.approx(
        path_total_distance(processed.adjacency, result["path"])
    )


def test_source_equals_destination():
    result = dijkstra(basic_graph(), 2, 2)
    assert result["found"] is True
    assert result["path"] == [2]
    assert result["total_distance"] == 0.0
    assert result["examined_edges"] == 0
    assert result["expanded_nodes"] == 0


def test_unreachable_destination_reports_no_route():
    nodes = coordinated_nodes(3) + [(9, 8.95, 38.85)]  # Node 9 is isolated.
    edges = [(1, 2, 10.0)]
    processed = make_processed(nodes, edges)
    result = dijkstra(processed, 1, 9)
    assert result["found"] is False
    assert result["path"] == []
    assert result["total_distance"] is None


def test_invalid_source_raises():
    with pytest.raises(ValueError):
        dijkstra(basic_graph(), 999, 3)


def test_invalid_destination_raises():
    with pytest.raises(ValueError):
        dijkstra(basic_graph(), 1, 999)


def test_one_way_road_has_no_reverse_route():
    nodes = coordinated_nodes(2)
    edges = [(1, 2, 10.0)]
    processed = make_processed(nodes, edges)
    forward = dijkstra(processed, 1, 2)
    assert forward["found"] is True

    reverse = dijkstra(processed, 2, 1)
    assert reverse["found"] is False
    assert reverse["path"] == []


def test_parallel_edge_representation_uses_minimum():
    nodes = coordinated_nodes(2)
    edges = [(1, 2, 120.0), (1, 2, 95.0), (1, 2, 110.0)]
    processed = make_processed(nodes, edges)
    result = dijkstra(processed, 1, 2)
    assert result["found"] is True
    assert result["total_distance"] == pytest.approx(95.0)


def test_stale_priority_queue_entries_are_skipped():
    nodes = coordinated_nodes(3)
    # A is first pushed with distance 10 (via S->A), then improved to 3
    # (via S->B->A); the later popped 10-entry must be ignored.
    edges = [
        (1, 2, 10.0),  # S -> A
        (1, 3, 1.0),   # S -> B
        (3, 2, 2.0),   # B -> A
    ]
    processed = make_processed(nodes, edges)
    result = dijkstra(processed, 1, 2)
    assert result["found"] is True
    assert result["path"] == [1, 3, 2]
    assert result["total_distance"] == pytest.approx(3.0)


def test_zero_weight_edge_supported():
    nodes = coordinated_nodes(3)
    edges = [(1, 2, 0.0), (2, 3, 7.0)]
    processed = make_processed(nodes, edges)
    result = dijkstra(processed, 1, 3)
    assert result["found"] is True
    assert result["path"] == [1, 2, 3]
    assert result["total_distance"] == pytest.approx(7.0)


def test_returned_path_uses_valid_directed_edges():
    processed = basic_graph()
    result = dijkstra(processed, 1, 3)
    validate_path(processed.adjacency, result["path"])  # Raises on violation.


def test_metrics_are_reported_and_consistent():
    processed = basic_graph()
    result = dijkstra(processed, 1, 3)
    assert result["visited_nodes"] >= len(set(result["path"]))
    assert result["expanded_nodes"] >= 1
    assert result["examined_edges"] >= result["expanded_nodes"]
