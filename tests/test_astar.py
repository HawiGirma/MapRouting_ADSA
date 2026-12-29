"""Unit tests for the independent A* implementation."""

import pytest

from algorithms.astar import astar
from algorithms.dijkstra import dijkstra
from algorithms.heuristics import haversine_distance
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
    result = astar(basic_graph(), 1, 3)
    assert result["algorithm"] == "A*"
    assert result["found"] is True
    assert result["path"] == [1, 2, 3]
    assert result["total_distance"] == pytest.approx(20.0)


def test_heuristic_mode_is_haversine_when_coordinates_exist():
    result = astar(basic_graph(), 1, 3)
    assert result["heuristic_mode"] == "haversine"


def test_route_distance_is_at_least_straight_line_distance():
    processed = basic_graph()
    result = astar(processed, 1, 3)
    straight_line = haversine_distance(1, 3, processed.coordinates)
    assert result["total_distance"] >= straight_line


def test_route_reconstruction_and_valid_directed_edges():
    processed = basic_graph()
    result = astar(processed, 1, 3)
    assert result["path"][0] == 1
    assert result["path"][-1] == 3
    validate_path(processed.adjacency, result["path"])


def test_total_distance_equals_sum_of_selected_edge_weights():
    processed = basic_graph()
    result = astar(processed, 1, 3)
    assert result["total_distance"] == pytest.approx(
        path_total_distance(processed.adjacency, result["path"])
    )


def test_source_equals_destination():
    result = astar(basic_graph(), 2, 2)
    assert result["found"] is True
    assert result["path"] == [2]
    assert result["total_distance"] == 0.0
    assert result["examined_edges"] == 0


def test_unreachable_destination_reports_no_route():
    nodes = coordinated_nodes(3) + [(9, 8.95, 38.85)]
    edges = [(1, 2, 10.0)]
    processed = make_processed(nodes, edges)
    result = astar(processed, 1, 9)
    assert result["found"] is False
    assert result["path"] == []
    assert result["total_distance"] is None


def test_one_way_road_has_no_reverse_route():
    nodes = coordinated_nodes(2)
    edges = [(1, 2, 10.0)]
    processed = make_processed(nodes, edges)
    assert astar(processed, 1, 2)["found"] is True
    assert astar(processed, 2, 1)["found"] is False


def test_invalid_source_and_destination_raise():
    processed = basic_graph()
    with pytest.raises(ValueError):
        astar(processed, 999, 3)
    with pytest.raises(ValueError):
        astar(processed, 1, 999)


def test_invalid_node_coordinates_do_not_break_optimality():
    # Node 3 carries an out-of-range latitude; its per-node heuristic falls
    # back to zero (admissible), so the route must still be optimal.
    nodes = [
        (1, 8.90000, 38.80000),
        (2, 8.90001, 38.80001),
        (3, 95.0, 38.80002),  # Invalid latitude on an intermediate node.
        (4, 8.90003, 38.80003),
    ]
    edges = [(1, 2, 5.0), (2, 3, 5.0), (3, 4, 5.0), (1, 4, 30.0)]
    processed = make_processed(nodes, edges)
    result = astar(processed, 1, 4)
    assert result["found"] is True
    assert result["total_distance"] == pytest.approx(15.0)


def test_missing_goal_coordinates_trigger_zero_fallback():
    nodes = [
        (1, 8.90000, 38.80000),
        (2, 8.90001, 38.80001),
        (3, None, None),  # Goal has no coordinates.
    ]
    edges = [(1, 2, 5.0), (2, 3, 5.0)]
    processed = make_processed(nodes, edges)
    result = astar(processed, 1, 3)
    assert result["heuristic_mode"] == "zero-fallback"
    assert result["found"] is True
    assert result["total_distance"] == pytest.approx(10.0)


def test_stale_queue_entries_are_skipped():
    nodes = coordinated_nodes(3)
    edges = [
        (1, 2, 10.0),  # S -> A, later superseded.
        (1, 3, 1.0),   # S -> B.
        (3, 2, 2.0),   # B -> A.
    ]
    processed = make_processed(nodes, edges)
    result = astar(processed, 1, 2)
    assert result["path"] == [1, 3, 2]
    assert result["total_distance"] == pytest.approx(3.0)


def test_node_reopening_when_better_score_discovered():
    nodes = coordinated_nodes(4)
    edges = [
        (1, 2, 1.0),   # S -> A: cheap first step toward an expensive finish.
        (2, 4, 10.0),  # A -> G.
        (1, 3, 3.0),   # S -> B: costlier first step.
        (3, 4, 2.0),   # B -> G: cheap finish.
    ]
    processed = make_processed(nodes, edges)
    result = astar(processed, 1, 4)
    assert result["found"] is True
    assert result["total_distance"] == pytest.approx(5.0)
    assert result["path"][-1] == 4
    validate_path(processed.adjacency, result["path"])


def test_astar_matches_dijkstra_distance_on_detour_graph():
    # The geometrically tempting direct edge is longer than the detour; the
    # admissible heuristic must not make A* return the direct route.
    nodes = [
        (1, 8.90000, 38.80000),
        (2, 8.90001, 38.80001),
        (3, 8.90005, 38.80000),  # Goal.
    ]
    edges = [
        (1, 2, 8.0),
        (2, 3, 9.0),
        (1, 3, 20.0),
    ]
    processed = make_processed(nodes, edges)
    dijkstra_result = dijkstra(processed, 1, 3)
    astar_result = astar(processed, 1, 3)
    assert astar_result["found"] is True
    assert astar_result["total_distance"] == pytest.approx(
        dijkstra_result["total_distance"]
    )
    assert astar_result["total_distance"] == pytest.approx(17.0)
