# Phase 5 Performance Report — Dijkstra vs A* on the AASTU Road Network

## Abstract

This report experimentally compares two independently implemented shortest-path
algorithms, Dijkstra's algorithm and A* search, on a real OpenStreetMap driving
network covering a 4 km radius around Addis Ababa Science and Technology
University. Six verified directed route pairs were benchmarked under identical
conditions: the same processed adjacency-list graph instance, the same
endpoints, two discarded warm-up executions and ten measured repetitions per
algorithm per route, alternating algorithm order between repetitions, and
timing restricted to the algorithm call itself. Across 60 successful measured
runs per algorithm, A* reduced mean expanded nodes by 74.53% and mean examined
edges by 74.10% relative to Dijkstra, while its mean per-route median execution
time was approximately 0.286% slower than Dijkstra's. Both algorithms returned
equivalent optimal route distances on every pair. The experiment therefore
demonstrates that the Haversine heuristic makes A* markedly more selective in
its exploration of the road network, but it does not demonstrate an overall
runtime advantage for A* on this dataset and machine.

## 1. Introduction and experimental objectives

Theoretical analysis establishes worst-case bounds, not expected behavior.
Dijkstra's algorithm with a binary heap runs in O((V + E) log V) time
regardless of where the destination lies, because it expands nodes in order of
increasing settled cost across the whole reachable subgraph. A* with an
admissible and consistent heuristic shares the same worst-case bound but aims
to shrink the explored subgraph by biasing expansion toward the goal. Whether
that smaller search space translates into lower wall-clock time in a Python
implementation depends on interpreter overhead, per-node heuristic
computation, cache effects, and route geometry. The main research question of
this phase is therefore empirical: how effectively does A* improve search
efficiency compared with Dijkstra when finding shortest driving routes in the
Addis Ababa road network? Secondary questions ask whether A* expands fewer
nodes, whether it consistently reduces execution time, whether both algorithms
return equally optimal routes, how route length affects performance, and
whether the difference varies across geographical areas of the dataset.

## 2. Dataset and experimental environment

The dataset is the verified Phase 2 extract `data/raw/addis_ababa_roads.graphml`:
a directed OSMnx MultiDiGraph of drivable roads around the geocoded AASTU
center (latitude 8.8882405, longitude 38.8092022) with 5,255 nodes and 14,547
original edges. The Phase 3 processed view used by both algorithms contains
5,255 nodes and 14,517 directed adjacency edges, after reducing 30 parallel
edges to their minimum-length representatives; all nodes carry valid
coordinates, and edge weights are road lengths in meters.

The benchmark environment, recorded in `data/processed/benchmark_metadata.json`,
was: Python 3.12.10 (64-bit, MSC v.1943) on Windows 10 build 19045, AMD64
architecture, processor reported as "Intel64 Family 6 Model 142 Stepping 12,
GenuineIntel". The benchmark executed on 2026-12-29 at 20:46:50 UTC with two
warm-up runs and ten measured repetitions per algorithm per route, alternating
algorithm order between repetitions. Timing used `time.perf_counter()` around
the algorithm call only; graph loading, construction, route selection,
validation, plotting, and file writing occurred outside the timed region. A
separate `tracemalloc` pass after all timing runs recorded Python-traced peak
memory, which is explicitly not total process RAM.

## 3. Benchmark methodology

Route pairs were selected deterministically by
`scripts/select_benchmark_routes.py`. The source for five routes is the graph
node nearest the AASTU center (5532653988); destinations are the nodes nearest
fixed bearing-and-distance targets spanning 0.6 km to 2.8 km, covering short,
medium, and long routes, a route with several alternative road connections,
and a route across a different area of the dataset. The sixth pair reverses
direction, routing from a node in the northeastern part of the extract back to
the center, to exercise a larger directed search area. Every pair was accepted
only after the existing Dijkstra implementation confirmed a directed route and
recorded its distance; weak connectivity was never assumed sufficient. The
verified pairs and distances are frozen in `data/processed/benchmark_routes.json`
and were reused unchanged for both algorithms.

