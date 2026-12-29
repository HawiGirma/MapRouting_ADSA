"""Unit tests for services.benchmark_analysis using artificial data."""

import math

import pytest

from services.benchmark_analysis import (
    distances_equivalent,
    edge_reduction_percent,
    node_reduction_percent,
    overall_summary,
    speedup_ratio,
    summarize_route_pair,
    summarize_times,
    time_improvement_percent,
    validate_observation,
)


def make_run(**overrides):
    run = {
        "algorithm": "Dijkstra",
        "route_id": "R1",
        "execution_time_ms": 5.0,
        "route_distance_meters": 100.0,
        "visited_nodes": 10,
        "expanded_nodes": 8,
        "examined_edges": 20,
        "path_length": 5,
        "route_found": True,
        "correctness": True,
    }
    run.update(overrides)
    return run


def test_summarize_times_basic_statistics():
    stats = summarize_times([4.0, 6.0, 8.0, 10.0])
    assert stats["count"] == 4
    assert stats["mean"] == pytest.approx(7.0)
    assert stats["median"] == pytest.approx(7.0)
    assert stats["min"] == pytest.approx(4.0)
    assert stats["max"] == pytest.approx(10.0)
    assert stats["stdev"] == pytest.approx(math.sqrt(20.0 / 3.0))


def test_summarize_times_single_observation_has_zero_stdev():
    stats = summarize_times([3.5])
    assert stats["count"] == 1
    assert stats["stdev"] == 0.0
    assert stats["median"] == pytest.approx(3.5)


def test_summarize_times_empty_and_invalid_inputs():
    stats = summarize_times([])
    assert stats["count"] == 0
    assert stats["median"] is None

    stats = summarize_times([float("nan"), -1.0, "bad", 2.0])
    assert stats["count"] == 1
    assert stats["median"] == pytest.approx(2.0)


def test_time_improvement_positive_negative_and_zero():
    assert time_improvement_percent(10.0, 5.0) == pytest.approx(50.0)
    assert time_improvement_percent(5.0, 10.0) == pytest.approx(-100.0)
    assert time_improvement_percent(7.0, 7.0) == pytest.approx(0.0)


def test_time_improvement_zero_and_missing_denominators():
    assert time_improvement_percent(0.0, 5.0) is None
    assert time_improvement_percent(None, 5.0) is None
    assert time_improvement_percent(5.0, None) is None


def test_speedup_ratio():
    assert speedup_ratio(10.0, 5.0) == pytest.approx(2.0)
    assert speedup_ratio(4.0, 8.0) == pytest.approx(0.5)
    assert speedup_ratio(6.0, 0.0) is None
    assert speedup_ratio(None, 3.0) is None


def test_node_and_edge_reductions():
    assert node_reduction_percent(1000, 250) == pytest.approx(75.0)
    assert node_reduction_percent(0, 10) is None
    assert edge_reduction_percent(8000, 700) == pytest.approx(91.25)
    assert edge_reduction_percent(None, 700) is None


def test_validate_observation_accepts_valid_record():
    assert validate_observation(make_run()) == []


def test_validate_observation_reports_missing_and_invalid_fields():
    bad = make_run()
    bad.pop("examined_edges")
    bad["execution_time_ms"] = -2.0
    bad["expanded_nodes"] = -1
    issues = validate_observation(bad)
    assert any("missing field examined_edges" in issue for issue in issues)
    assert any("execution_time_ms" in issue for issue in issues)
    assert any("expanded_nodes" in issue for issue in issues)


def test_validate_observation_requires_distance_for_found_route():
    bad = make_run(route_distance_meters=None)
    issues = validate_observation(bad)
    assert any("route_distance_meters" in issue for issue in issues)


