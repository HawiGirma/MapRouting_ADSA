# System Architecture

## Component overview

```
Frontend (HTML5 / CSS3 / JavaScript / Leaflet.js)
        |
        | HTTP requests / JSON
        v
Flask REST API (app.py)
        |
        v
Routing Service (services/routing_service.py)
        |
        +--> Dijkstra Algorithm (algorithms/dijkstra.py)
        |
        +--> A* Algorithm (algorithms/astar.py, algorithms/heuristic.py)
        |
        v
Graph Data Structure (graph/ package, weighted directed adjacency list)
        |
        v
Addis Ababa Road Network (data/processed/, GraphML)
        |
        v
OpenStreetMap / OSMnx (scripts/download_network.py)
```

## Module responsibilities

| Module | Responsibility |
|---|---|
| `app.py` | Flask entry point; HTTP layer only, no routing logic. |
| `algorithms/` | Independent Dijkstra and A* implementations plus the Haversine heuristic. |
| `graph/` | GraphML loading, adjacency-list construction, nearest-node lookup, validation. |
| `services/` | Routing orchestration and Dijkstra/A* comparison metrics. |
| `scripts/` | One-off data acquisition and network inspection utilities. |
| `static/`, `templates/` | Leaflet map UI, styling, and client-side routing logic. |
| `tests/` | Algorithm, graph, and API test suites run with pytest. |

## Key design decisions

1. **Adjacency list representation.** Road networks are sparse: each node has a small, bounded number of neighbors, so an adjacency matrix would waste O(V^2) memory. The adjacency list stores the graph in O(V + E) and lets both algorithms scan only existing edges.
2. **Edge weights in meters.** Road segment length is used as the cost, which makes the Haversine heuristic admissible for A*: a straight-line geographic distance can never exceed the road distance between the same pair of nodes.
3. **Directed graph.** One-way streets are preserved by keeping only the traversal directions that actually exist in the OSM data.
4. **Manual algorithm implementations.** Dijkstra and A* are implemented from scratch with `heapq`; NetworkX is used only for graph inspection and independent correctness checks.
5. **Preserved geometry.** Original edge geometries are retained so routes are drawn along real roads, not straight lines.

## Phase 2 – Geographic Dataset Acquisition

**Source and tooling.** Road data comes from OpenStreetMap and is extracted with
OSMnx 2.2.0. The download script geocodes AASTU (bounded Nominatim request with
a 20-second timeout), then queries drivable roads inside a configurable radius
around the campus. The radius is set by `OSM_RADIUS_METERS` (default 4,000 m)
and the extraction uses `network_type="drive"`, `simplify=True`, and
`retain_all=True` so disconnected components survive for inspection. A
bounding-box radius (`dist_type="bbox"`) is used deliberately: the network-
buffered variant would require the optional scikit-learn dependency for
unprojected nearest-node searches.

**Study area and radius.** Geocoded center: latitude 8.8882405, longitude
38.8092022. Radius: 4,000 meters around that point.

**Why the graph is directed.** One-way streets only carry meaning in a directed
graph. Converting to undirected would fabricate two-way traversability on
one-way roads and could produce illegal routes, so directionality is preserved
end to end.

**Why road distance is the edge weight.** Both algorithms minimize total
travel distance in meters, and OSMnx's `length` attribute stores exactly that
per segment. Meters as cost also keeps the Haversine heuristic admissible for
A*, because a straight-line geographic distance can never exceed the road
distance between the same endpoints.

**Why the original MultiDiGraph is preserved.** OSMnx returns a MultiDiGraph
in which the same ordered node pair can carry several parallel edges, for
example dual carriageways or separate service roads. The GraphML under
`data/raw/addis_ababa_roads.graphml` keeps every parallel edge with its key,
length, highway type, and geometry. Parallel edges are not removed or merged at
acquisition time. Phase 3 will handle them when building the adjacency list:
for each ordered pair, the minimum-length edge is chosen as the routing edge
while its key and geometry are retained so the selected road can still be drawn
exactly. Doing this later keeps the raw dataset lossless.

**Actual download results.** Graph type MultiDiGraph, directed and multigraph
both true, 5,255 nodes, 14,547 edges, saved as GraphML at
`data/raw/addis_ababa_roads.graphml`.

**Dataset limitations.** Coverage is a 4 km-radius box around the campus, so
routes cannot extend city-wide without enlarging the radius; OSM coverage in
the area is uneven, which can leave weakly or strongly disconnected components;
edge lengths are geometric approximations from OSM ways rather than surveyed
distances; turn restrictions and traffic conditions are not modeled because
costs are pure road distance.