For each pair, `scripts/benchmark_algorithms.py` executed two discarded
warm-up runs per algorithm, verified correctness (route found, correct
endpoints, valid directed-edge path, distance equivalence with the verified
route distance), and then executed ten measured repetitions per algorithm,
alternating which algorithm ran first on successive repetitions to reduce
ordering bias. Metrics follow the Phase 4 definitions identically for both
algorithms: visited nodes are unique encountered nodes, expanded nodes are nodes
whose outgoing edges were scanned, and examined edges are inspected outgoing
adjacency entries. Statistics in `services/benchmark_analysis.py` use sample
standard deviation, and overall aggregation gives each route equal weight: the
headline execution-time figure is the arithmetic mean of per-route medians,
with the median of route medians also reported; node and edge figures are
means of per-route deterministic counts. Raw observations for all 120 measured
runs are stored in `data/processed/benchmark_results.csv`.

## 4. Six-route experimental results

The selected route pairs and their measured behavior are listed below. All
values are taken from `data/processed/benchmark_summary.csv` and
`data/processed/benchmark_overall.json`; full-precision values reside in those
files.

| Route | Characteristic | Source → Destination | Distance (m) | Dijkstra median (ms) | A* median (ms) |
|---|---|---|---:|---:|---:|
| R1 | Short-distance route | 5532653988 → 5541671053 | 698.626 | 12.5874 | 12.5526 |
| R2 | Medium-distance route | 5532653988 → 14273143767 | 4,135.865 | 21.2469 | 19.9099 |
| R3 | Long-distance route | 5532653988 → 5608377014 | 3,940.172 | 19.4248 | 19.0351 |
| R4 | Several alternative connections | 5532653988 → 5565853973 | 2,589.396 | 10.3754 | 10.8712 |
| R5 | Different area of the dataset | 5532653988 → 14273180265 | 2,674.642 | 10.0571 | 9.5712 |
| R6 | Challenging reversed-direction route | 5529648808 → 5532653988 | 4,214.422 | 12.1846 | 14.1816 |

Exploration behavior per route, with execution-time dispersion alongside:

| Route | Dijkstra expanded | A* expanded | Dijkstra edges | A* edges | Dijkstra std (ms) | A* std (ms) |
|---|---:|---:|---:|---:|---:|---:|
| R1 | 96 | 23 | 302 | 73 | 2.368 | 4.760 |
| R2 | 2,237 | 513 | 6,523 | 1,486 | 4.192 | 5.732 |
| R3 | 2,019 | 545 | 5,906 | 1,739 | 4.258 | 2.711 |
| R4 | 666 | 198 | 1,937 | 554 | 0.965 | 1.518 |
| R5 | 736 | 133 | 2,160 | 393 | 1.930 | 1.016 |
| R6 | 972 | 301 | 2,591 | 785 | 3.188 | 2.464 |

Per-route percentage comparisons, computed from medians and deterministic
counts:

| Route | Time improvement (%) | Expanded-node reduction (%) | Examined-edge reduction (%) | Speedup ratio |
|---|---:|---:|---:|---:|
| R1 | +0.28 | 76.04 | 75.83 | 1.003 |
| R2 | +6.29 | 77.07 | 77.22 | 1.067 |
| R3 | +2.01 | 73.01 | 70.56 | 1.020 |
| R4 | −4.78 | 70.27 | 71.40 | 0.954 |
| R5 | +4.83 | 81.93 | 81.81 | 1.051 |
| R6 | −16.39 | 69.03 | 69.70 | 0.859 |

Correctness held throughout: 60 of 60 Dijkstra runs and 60 of 60 A* runs were
successful and validated, all route distances were equivalent within the
declared floating-point tolerance, and zero route pairs were rejected as
invalid. The unit-test suite run as part of the benchmark reported 91 passed
and 0 failed.

