r"""Download the AASTU-area driving road network from OpenStreetMap.

Phase 2 script. Downloads a directed MultiDiGraph of drivable roads around
Addis Ababa Science and Technology University, validates that it is non-empty,
and saves it as GraphML under data/raw/ without modifying its structure.

Run from the project root:
    .\.venv\Scripts\python.exe scripts\download_network.py
"""

import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

DATA_DIR = PROJECT_ROOT / os.getenv("DATA_DIR", "data")
RAW_DIR = DATA_DIR / "raw"
CACHE_DIR = RAW_DIR / "cache"
OUTPUT_PATH = RAW_DIR / "addis_ababa_roads.graphml"
REPORT_PATH = RAW_DIR / "download_report.txt"

# Search location and radius. The radius is configurable so the study area
# can be enlarged or shrunk without editing the download logic.
ADDRESS = "Addis Ababa Science and Technology University, Addis Ababa, Ethiopia"
FALLBACK_POINT = (8.8972, 38.7467)  # Approximate AASTU campus coordinates.
SEARCH_RADIUS_METERS = int(os.getenv("OSM_RADIUS_METERS", "4000"))


def resolve_center():
    """Geocode AASTU with a bounded timeout, else use known coordinates."""
    if os.getenv("OSM_USE_GEOCODE", "1") != "1":
        return FALLBACK_POINT, "fallback (geocode disabled)"

    import requests

    url = "https://nominatim.openstreetmap.org/search"
    params = {"q": ADDRESS, "format": "json", "limit": 1}
    headers = {"User-Agent": "aastu-map-routing-term-project/1.0"}
    try:
        response = requests.get(url, params=params, headers=headers, timeout=20)
        response.raise_for_status()
        results = response.json()
        if results:
            lat = float(results[0]["lat"])
            lng = float(results[0]["lon"])
            return (lat, lng), "geocoded"
    except Exception as exc:
        print(f"[WARNING] Geocoding failed ({exc}); using fallback coordinates.", flush=True)
    return FALLBACK_POINT, "fallback"


def apply_network_settings():
    """Apply bounded HTTP timeouts and an optional Overpass mirror."""
    import osmnx as ox

    mirror = os.getenv("OSM_OVERPASS_URL")
    if mirror:
        ox.settings.overpass_url = mirror
    # OSMnx exposes a requests timeout in recent versions; ignore if absent.
    try:
        ox.settings.requests_timeout = int(os.getenv("OSM_REQUEST_TIMEOUT", "180"))
    except AttributeError:
        pass


def download_graph():
    """Download the driving network and return (graph, provenance text)."""
    import osmnx as ox

    point, provenance = resolve_center()
    graph = ox.graph_from_point(
        point,
        dist=SEARCH_RADIUS_METERS,
        # "bbox" queries the radius directly and avoids the optional
        # scikit-learn dependency that "network" buffering requires.
        dist_type="bbox",
        network_type="drive",
        simplify=True,
        retain_all=True,  # Keep disconnected components for later analysis.
    )
    return graph, provenance, point


def build_report(graph, provenance, point):
    """Return the human-readable download report text."""
    lines = [
        f"location: {ADDRESS}",
        f"center_provenance: {provenance}",
        f"center_lat: {point[0]}",
        f"center_lng: {point[1]}",
        f"search_radius_meters: {SEARCH_RADIUS_METERS}",
        f"graph_type: {type(graph).__name__}",
        f"directed: {graph.is_directed()}",
        f"multigraph: {graph.is_multigraph()}",
        f"nodes: {graph.number_of_nodes()}",
        f"edges: {graph.number_of_edges()}",
        f"output_file: {OUTPUT_PATH}",
    ]
    return "\n".join(lines) + "\n"


def main():
    """Download, validate, and persist the road network."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)

    import osmnx as ox

    ox.settings.cache_folder = str(CACHE_DIR)
    ox.settings.use_cache = True
    apply_network_settings()

    print(f"Downloading driving network within {SEARCH_RADIUS_METERS} m of AASTU...", flush=True)
    try:
        graph, provenance, point = download_graph()
    except Exception as exc:
        message = (
            "[ERROR] Road-network download failed.\n"
            f"Details: {exc}\n"
            "Check internet connectivity and OpenStreetMap/Overpass availability."
        )
        print(message)
        REPORT_PATH.write_text(message + "\n", encoding="utf-8")
        sys.exit(1)

    if graph.number_of_nodes() == 0 or graph.number_of_edges() == 0:
        message = "[ERROR] Downloaded graph is empty; refusing to save."
        print(message)
        REPORT_PATH.write_text(message + "\n", encoding="utf-8")
        sys.exit(1)

    ox.save_graphml(graph, filepath=str(OUTPUT_PATH))

    report = build_report(graph, provenance, point)
    REPORT_PATH.write_text(report, encoding="utf-8")
    print(report, flush=True)
    print(f"Download report written to {REPORT_PATH}", flush=True)


if __name__ == "__main__":
    main()