**Inspection statistics.** The completed inspection run reports: 12 weakly
connected components, 25 strongly connected components, a largest weakly
connected component of 5,225 nodes, all 14,547 edges carrying valid lengths,
edge lengths from 1.766 m to 2,136.531 m with an average of 84.282 m, and a
bounding box of latitude 8.8522801–8.9241693 and longitude
38.7727925–38.8456115, with zero critical validation errors and zero warnings.

## Phase 3 — Graph Construction and Data Processing

**Original graph structure.** The loader (`graph/graph_loader.py`) reads
`data/raw/addis_ababa_roads.graphml` with OSMnx, refuses to simplify or alter
it, and enforces that the loaded object is a directed multigraph with at least
one node, raising clear errors otherwise.

**Why a directed MultiDiGraph is kept.** Direction encodes one-way streets;
multi-edges encode parallel roads between the same ordered node pair. Both
properties must survive into routing, and the original graph also remains the
authoritative store for edge attributes and Shapely geometries used later for
map rendering.

**Why an adjacency list is used for routing.** The network is sparse: 5,255
nodes and 14,547 original edges mean each node touches only a handful of
neighbors on average. An adjacency matrix would need O(V^2) ≈ 27.6 million
mostly-empty cells, while the adjacency list stores exactly the existing
edges in O(V + E) and lets Dijkstra and A* scan only real outgoing edges.

**Parallel-edge handling.** `graph/graph_builder.py` walks every original edge
exactly once, validates its length (present, numeric, finite, non-negative;
otherwise the build fails loudly instead of substituting a value), and keeps
for each ordered node pair the minimum-length parallel edge together with its
original edge key. Non-selected parallel edges stay untouched in the original
graph. The reduction count is reported as original edges minus selected
directed adjacency edges.

**One-way preservation.** An adjacency entry `(u, v)` is created only when a
directed edge `u -> v` exists in the original graph; reverse edges are never
synthesized. Validation re-checks every adjacency pair against the original
edge set.

**Node and coordinate storage.** All 5,255 original nodes appear as adjacency
keys, including isolated nodes and nodes outside the largest connected
component. Coordinates are stored per node as `{lat, lng}` from the OSMnx `y`
and `x` attributes; nodes lacking usable coordinates are recorded in a
missing-coordinates list rather than dropped, and surface as validation
warnings.

**Geometry retrieval.** The processed graph stores selected edge keys per
ordered pair. `get_edge_attributes(u, v)` and `get_edge_geometry(u, v)` fetch
the original edge data and its Shapely geometry from the in-memory original
graph; when no geometry attribute exists the caller falls back to endpoint
coordinates during rendering. Geometries are deliberately not serialized into
the adjacency list.

**Processed-graph persistence.** `scripts/process_network.py` writes
`data/processed/processed_graph.json` containing adjacency entries
(neighbor, weight, edge key), node coordinates, and count metadata. JSON keys
are strings, so `load_processed_snapshot` restores integer node IDs; geometry
still requires the original GraphML, which stays the single geometry source.
Runtime routing uses the in-memory build so the graph is loaded and built
once, not per request.

**Validation approach.** `graph/graph_validator.py` keeps the Phase 2 raw-graph
checks unchanged and adds `validate_processed_graph`, which verifies node
coverage against the original graph, neighbor existence, weight validity,
absence of duplicate ordered pairs, selected-key existence and length
agreement with the original edge, absence of artificial or reversed edges,
and coordinate availability and ranges. The report separates critical errors
from warnings and returns counts plus a PASS/FAIL status; critical errors are
never ignored.

**Complexity.** Adjacency construction iterates all nodes and edges once, so
O(V + E) time and O(V + E) storage; coordinates take O(V). OSMnx's
nearest-node lookup uses its own spatial index in principle, but on
unprojected graphs it depends on the optional scikit-learn dependency, which
this project avoids, so `graph/node_finder.py` uses OSMnx first and falls
back to a vectorized O(V) Haversine scan over 5,255 nodes — negligible per
request and independent of optional packages.

**Testing and dataset verification.** Four pytest suites cover basic
construction, minimum parallel-edge selection, metadata/geometry retrieval,
one-way preservation, independent reverse directions, isolated-node retention,
invalid-weight rejection, coordinate extraction, nearest-node lookup with
invalid input rejection, and validator pass/fail cases. Real-dataset
processing by `scripts/process_network.py` reports: all 5,255 original nodes
retained, 14,517 directed adjacency edges selected, 30 parallel edges
reduced to their minimum-length representatives, zero critical validation
errors, zero warnings, 5,255 nodes with valid coordinates, zero nodes missing
coordinates, and overall status PASS.

## Phase 4 — Shortest Path Algorithm Implementation

