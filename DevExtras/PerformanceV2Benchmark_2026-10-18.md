# Performance V2 benchmark and release

Source: `a32c6c0b95a6fa3230899bb2760aa8854632ea15`
Baseline: `cdfe6d817a1aaa1ddd40a87130bd740dd7ee9312`
V1: `d297a799df3c201553ade1cc05bc9671bf43f3ae`

Machine: Intel Core i7-12700H, Windows 11. Same machine as V1. No compilation during game measurements.

## Snofru (Atomic, Standard 124×200, 73 cities / 3863 units)

| Turn | Master (s) | V1 (s) | V2 (s) |
| --- | ---: | ---: | ---: |
| 744 | 49.876 | 26.560 | 26.066 |
| 745 | 75.061 | 28.299 | 24.705 |
| 746 | 50.328 | 26.767 | 22.962 |
| 747 | 70.433 | 24.791 | 24.651 |
| 748 | 83.524 | 30.328 | 28.003 |
| 749 | 65.175 | 36.663 | 28.481 |
| 750 | 65.340 | 33.055 | 29.549 |
| 751 | 85.382 | 41.744 | 32.461 |
| 752 | 82.556 | 37.704 | 42.979 |

## Large save (Information, LARGE 108×200, 125 cities / 12626 units)

| Turn | Master (s) | V1 (s) | V2 (s) |
| --- | ---: | ---: | ---: |
| 2015 | 239.448 | 104.598 | 71.872 |
| 2016 | 237.990 | 103.924 | 75.174 |
| 2017 | 252.221 | 98.337 | 66.826 |
| 2018 | 227.748 | 87.759 | 66.470 |
| 2019 | 172.230 | 97.112 | 80.094 |
| 2020 | 176.886 | 90.717 | 67.294 |

## Process memory (steady intervals)

| Run | Private mean / peak (MiB) | Working set mean / peak (MiB) |
| --- | ---: | ---: |
| Snofru V2 | 1441.97 / 1554.79 | 1440.26 / 1566.78 |
| Large V1 | 1434.57 / 1443.83 | 1418.40 / 1428.69 |
| Large V2 | 1442.92 / 1468.32 | 1429.05 / 1456.61 |

## Protocol and limitations

- Fresh V2 Snofru run: 12 callbacks; nine full intervals744–752. Fresh V1/V2 large runs:9callbacks; six full intervals2015–2020.
- Snofru Master/V1 are the original October16 forum runs. Large Master is the documented October17 run; it used additional bounded role probes. It was not rerun for this release.
- Fresh V1/V2 runs use the exact same floating-point-preserving PortTiming observer and original forum Python timing hook. Large Master had extra role probes; this is a historical end-to-end reference, not a perfectly identical instrumentation comparison.
- Full DLL recalculation, identical save hashes and starting random seeds per save; no compiler/game overlap; partial/warmup/final flush intervals omitted.
- Both Performance versions use the same XML and Python in fresh tests (the V2 initialization fix does not rebalance rules).
- Different AI decisions change later game states and workloads. One replay per variant; results are not confidence intervals or isolated function speedups.
- Original saves/inventories unchanged and installed files restored with SHA256 verification after every run.
- Memory is sampled process private bytes and working set, not virtual-address-space exhaustion or per-cache attribution; V2 is not claimed to reduce memory.
- The playable DLL is a separate uninstrumented Release compiled from the same committed V2 source. It contains no automatic play, recalculation bypass, or save blocking.
- See BENCHMARK.json for exact means, per-turn data, memory, source revisions and provenance.

## Changes in V2

