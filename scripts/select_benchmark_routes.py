r"""Select and verify benchmark route pairs on the processed AASTU network.

Phase 5 route-selection script. The method is fully deterministic: the source
is the node nearest the AASTU center, and each candidate destination is the
node nearest a fixed offset target defined by bearing and distance from that
center, so the pair set covers short, medium, and long routes across
different areas of the dataset. Directed reachability is verified with the
existing Dijkstra implementation before any pair is accepted; weak
connectivity alone is never assumed sufficient.

Run from the project root:
    .\.venv\Scripts\python.exe -u scripts\select_benchmark_routes.py
"""

import json
import math
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from algorithms.dijkstra import dijkstra  # noqa: E402
from graph.graph_builder import build_adjacency_list  # noqa: E402
from graph.graph_loader import load_road_network  # noqa: E402
from graph.node_finder import find_nearest_node  # noqa: E402

ROUTES_PATH = PROJECT_ROOT / "data" / "processed" / "benchmark_routes.json"
SEED = 20260101  # Recorded for reproducibility; selection is deterministic.

# Deterministic destination targets around the AASTU center:
# (route_id, characteristic label, bearing degrees, distance km, reversed)
TARGETS = [
    ("R1", "short-distance route", 0.0, 0.6, False),
    ("R2", "medium-distance route", 90.0, 1.2, False),
    ("R3", "long-distance route", 200.0, 2.4, False),
    ("R4", "route with several alternative road connections", 300.0, 1.6, False),
    ("R5", "route across a different area of the dataset", 135.0, 2.0, False),
    ("R6", "challenging route with a larger search area (reversed direction)", 45.0, 2.8, True),
]

KM_PER_DEGREE_LAT = 111.32


def read_center():
    """Return the geocoded AASTU center recorded by Phase 2."""
    report = PROJECT_ROOT / "data" / "raw" / "download_report.txt"
    lat = lng = None
    for line in report.read_text(encoding="utf-8").splitlines():
        if line.startswith("center_lat:"):
            lat = float(line.split(":", 1)[1])
        elif line.startswith("center_lng:"):
            lng = float(line.split(":", 1)[1])
    if lat is None or lng is None:
        raise RuntimeError("AASTU center missing from the download report.")
    return lat, lng


def offset_point(lat, lng, bearing_deg, distance_km):
    """Return a target coordinate at a bearing/distance from the center."""
    bearing = math.radians(bearing_deg)
    dlat = (distance_km * math.cos(bearing)) / KM_PER_DEGREE_LAT
    dlng = (distance_km * math.sin(bearing)) / (
        KM_PER_DEGREE_LAT * math.cos(math.radians(lat))
    )
    return lat + dlat, lng + dlng


def main():
    """Select, verify, and persist the benchmark route pairs."""
    original = load_road_network()
    processed = build_adjacency_list(original)

    center_lat, center_lng = read_center()
    center_node, center_node_lat, center_node_lng = find_nearest_node(
        original, center_lat, center_lng
    )

    routes = []
    for route_id, label, bearing, distance_km, reversed_direction in TARGETS:
        target_lat, target_lng = offset_point(
            center_lat, center_lng, bearing, distance_km
        )
        candidate, cand_lat, cand_lng = find_nearest_node(
            original, target_lat, target_lng
        )

        if reversed_direction:
            source, destination = candidate, center_node
            source_lat, source_lng = cand_lat, cand_lng
            destination_lat, destination_lng = center_node_lat, center_node_lng
        else:
            source, destination = center_node, candidate
            source_lat, source_lng = center_node_lat, center_node_lng
            destination_lat, destination_lng = cand_lat, cand_lng

        if source == destination:
            raise RuntimeError(
                f"Route {route_id} collapsed to a single node; adjust its target."
            )

        probe = dijkstra(processed, source, destination)
        if not probe["found"]:
            raise RuntimeError(
                f"Route {route_id} has no directed path "
                f"({source} -> {destination}); adjust its target."
            )

        routes.append(
            {
                "route_id": route_id,
                "characteristic": label,
                "source": source,
                "destination": destination,
                "source_lat": source_lat,
                "source_lng": source_lng,
                "destination_lat": destination_lat,
                "destination_lng": destination_lng,
                "verified_route_distance_meters": probe["total_distance"],
            }
        )
        print(
            f"[select] {route_id} ({label}): {source} -> {destination}, "
            f"directed route of {probe['total_distance']:.2f} m",
            flush=True,
        )

    duplicates = len(routes) - len(
        {(route["source"], route["destination"]) for route in routes}
    )
    if duplicates:
        raise RuntimeError("Duplicate route pairs were selected; aborting.")

    payload = {
        "selection_seed": SEED,
        "center": {"lat": center_lat, "lng": center_lng, "node": center_node},
        "route_count": len(routes),
        "routes": routes,
    }
    ROUTES_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"[select] {len(routes)} verified route pairs saved to {ROUTES_PATH}", flush=True)


if __name__ == "__main__":
    main()