**Independence.** Dijkstra and A* are implemented from scratch in
`algorithms/dijkstra.py` and `algorithms/astar.py` on the Phase 3 adjacency
list. No NetworkX shortest-path function is used anywhere in routing;
NetworkX remains an inspection and validation tool only.

**Shared result structure and metrics.** `algorithms/path_utils.py` builds one
result dictionary shape for both algorithms and defines the metrics
identically: `visited_nodes` counts unique nodes encountered (source plus
every neighbor of an examined edge), `expanded_nodes` counts nodes whose
outgoing edges were actually scanned (the returned goal is visited but never
expanded), `examined_edges` counts inspected outgoing adjacency entries, and
`execution_time_ms` wraps only the search with `time.perf_counter()`; graph
loading, construction, endpoint validation, and weight validation stay
outside the timed section. `total_distance` is recomputed as the sum of
selected edge weights along the returned path and cross-checked against the
algorithm's settled distance, raising on any inconsistency. Unreachable
routes return `found: False`, an empty path, and a null distance while still
reporting the measured exploration counters.

**Dijkstra.** Initialization sets infinite distances, a zero-distance source,
an empty predecessor map, and a heap seeded with the source. Each pop skips
stale entries whose recorded distance beats the queued one, stops when the
destination settles, and otherwise relaxes every outgoing directed edge,
improving neighbors by pushing updated heap entries. Path reconstruction
walks predecessors from destination to source and reverses. Directed edges
only are scanned, so one-way restrictions hold.

**A*.** Evaluation uses f(n) = g(n) + h(n): g is accumulated road distance,
h is the Haversine great-circle estimate to the goal, f guides a min-heap
keyed by f with an insertion counter as a tie-breaker. The implementation is
a reopen-capable graph search: no permanently closed set exists, so a node
rediscovered with a better g-score is re-expanded, keeping correctness robust
even if heuristic assumptions were weakened. Termination occurs when the goal
is selected with its best score.

**Haversine heuristic.** `algorithms/heuristics.py` converts latitudes and
longitudes to radians, clamps the intermediate value to [0, 1], uses Earth
radius 6,371,000 m, and returns non-negative finite meters, zero for
identical nodes. Admissibility rests on the stated assumption that road edge
weights are real road lengths, which can never be shorter than the
straight-line geographic distance between the same endpoints; great-circle
distances additionally satisfy consistency. No scaling factor is applied.
Missing or invalid goal coordinates trigger a documented zero-heuristic
fallback (A* degenerates to Dijkstra behavior and stays optimal); a node with
unusable coordinates receives h = 0, which never overestimates.

**Complexity.** With an adjacency list and binary heap, Dijkstra runs in
O((V + E) log V) time — up to E relaxations and V extractions, each heap
operation costing O(log V) — and uses O(V) auxiliary space for distances,
predecessors, visited membership, and the heap, beyond the O(V + E) graph
already in memory. For A* with the consistent Haversine heuristic under the
road-length assumption, the graph-search implementation expands each node at
most once, giving the same O((V + E) log V) upper bound, and the heuristic
costs O(1) per evaluation; if reopening were needed under a weaker heuristic,
repeated expansions would have to be accounted for separately. These bounds
are worst-case statements. The heuristic's practical contribution is to steer
exploration toward the goal so A* typically expands a smaller subgraph than
Dijkstra's uniform-cost sweep; this is not guaranteed, and actual performance
depends on endpoint geometry, route length, and network structure. Measured
behavior belongs to the Phase 5 experiments, not to theory.

| Feature | Dijkstra | A* |
|---|---|---|
| Search strategy | Uniform-cost | Heuristic-guided |
| Priority | g(n) | g(n) + h(n) |
| Heuristic | No | Haversine, meters |
| Priority queue | Min-heap (`heapq`) | Min-heap (`heapq`) |
| Shortest-path guarantee | Yes, non-negative weights | Yes, admissible heuristic with correct implementation |
| Search direction | Cost-based outward sweep | Goal-directed |
| Practical explored nodes | Measured in Phase 5 | Measured in Phase 5 |

**Testing.** `tests/test_dijkstra.py`, `tests/test_astar.py`,
`tests/test_heuristics.py`, and `tests/test_routing_consistency.py`, supported
by `tests/graph_factory.py`, cover basic and alternative-route optimality,
direct-versus-detour selection, distance sums, source-equals-destination,
unreachable destinations, invalid endpoints, one-way restrictions, processed
parallel-edge minima, stale heap entries, node reopening, zero-weight edges,
missing and invalid coordinates with fallback modes, heuristic units and
latitude/longitude interpretation, and cross-algorithm distance agreement on
parametrized graphs including equal-cost alternatives and disconnected
inputs. Real-dataset verification runs through `scripts/test_routing.py`,
which writes `data/processed/phase4_routing_verification.txt`; its measured
route distances, times, and exploration counts are recorded from that file
rather than asserted in advance.

