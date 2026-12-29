"""Consistency tests: Dijkstra and A* must agree on optimal distances."""

import pytest

from algorithms.astar import astar
from algorithms.dijkstra import dijkstra
from algorithms.path_utils import validate_path
from tests.graph_factory import coordinated_nodes, make_processed


def build(case):
    return make_processed(case["nodes"], case["edges"])


CASES = [
    {
        "name": "linear-graph",
        "nodes": coordinated_nodes(4),
        "edges": [(1, 2, 5.0), (2, 3, 5.0), (3, 4, 5.0)],
        "source": 1, "destination": 4, "expected": 15.0,
    },
    {
        "name": "detour-beats-direct",
        "nodes": coordinated_nodes(4),
        "edges": [(1, 2, 10.0), (2, 3, 10.0), (1, 3, 25.0), (1, 4, 40.0)],
        "source": 1, "destination": 3, "expected": 20.0,
    },
    {
        "name": "equal-cost-alternatives",
        "nodes": coordinated_nodes(5),
        "edges": [
            (1, 2, 5.0), (2, 3, 5.0),
            (1, 4, 5.0), (4, 3, 5.0),
            (3, 5, 2.0),
        ],
        "source": 1, "destination": 3, "expected": 10.0,
    },
    {
        "name": "zero-weight-edge",
        "nodes": coordinated_nodes(3),
        "edges": [(1, 2, 0.0), (2, 3, 7.0)],
        "source": 1, "destination": 3, "expected": 7.0,
    },
    {
        "name": "cycle-graph",
        "nodes": coordinated_nodes(4),
        "edges": [(1, 2, 3.0), (2, 3, 3.0), (3, 4, 3.0), (4, 1, 3.0)],
        "source": 2, "destination": 1, "expected": 9.0,
    },
]


@pytest.mark.parametrize("case", CASES, ids=[case["name"] for case in CASES])
def test_both_algorithms_find_equally_optimal_routes(case):
    processed = build(case)
    dijkstra_result = dijkstra(processed, case["source"], case["destination"])
    astar_result = astar(processed, case["source"], case["destination"])

    assert dijkstra_result["found"] is True
    assert astar_result["found"] is True

    assert dijkstra_result["total_distance"] == pytest.approx(
        astar_result["total_distance"], rel=1e-9, abs=1e-6
    )
    assert dijkstra_result["total_distance"] == pytest.approx(case["expected"])

    # Both returned sequences must be valid directed-edge walks.
    validate_path(processed.adjacency, dijkstra_result["path"])
    validate_path(processed.adjacency, astar_result["path"])

    # Equal-cost alternatives may yield different node sequences; only the
    # optimality of both distances is required, not identical paths.


def test_disconnected_graph_reports_no_route_for_both():
    nodes = coordinated_nodes(3) + [(9, 8.95, 38.85)]
    edges = [(1, 2, 4.0)]
    processed = make_processed(nodes, edges)

    dijkstra_result = dijkstra(processed, 1, 9)
    astar_result = astar(processed, 1, 9)

    assert dijkstra_result["found"] is False
    assert astar_result["found"] is False
    assert dijkstra_result["total_distance"] is None
    assert astar_result["total_distance"] is None


def test_one_way_pair_agreement_in_both_directions():
    nodes = coordinated_nodes(2)
    edges = [(1, 2, 7.0)]
    processed = make_processed(nodes, edges)

    forward_dijkstra = dijkstra(processed, 1, 2)
    forward_astar = astar(processed, 1, 2)
    assert forward_dijkstra["total_distance"] == pytest.approx(
        forward_astar["total_distance"]
    )

    assert dijkstra(processed, 2, 1)["found"] is False
    assert astar(processed, 2, 1)["found"] is False
