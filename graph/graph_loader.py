"""Loader for the original OSMnx road-network GraphML.

Loads `data/raw/addis_ababa_roads.graphml` without simplifying or otherwise
modifying the stored directed MultiDiGraph, and fails with clear errors when
the file is missing or does not have the expected graph semantics.
"""

from pathlib import Path
from typing import Any, Optional

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_GRAPHML_PATH = PROJECT_ROOT / "data" / "raw" / "addis_ababa_roads.graphml"


def load_road_network(path: Optional[Path] = None) -> Any:
    """Load the original road network as a NetworkX MultiDiGraph.

    Args:
        path: Optional GraphML path; defaults to the project dataset.

    Returns:
        The unmodified networkx MultiDiGraph.

    Raises:
        FileNotFoundError: If the GraphML file does not exist.
        RuntimeError: If loading fails, or the graph is not a directed
            multigraph.
    """
    graphml_path = Path(path) if path is not None else DEFAULT_GRAPHML_PATH

    if not graphml_path.exists():
        raise FileNotFoundError(
            f"Road-network GraphML not found at {graphml_path}. "
            "Run scripts/download_network.py first."
        )

    try:
        import osmnx as ox

        graph = ox.load_graphml(str(graphml_path))
    except FileNotFoundError:
        raise
    except Exception as exc:
        raise RuntimeError(
            f"Failed to load road network from {graphml_path}: {exc}"
        ) from exc

    if graph is None or graph.number_of_nodes() == 0:
        raise RuntimeError(f"Road network at {graphml_path} is empty.")

    if not graph.is_directed():
        raise RuntimeError(
            "Loaded road network is not directed; one-way road "
            "restrictions would be lost. Refusing to continue."
        )

    if not graph.is_multigraph():
        raise RuntimeError(
            "Loaded road network is not a multigraph; parallel road "
            "edges may have been lost."
        )

    return graph