## Phase 5 — Performance Analysis and Experimental Comparison

**Objective and research question.** The experiment asks how effectively A*
improves search efficiency relative to Dijkstra for shortest driving routes
on the AASTU road network, measured by execution time, expanded nodes,
visited nodes, and examined edges, with correctness enforced before any
performance interpretation.

**Dataset.** Every run uses the single verified dataset: the original
5,255-node, 14,547-edge MultiDiGraph and its 5,255-node, 14,517-edge
processed adjacency-list view. The graph is loaded and built once per
benchmark execution and shared by both algorithms; nothing is reloaded or
rebuilt between runs.

**Route selection.** `scripts/select_benchmark_routes.py` chooses pairs
deterministically: the source is the node nearest the geocoded AASTU center,
and six destinations are the nodes nearest fixed bearing-and-distance targets
(0.6 km to 2.8 km) spanning different areas of the dataset, including one
reversed-direction pair for a larger search area. Every pair is accepted only
after the existing Dijkstra implementation confirms a directed route and
reports its distance; weak connectivity is never treated as sufficient.
Pairs, coordinates, and verified distances are persisted in
`data/processed/benchmark_routes.json` and frozen for the experiment.

**Benchmark protocol.** `scripts/benchmark_algorithms.py` runs two discarded
warm-up executions per algorithm per route, then ten measured repetitions per
algorithm per route. Algorithm order alternates between repetitions
(Dijkstra first on odd repetitions, A* first on even repetitions) to reduce
ordering bias. Timing wraps only the algorithm call in
`time.perf_counter()`; loading, construction, route selection, validation,
plotting, and file writing stay outside the timed region. Every measured run
is validated for found-flag, endpoint correctness, directed-path validity,
and distance equivalence against the route's verified distance before its
timing is accepted; a route failing the pre-run correctness gate is recorded
as invalid and measured no further, never silently patched. After all timing
runs, an optional separate `tracemalloc` pass records Python-traced peak
memory per algorithm so instrumentation overhead cannot contaminate timings;
this figure is explicitly labeled Python-traced memory, not process RAM.

**Statistics.** `services/benchmark_analysis.py` computes per-route mean,
median, sample standard deviation, minimum, and maximum execution times, mean
expanded/visited/examined counts, route distances, time-improvement
percentage, expanded-node and examined-edge reduction percentages, and the
speedup ratio, all with safe zero-denominator handling. Overall aggregation
gives each route equal weight: per-route medians are computed first, the
headline time figure is the mean of those per-route medians (median of
medians also reported), and node/edge figures are means of per-route counts.
Raw runs are never pooled across routes without this weighting statement.

**Outputs.** Raw per-run observations are stored in
`data/processed/benchmark_results.csv`; route-level aggregates in
`benchmark_summary.csv`; the overall comparison in `benchmark_overall.json`;
environment and configuration metadata in `benchmark_metadata.json`; and six
Matplotlib charts at roughly 300 dpi under `docs/figures/` (median execution
time, expanded nodes, examined edges, route-distance consistency,
execution-time distribution, and percentage improvements).
`scripts/generate_benchmark_charts.py` reads only these measured CSV files,
so no chart can contain invented values.

**Validity and limitations.** Measurements come from one machine and Python
interpreter, so wall-clock times are environment-dependent; run-to-run
variance is addressed through repetitions and medians but not eliminated;
the route count is six pairs on a 4 km-radius extract, limiting
generalization; OSM edge lengths are geometric approximations; the Haversine
heuristic assumes road lengths never undercut straight-line distances; and
the interpreter's constant overhead can dominate short searches, which can
make A* slower in wall-clock terms despite expanding far fewer nodes. The
experimental findings, tables, and interpretation are recorded in
`docs/phase5_performance_report.md` from the generated artifacts rather than
from expectation.

**Phase 5 completion record.** The executed benchmark processed all six
verified route pairs with 60 successful measured runs per algorithm, zero
invalid routes, and equivalent optimal distances on every pair, with the
project test suite reporting 91 passed and 0 failed. Overall, A* reduced mean
expanded nodes by 74.53% and mean examined edges by 74.10% relative to
Dijkstra, while its mean per-route median execution time was approximately
0.286% slower (speedup ratio 0.997). Raw observations, route summaries, the
overall comparison, environment metadata, and six measured-data charts are
persisted under `data/processed/` and `docs/figures/`, and the full academic
report is `docs/phase5_performance_report.md`. The recorded finding is that A*
is markedly more selective in exploration but that this experiment does not
demonstrate an overall runtime advantage for A*.