## 5. Statistical comparison

The overall aggregates, computed with equal weight per route, are:

| Aggregate | Dijkstra | A* |
|---|---:|---:|
| Mean per-route median execution time | 14.3127 ms | 14.3536 ms |
| Median of route medians | 12.3860 ms | 13.3671 ms |
| Mean expanded nodes | 1,121.0 | 285.5 |
| Mean visited nodes | 1,187.7 | 333.2 |
| Mean examined edges | 3,236.5 | 838.3 |
| Python-traced peak memory (mean per measured pass) | 304,271 B | 372,553 B |

Derived overall comparisons: median-based execution-time improvement of
−0.286% (a 0.286% regression for A*), mean expanded-node reduction of 74.53%,
mean examined-edge reduction of 74.10%, and a median-based speedup ratio of
0.997. The tracemalloc figures are Python-interpreter-traced allocation peaks
from the separate post-timing pass; A*'s larger peak is consistent with the
additional dictionaries and per-node heuristic computation it maintains, and
the metric must not be read as total process memory.

## 6. Graphical analysis

The six charts below are rendered directly from the benchmark CSV artifacts at
approximately 300 dpi; no chart value is derived from any source other than
the measured results.

1. Median execution time per route, Dijkstra versus A*
   (`docs/figures/execution_time_comparison.png`): the bars are close on
   every route, with A* visibly faster on R2, R3, and R5 and visibly slower on
   R4 and especially R6.
2. Expanded nodes per route
   (`docs/figures/expanded_nodes_comparison.png`): Dijkstra's bars dwarf
   A*'s on every route, including the short R1 route.
3. Examined edges per route
   (`docs/figures/examined_edges_comparison.png`): the same dominance appears
   in edge inspections, tracking the node-expansion pattern.
4. Optimal route distance consistency
   (`docs/figures/route_distance_comparison.png`): the paired distance bars
   coincide on all six routes, the graphical counterpart of the equivalence
   check that every pair passed.
5. Execution-time distribution
   (`docs/figures/execution_time_distribution.png`): the box plots of all
   valid raw timing observations overlap substantially, showing that neither
   algorithm's run-to-run distribution dominates the other's on this machine.
6. Percentage improvements per route
   (`docs/figures/performance_improvement.png`): node- and edge-reduction bars
   stay high and positive on all routes, while time-improvement bars straddle
   the zero line, including a clearly negative bar for R6.

## 7. Discussion

**Node and edge selectivity.** A* expanded fewer nodes than Dijkstra on every
one of the six route pairs, with reductions ranging from 69.03% to 81.93% and
a mean of 74.53%; examined-edge reductions ranged from 69.70% to 81.81% with a
mean of 74.10%. Because both implementations share the same adjacency list,
heap discipline, and metric definitions, this difference isolates the effect of
the Haversine heuristic: goal-directed f-values concentrate expansion along a
corridor toward the destination instead of Dijkstra's uniform-cost outward
sweep. The visited-node means (1,187.7 versus 333.2) show the same pattern one
hop earlier in the search.