- Movement costs: a flat, generation-stamped cache replaces repeated hash-table lookups.
- Pathfinding: reuse carrier-compatibility results within a read-only search; fast exact road-corridor checks with the normal pathfinder as fallback.
- City defenders: reject unsuitable targets earlier, combine repeated garrison counts, and avoid unnecessary reachability searches for nearby positions.
- Ships: prefer sensible nearby healing/refuge destinations and reject unsuitable attacks before expensive searches.
- Transports: index candidates by role, batch loading reservations, and stop searches when the best possible rendezvous score is already reached.
- Transport fixes: validate the actual revealed landing coast; skip unreachable pickup positions instead of overlooking a later legal coast.
- Aircraft: reuse interceptor candidates while comparing targets.
- Workers: search owned infrastructure candidates directly, skip losing job evaluations, and stop repeated fallback decisions when already waiting at the destination.
- Crime/disease and infiltration units: retain useful local duties and active BuildUp work instead of repeatedly considering distant moves.
- Captured animals and other outcome missions: evaluate useful actions before expanding the reachable map; reuse validated city construction paths.
- City buildings: narrower candidate lists for building effects, AutoBuild and AI construction, while retaining live requirements and replacement checks.
- Interface initialization: handle missing or malformed INI sections without aborting initialization.

## Included commits (V1 to V2)

cdcf7f841 Release: publish matched master comparison and playable performance package
f2bdba5fb Guard screen initialization against missing INI sections
411a08002 Defenders: skip reachability floods when no local attack or claim target exists
31f22dab4 Naval AI: skip empty local attack reachability searches
3e25addfb Air AI: reuse interceptor candidates during read-only target selection
19cfae7c8 Defenders: defer transport reachability until a loadable unit exists
5070638c6 Naval AI: try nearby healing refuge before the wider safety search
6a751275c Property AI: decide whether to stay before searching remote city paths
db201271f Workers: end the turn when already waiting in the fallback city
4ec6ab825 Property AI: retain controllers in cities still reporting local need
b219731ec Naval AI: prefer a nearby port when choosing where to heal
909cc7e06 AI attacks: reject ineligible targets before the reachability flood
206099b2b Property AI: keep established investigators and concealed BuildUp infiltrators at work
5898416c2 Defenders: reject wrong transport roles before capacity and reachability checks
795815820 Naval AI: port bounded refuge and retreat searches
246871e30 AI transports: port player role candidate index
3350c2a8a Defenders: port owned defensive-post candidate index
a4193cfde Workers: port owned-plot route candidate enumeration
f0c41d688 Workers: port pruning of losing city work evaluations
ae51592d8 Defenders: port lazy danger and winning position bounds
368f9b8d3 Property AI: port on-site construction for needed controllers
e50090c63 Defenders: port candidate invalidation after game-option changes
119e38221 Property AI: port retention of controllers maintaining city balance
5ca788fc2 Pathfinding: use a flat generation-stamped movement cost cache
d1e2a9ba7 Transport AI: batch loading reservations within one candidate evaluation
5c918fd7f Defenders: fuse read-only city defense counts into one traversal
a7fee5536 Naval AI: prefer reachable owned ports before broad refuge search
a67c33289 Naval AI: reject hopeless attacks before reachability expansion
f99bc8b14 Property AI: value construction before routing and remove duplicate map flood
edd4d867d Naval safety: prune losing refuge scores before bounded paths
d4cfc26a8 Transport AI: validate the revealed landing coast rather than passenger origin
1c67f8d50 Transport AI: stop evaluating ships after an unbeatable rendezvous score
e9fc1a517 Defenders: bound center guard counts and stop once the decision is fixed
69c305560 AI tests: make native fixtures runnable in the Performance worktree
8634c01a0 Pathfinding: reuse intrinsic carrier absence inside read-only plot searches
acad531a8 AI tests: cover shared danger context after carrier and worker refinements
c3cb0df79 Performance: complete generic city and worker optimization parity with routeRev
60fa5faf7 Defenders: certify short city approaches before expanding reachability
d153c5728 Naval AI: reject ineligible attack plots before movement legality
27715ba37 Construction AI: use exact city routes instead of duplicate map floods
14bbf54eb Rescue AI: validate reachable pickup coasts and defer empty searches
a32c6c0b9 Outcome AI: defer reachability until a useful legal mission exists


Playable DLL SHA256: `08cda82262f8cf458806819538b5e3bcd1dda23d7b4c800705aba26abdeddf03`.
