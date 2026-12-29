"""Unit tests for graph.node_finder."""

import networkx as nx
import pytest

from graph.node_finder import find_nearest_node


def make_graph():
    graph = nx.MultiDiGraph()
    graph.add_node(1, y=8.9000, x=38.8000)
    graph.add_node(2, y=8.9100, x=38.8100)
    graph.add_node(3, y=8.9200, x=38.8200)
    graph.add_edge(1, 2, length=1500.0)
    graph.add_edge(2, 3, length=1500.0)
    return graph


def test_nearest_node_and_coordinates(monkeypatch):
    graph = make_graph()

    # Force the documented fallback path deterministically.
    import osmnx as ox

    monkeypatch.setattr(
        ox, "nearest_nodes", lambda *args, **kwargs: (_ for _ in ()).throw(RuntimeError("forced"))
    )

    node_id, lat, lng = find_nearest_node(graph, 8.9005, 38.8004)
    assert node_id == 1
    assert lat == pytest.approx(8.9000)
    assert lng == pytest.approx(38.8000)


def test_nearest_node_picks_closest_of_several(monkeypatch):
    graph = make_graph()
    import osmnx as ox

    monkeypatch.setattr(
        ox, "nearest_nodes", lambda *args, **kwargs: (_ for _ in ()).throw(RuntimeError("forced"))
    )

    node_id, _, _ = find_nearest_node(graph, 8.9195, 38.8198)
    assert node_id == 3


@pytest.mark.parametrize(
    "latitude, longitude",
    [(100.0, 38.8), (8.9, 200.0), ("bad", 38.8), (8.9, None)],
)
def test_invalid_coordinates_rejected(latitude, longitude):
    graph = make_graph()
    with pytest.raises(ValueError):
        find_nearest_node(graph, latitude, longitude)