**Runtime.** The selectivity gain did not convert into an overall wall-clock
advantage. A*'s mean per-route median time was 14.3536 ms against Dijkstra's
14.3127 ms, a −0.286% regression, with a median-based speedup ratio of 0.997.
Per-route time improvements were positive on four of six routes (+0.28% to
+6.29%) and negative on two (−4.78% on R4 and −16.39% on R6). This outcome is
consistent with how the two implementations spend their per-node budgets:
Dijkstra's loop performs a heap push with a plain distance key, whereas A*
computes a Haversine heuristic per improved neighbor, maintains g-score and
f-score dictionaries, and pushes tuples carrying both values. In CPython,
those constant per-node costs are large relative to the microseconds saved by
skipping nodes whose edge scans are dictionary and list iterations rather than
array operations. The R6 reversal illustrates the same effect sharply: even
though A* expanded 69.03% fewer nodes, its median time was 16.39% worse, and
its timing dispersion on R1 (std 4.760 ms versus Dijkstra's 2.368 ms) shows how
sensitive short searches are to interpreter noise.

**Optimality.** Both algorithms returned equivalent optimal distances on all
six pairs and on all repetitions; every returned path validated as a directed
edge walk with the recorded endpoints. This is the expected consequence of the
stated assumptions: non-negative road-length weights for Dijkstra, and an
admissible and consistent Haversine heuristic under the road-length assumption
for A*.

**Theoretical versus measured performance.** Theory guarantees that both
algorithms terminate with optimal routes within the O((V + E) log V) heap
bound and O(V) auxiliary space; it does not predict constant factors. The
measurements quantify those constants for one interpreter and machine: a
roughly four-fold reduction in search-space work (expanded nodes and examined
edges) coexists with parity in measured runtime, because per-node overheads,
rather than asymptotic growth, dominate at this graph size of 5,255 nodes and
14,517 directed edges. Scaling the same implementations to a much larger
network would be expected to strengthen the runtime benefit of the reduced
search space, but that extrapolation is not demonstrated by this experiment.

## 8. Limitations and threats to validity

Coverage is limited to a 4 km-radius extract around one campus, so
destination geometry, road-class mix, and directed connectivity patterns may
not represent the full Addis Ababa network. Six route pairs are enough to
reveal consistent exploration behavior but modest for time statistics; the
ten-repetition medians and reported dispersions (route standard deviations up
to roughly 5.7 ms) indicate meaningful run-to-run variance on this machine.
Wall-clock times are specific to CPython 3.12.10 on the recorded Windows
hardware and would change under PyPy, C extensions, or another machine. OSM
edge lengths are geometric approximations rather than surveyed distances, and
the Haversine heuristic assumes road lengths never undercut straight-line
distances; violations would only weaken A*'s guarantee, not Dijkstra's. The
tracemalloc figures measure Python-traced allocations, not process RAM.
Finally, alternating execution order mitigates but cannot eliminate
systematic ordering effects in a shared interpreter.

## 9. Conclusion

On the verified AASTU driving network, under a controlled and reproducible
protocol with identical graphs, endpoints, warm-ups, repetitions, and timing
discipline, A* reduced expanded nodes by 74.53% and examined edges by 74.10%
relative to Dijkstra, while being approximately 0.286% slower overall by mean
per-route median execution time. Both algorithms produced equivalent optimal
route distances on every pair. The evidence supports a precise conclusion: the
Haversine heuristic makes A* substantially more selective in exploration on
this road network, but this experiment does not demonstrate an overall runtime
advantage for A*, because interpreter-level constant costs offset the smaller
search space at this graph scale. For the routing application, both
implementations are correct and usable; A* is the stronger choice when
search-space work, memory-conscious traversal, or larger graphs dominate,
while Dijkstra remains fully competitive in measured latency on this dataset.

## References

1. E. W. Dijkstra, "A note on two problems in connexion with graphs,"
   *Numerische Mathematik*, vol. 1, pp. 269–271, 1959.
2. P. E. Hart, N. J. Nilsson, and B. Raphael, "A formal basis for the
   heuristic determination of minimum cost paths," *IEEE Transactions on
   Systems Science and Cybernetics*, vol. 4, no. 2, pp. 100–107, 1968.
3. G. Boeing, "OSMnx: New methods for acquiring, constructing, analyzing, and
   visualizing complex street networks," *Computers, Environment and Urban
   Systems*, vol. 65, pp. 126–139, 2017.
4. OpenStreetMap contributors, "OpenStreetMap map data," available at
   https://www.openstreetmap.org, accessed during the project period.
5. NetworkX development team, "NetworkX — Network Analysis in Python,"
   documentation available at https://networkx.org.
6. Python Software Foundation, "time — Time access and conversions" and
   "tracemalloc — Trace memory allocations," Python 3.12 documentation.
