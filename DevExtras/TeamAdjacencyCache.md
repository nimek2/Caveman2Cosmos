# Exact team adjacency cache

`CvTeamAI::AI_calculateAdjacentLandPlots(A, B)` counts B's land tiles touching
A's land. The reverse query can differ: one A tile touching three B tiles
means A->B = 3 and B->A = 1.

On a cache miss, `CvMap::AI_adjacentLandPlots` visits the ownership-indexed
tiles of all players belonging to A. One traversal computes both directions
for every team, including zero results. Target tiles are deduplicated by map
index; each source tile is counted once per neighboring team. Thus a later
D->A query is already answered, even when A and D do not share a border.

The transient cache is keyed by map object identity and ordered team pair.
Both endpoint revisions are stored with each result. There is no turn limit:
unchanged pairs survive across turns. Dependencies are physical ownership,
player-to-team membership and land/water state, not war, diplomacy, units,
technology or terrain elevation.

Invalidation covers:

- Land ownership changes: old/new teams on the affected map, published before
  working-city callbacks. Same-team transfers and water-only ownership changes
  retain physical land adjacency results.
- Land/water transitions: affected old/current ownership teams.
- Player team changes through `CvInitCore::setTeam`: old/new teams on every
  existing cached map.
- Map unload/reset/regeneration and explicit ownership-index rebuild: discard
  that map's results. Revision and scratch-marker overflow cannot resurrect
  stale entries.

Even a one-tile change can create/remove a border. A large-change threshold
would change AI decisions. Invalidating endpoint revisions is cheap and leaves
unrelated pairs available. A miss after a relevant change recomputes the whole
source row and column again.

The legacy `NO_TEAM` query counts neutral land outside the owned-player index;
it retains the original scan. Real-team cache queries need no full-map scan
once the existing shared ownership index has initialized. No save fields or
`CvMap` data members/layout were added.

## Diagnostics

Build with `C2C_DIPLO_COST_PROFILE` and set the environment variable of the same
name to a TSV output path. Scopes record calls, inclusive/exclusive time,
candidate visits and result checks, grouped by turn and team pair. Inclusive
times overlap. Only the initializing thread is profiled; use serial AI for
comparable complete measurements.

Also define `C2C_VERIFY_ADJACENCY_CACHE` to compare every cached read, including
hits, against the independent former full scan. Reference time is excluded
from enclosing profiler scopes, but remains in verification turn wall time.
The reference never supplies or repairs the gameplay result. Ordinary builds
compile out the diagnostic scopes and verification scans.

## Validation retained on 2026-11-28

`Test/TeamAdjacencyCacheRegression.py` compiles the actual map/cache methods
with VC 7.1. It passed 217,296 directed comparisons after 2,000 ownership,
water and team mutations on three maps, including shared teams, wrap edges,
asymmetric counts, reverse zero results, unrelated-pair retention, 200
unchanged turns, reload, counter overflow and actual AI `NO_TEAM` queries.

Sunlight, T3622-T3632, ten turns, serial AI, Fluid OFF, Clang 23.1.6 x86
Full LTO + PGO/CS-PGO:

| Counter | Before | Cached |
|---|---:|---:|
| Queries | 35,986 | 35,986 |
| Real-team full-map scans | 35,986 | 0 in ordinary builds |
| Indexed source scans | — | 1,041 |
| Cache hits | — | 34,945 (97.107%) |
| Candidate tiles visited | 497,470,464 | 287,791 |
| Component time / ten turns | 1.833646 s | 0.036655 s |

All 35,986 verification reads matched the former scan. All eleven recorded
player/RNG boundaries, three detailed snapshots, city/unit/group/mission
endpoint snapshots, city/combat events and game options matched the original
uninstrumented run. Source save and live DLL were unchanged; private game
files and settings were restored. Component timing is from diagnostic runs
with slightly different measured CPU clocks; verification wall times do not
measure ordinary-build end-to-end speedup.

Raw artifacts are retained in the shared workspace under
`Build/AdjacencyResultCache_2026-11-28`; the preceding profiler run is under
`Build/VassalCostProfile_2026-11-28`. The neutral-query compatibility guard was
checked in the final offline regression after the ten-turn game verification.
