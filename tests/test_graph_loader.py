"""Unit tests for graph.graph_loader."""

from pathlib import Path

import pytest

from graph.graph_loader import DEFAULT_GRAPHML_PATH, load_road_network


def test_missing_file_raises_clear_error(tmp_path):
    missing = tmp_path / "does_not_exist.graphml"
    with pytest.raises(FileNotFoundError):
        load_road_network(missing)


def test_default_dataset_is_present_locally():
    # The committed dataset exists in this repository; if it ever does not,
    # this environment check documents it rather than failing silently.
    assert DEFAULT_GRAPHML_PATH.exists()


@pytest.mark.skipif(
    not DEFAULT_GRAPHML_PATH.exists(),
    reason="Real dataset not present; download it to enable this test.",
)
def test_real_dataset_loads_as_directed_multigraph():
    graph = load_road_network()
    assert graph.is_directed()
    assert graph.is_multigraph()
    assert graph.number_of_nodes() > 0
    assert graph.number_of_edges() > 0
