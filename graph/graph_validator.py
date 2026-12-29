"""Reusable validation checks for the downloaded road-network graph.

The functions in this module inspect an OSMnx/networkx MultiDiGraph and
report problems without ever modifying the graph. Critical errors describe
conditions that would break Phase 3 graph construction or routing (empty
graph, missing coordinates, unusable edge lengths). Warnings describe data
quality issues the pipeline can tolerate (missing optional attributes).
"""

import math
from typing import Dict, List, Tuple

# Latitude/longitude ranges that every coordinate must satisfy.
LAT_RANGE = (-90.0, 90.0)
LNG_RANGE = (-180.0, 180.0)


def _is_finite_number(value) -> bool:
    """Return True when value is an int/float and finite."""
    return isinstance(value, (int, float)) and math.isfinite(float(value))


def validate_not_empty(graph) -> List[str]:
    """Return critical messages when the graph has no nodes or no edges."""
    critical: List[str] = []
    if graph is None:
        return ["Graph object is None."]
    if graph.number_of_nodes() == 0:
        critical.append("Graph has no nodes.")
    if graph.number_of_edges() == 0:
        critical.append("Graph has no edges.")
    return critical


def validate_node_coordinates(graph) -> Tuple[List[str], List[str]]:
    """Check node lat/lng presence and validity.

    Returns (critical, warnings): missing or out-of-range coordinates are
    critical because Phase 3 stores coordinates for every node.
    """
    critical: List[str] = []
    warnings: List[str] = []
    missing = 0
    invalid = 0
    for _, data in graph.nodes(data=True):
        lat = data.get("y")
        lng = data.get("x")
        if lat is None or lng is None:
            missing += 1
            continue
        if not _is_finite_number(lat) or not _is_finite_number(lng):
            invalid += 1
            continue
        if not (LAT_RANGE[0] <= float(lat) <= LAT_RANGE[1]):
            invalid += 1
            continue
        if not (LNG_RANGE[0] <= float(lng) <= LNG_RANGE[1]):
            invalid += 1
    if missing:
        critical.append(f"{missing} node(s) missing latitude/longitude.")
    if invalid:
        critical.append(f"{invalid} node(s) have invalid latitude/longitude.")
    return critical, warnings


def validate_edge_lengths(graph) -> Tuple[List[str], List[str]]:
    """Check every edge for usable length data.

    Missing, negative, or non-finite lengths are critical because road
    distance in meters is the routing cost for both algorithms.
    """
    critical: List[str] = []
    warnings: List[str] = []
    missing = 0
    negative = 0
    nonfinite = 0
    for _, _, _, data in graph.edges(keys=True, data=True):
        length = data.get("length")
        if length is None:
            missing += 1
            continue
        if not _is_finite_number(length):
            nonfinite += 1
            continue
        if float(length) < 0:
            negative += 1
    if missing:
        critical.append(f"{missing} edge(s) missing a length attribute.")
    if negative:
        critical.append(f"{negative} edge(s) have negative length.")
    if nonfinite:
        critical.append(f"{nonfinite} edge(s) have non-finite length.")
    return critical, warnings


def validate_direction(graph) -> List[str]:
    """Confirm the graph preserves directed one-way road semantics."""
    critical: List[str] = []
    if not graph.is_directed():
        critical.append("Graph is not directed; one-way restrictions lost.")
    if not graph.is_multigraph():
        critical.append(
            "Graph is not a multigraph; parallel road edges may have been lost."
        )
    return critical


def validate_edge_attributes(graph) -> Tuple[List[str], List[str]]:
    """Check optional but rendering-relevant road attributes."""
    critical: List[str] = []
    warnings: List[str] = []
    missing_highway = 0
    missing_osmid = 0
    for _, _, _, data in graph.edges(keys=True, data=True):
        if data.get("highway") is None:
            missing_highway += 1
        if data.get("osmid") is None:
            missing_osmid += 1
    if missing_highway:
        warnings.append(f"{missing_highway} edge(s) missing highway type.")
    if missing_osmid:
        warnings.append(f"{missing_osmid} edge(s) missing OSM identifier.")
    return critical, warnings


def validate_graph(graph) -> Dict[str, List[str]]:
    """Run every check and return {'critical': [...], 'warnings': [...]}."""
    critical: List[str] = []
    warnings: List[str] = []

    critical.extend(validate_not_empty(graph))
    if critical:
        # An empty or missing graph cannot be inspected further.
        return {"critical": critical, "warnings": warnings}

    node_critical, node_warnings = validate_node_coordinates(graph)
    length_critical, length_warnings = validate_edge_lengths(graph)
    attr_critical, attr_warnings = validate_edge_attributes(graph)

    critical.extend(node_critical)
    critical.extend(length_critical)
    critical.extend(validate_direction(graph))
    critical.extend(attr_critical)
    warnings.extend(node_warnings)
    warnings.extend(length_warnings)
    warnings.extend(attr_warnings)
    return {"critical": critical, "warnings": warnings}