def test_route_summary_aggregates_runs_and_failed_runs_excluded():
    dijkstra_runs = [
        make_run(execution_time_ms=10.0, expanded_nodes=100, examined_edges=300, visited_nodes=110),
        make_run(execution_time_ms=20.0, expanded_nodes=100, examined_edges=300, visited_nodes=110),
        make_run(execution_time_ms=99.0, route_found=False, correctness=False),
    ]
    astar_runs = [
        make_run(algorithm="A*", execution_time_ms=5.0, expanded_nodes=10,
                 examined_edges=30, visited_nodes=15, route_distance_meters=100.0),
        make_run(algorithm="A*", execution_time_ms=7.0, expanded_nodes=10,
                 examined_edges=30, visited_nodes=15),
    ]
    summary = summarize_route_pair("R1", 1, 2, dijkstra_runs, astar_runs)

    assert summary["successful_dijkstra_runs"] == 2
    assert summary["successful_astar_runs"] == 2
    assert summary["dijkstra_median_ms"] == pytest.approx(15.0)
    assert summary["astar_median_ms"] == pytest.approx(6.0)
    assert summary["dijkstra_expanded_nodes"] == pytest.approx(100.0)
    assert summary["astar_expanded_nodes"] == pytest.approx(10.0)
    assert summary["dijkstra_examined_edges"] == pytest.approx(300.0)
    assert summary["astar_examined_edges"] == pytest.approx(30.0)
    assert summary["distances_equivalent"] is True
    assert summary["time_improvement_percent"] == pytest.approx(60.0)
    assert summary["expanded_node_reduction_percent"] == pytest.approx(90.0)
    assert summary["examined_edge_reduction_percent"] == pytest.approx(90.0)
    assert summary["speedup_ratio"] == pytest.approx(2.5)


def test_route_summary_with_missing_successful_runs_reports_none():
    dijkstra_runs = [make_run(route_found=False, correctness=False)]
    astar_runs = [make_run(algorithm="A*", route_found=False, correctness=False)]
    summary = summarize_route_pair("R2", 1, 2, dijkstra_runs, astar_runs)

    assert summary["successful_dijkstra_runs"] == 0
    assert summary["dijkstra_median_ms"] is None
    assert summary["astar_median_ms"] is None
    assert summary["time_improvement_percent"] is None
    assert summary["distances_equivalent"] is False


def test_distance_equivalence_tolerance():
    assert distances_equivalent(4705.073264691688, 4705.073264691699) is True
    assert distances_equivalent(4705.073, 4706.0) is False
    assert distances_equivalent(None, 10.0) is False


def test_overall_summary_weights_routes_equally():
    route_one = summarize_route_pair(
        "R1", 1, 2,
        [make_run(execution_time_ms=10.0, expanded_nodes=100, examined_edges=300, visited_nodes=110)],
        [make_run(algorithm="A*", execution_time_ms=4.0, expanded_nodes=10, examined_edges=30, visited_nodes=15)],
    )
    route_two = summarize_route_pair(
        "R2", 3, 4,
        [make_run(execution_time_ms=20.0, expanded_nodes=200, examined_edges=600, visited_nodes=210)],
        [make_run(algorithm="A*", execution_time_ms=6.0, expanded_nodes=20, examined_edges=60, visited_nodes=25)],
    )
    failed_route = summarize_route_pair(
        "R3", 5, 6,
        [make_run(route_found=False, correctness=False)],
        [make_run(algorithm="A*", route_found=False, correctness=False)],
    )
    overall = overall_summary([route_one, route_two, failed_route])

    assert overall["route_pairs_considered"] == 3
    assert overall["route_pairs_with_valid_measurements"] == 2
    assert overall["invalid_route_pairs"] == 1
    assert overall["successful_dijkstra_runs"] == 2
    assert overall["successful_astar_runs"] == 2
    assert overall["dijkstra"]["mean_per_route_median_ms"] == pytest.approx(15.0)
    assert overall["astar"]["mean_per_route_median_ms"] == pytest.approx(5.0)
    assert overall["dijkstra"]["mean_expanded_nodes"] == pytest.approx(150.0)
    assert overall["astar"]["mean_expanded_nodes"] == pytest.approx(15.0)
    assert overall["dijkstra"]["mean_examined_edges"] == pytest.approx(450.0)
    assert overall["astar"]["mean_examined_edges"] == pytest.approx(45.0)
    assert overall["median_based_time_improvement_percent"] == pytest.approx(66.6666667)
    assert overall["median_based_speedup_ratio"] == pytest.approx(3.0)
    assert overall["equivalent_route_distances"] is True


def test_overall_summary_handles_all_invalid_routes():
    failed = summarize_route_pair(
        "R1", 1, 2,
        [make_run(route_found=False, correctness=False)],
        [make_run(algorithm="A*", route_found=False, correctness=False)],
    )
    overall = overall_summary([failed])
    assert overall["route_pairs_with_valid_measurements"] == 0
    assert overall["dijkstra"]["mean_per_route_median_ms"] is None
    assert overall["median_based_time_improvement_percent"] is None
    assert overall["equivalent_route_distances"] is False