def format_report(report: Dict[str, List[str]]) -> str:
    """Render a validation report as readable text."""
    lines: List[str] = []
    if report["critical"]:
        lines.append(f"critical_errors: {len(report['critical'])}")
        lines.extend(f"  [CRITICAL] {message}" for message in report["critical"])
    else:
        lines.append("critical_errors: 0")
    if report["warnings"]:
        lines.append(f"warnings: {len(report['warnings'])}")
        lines.extend(f"  [WARNING] {message}" for message in report["warnings"])
    else:
        lines.append("warnings: 0")
    return "\n".join(lines) + "\n"


def validate_processed_graph(processed_graph) -> Dict[str, object]:
    """Validate an adjacency-list graph built by graph_builder.

    Checks node coverage against the original graph, neighbor existence,
    weight validity, duplicate ordered pairs, selected-edge metadata,
    directionality (no artificial or reversed edges), and coordinate
    availability. The processed graph is never modified.

    Returns a report dictionary with critical errors, warnings, node and
    processed edge counts, parallel-edge reduction count, and a status of
    'PASS' only when no critical error exists.
    """
    critical: List[str] = []
    warnings: List[str] = []

    adjacency = processed_graph.adjacency
    coordinates = processed_graph.coordinates
    original = processed_graph.original_graph

    node_count = len(adjacency)
    processed_edge_count = sum(len(entries) for entries in adjacency.values())
    parallel_reductions = (
        processed_graph.original_edge_count - processed_edge_count
    )

    if node_count == 0:
        critical.append("Processed adjacency list is empty.")
        return {
            "critical": critical,
            "warnings": warnings,
            "node_count": node_count,
            "processed_edge_count": processed_edge_count,
            "parallel_edge_reductions": parallel_reductions,
            "status": "FAIL",
        }

    if original is not None:
        original_nodes = set(original.nodes())
        missing_nodes = original_nodes - set(adjacency)
        if missing_nodes:
            critical.append(
                f"{len(missing_nodes)} original node(s) missing from the "
                "adjacency list."
            )
        extra_nodes = set(adjacency) - original_nodes
        if extra_nodes:
            critical.append(
                f"{len(extra_nodes)} adjacency node(s) are not in the "
                "original graph."
            )

    seen_pairs = set()
    for source, entries in adjacency.items():
        for entry in entries:
            destination = entry["neighbor"]
            pair = (source, destination)

            if destination not in adjacency:
                critical.append(
                    f"Neighbor {destination} of node {source} is not a node "
                    "in the adjacency list."
                )

            if pair in seen_pairs:
                critical.append(
                    f"Duplicate ordered pair {source}->{destination} in the "
                    "adjacency list."
                )
            seen_pairs.add(pair)

            weight = entry.get("weight")
            if not isinstance(weight, (int, float)) or isinstance(weight, bool):
                critical.append(f"Edge {source}->{destination} has non-numeric weight.")
            elif not math.isfinite(float(weight)):
                critical.append(f"Edge {source}->{destination} has non-finite weight.")
            elif float(weight) < 0:
                critical.append(f"Edge {source}->{destination} has negative weight.")

            key = entry.get("edge_key")
            metadata = None
            if original is not None:
                edge_data = original.get_edge_data(source, destination)
                if not edge_data:
                    critical.append(
                        f"Adjacency edge {source}->{destination} has no "
                        "original edge; an artificial or reversed edge may "
                        "have been introduced."
                    )
                else:
                    if key not in edge_data:
                        critical.append(
                            f"Selected edge key {key} for {source}->"
                            f"{destination} does not exist in the original "
                            "graph."
                        )
                    else:
                        metadata = edge_data[key]
                        original_length = metadata.get("length")
                        if original_length is None or not math.isclose(
                            float(original_length), float(weight), rel_tol=1e-9
                        ):
                            critical.append(
                                f"Selected edge weight for {source}->"
                                f"{destination} does not match the original "
                                "edge length."
                            )

            if metadata is None and original is not None:
                # Directionality/metadata failure already recorded above.
                pass

    for node in adjacency:
        coords = coordinates.get(node)
        if coords is None:
            warnings.append(f"Node {node} has no stored coordinates.")
            continue
        lat, lng = coords.get("lat"), coords.get("lng")
        if (
            not isinstance(lat, (int, float))
            or not isinstance(lng, (int, float))
            or not (-90.0 <= float(lat) <= 90.0)
            or not (-180.0 <= float(lng) <= 180.0)
        ):
            critical.append(f"Node {node} has invalid stored coordinates.")

    return {
        "critical": critical,
        "warnings": warnings,
        "node_count": node_count,
        "processed_edge_count": processed_edge_count,
        "parallel_edge_reductions": parallel_reductions,
        "status": "PASS" if not critical else "FAIL",
    }


def format_processed_report(report: Dict[str, object]) -> str:
    """Render a processed-graph validation report as readable text."""
    lines = [
        f"node_count: {report['node_count']}",
        f"processed_edge_count: {report['processed_edge_count']}",
        f"parallel_edge_reductions: {report['parallel_edge_reductions']}",
    ]
    lines.append(format_report({"critical": report["critical"], "warnings": report["warnings"]}).strip())
    lines.append(f"status: {report['status']}")
    return "\n".join(lines) + "\n"
