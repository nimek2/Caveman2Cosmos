# Portable AI ordering and logical path distances

Confirmed during the Codex x86/x64 comparison, 2026-11-04.
These are shared C2C corrections, independent of the OpenCiv4 adapter.

## Reachable plot traversal

`CvReachablePlotSet` formerly used default pointer hashing. VC7.1 hashes heap
addresses; the OpenCiv4 compatibility layer used an ordered pointer map. The
same 160 hunter safety candidates were visited in different orders, changing
incumbents, pruning and RNG draw counts. Address order is not a portable AI
tie-breaking rule.

`StablePlotHash` hashes coordinates with fixed unsigned 32-bit arithmetic and
orders each bucket by coordinates. Lookup remains a hash table. Distinct objects
with the same coordinates retain pointer identity; a reachable set belongs to
one map, which has only one plot object per coordinate. The x64 SDK adapter must
honor custom pointer-key traits rather than select its default pointer fallback.

`Test/OpenCiv4StablePlotHash.cpp` uses 8,192 plots with reversed allocation and
insertion order. It passes on actual VC7.1/x86 and MSVC 19.44/x64 with the same
iteration digest `D8E654A1`, and checks missing/null/duplicate-coordinate keys.
This deliberately establishes a new stable x86 baseline rather than preserving
the former heap-dependent traversal.

## Fresh logical path-distance searches

On the unchanged Codex map, `(82,39) -> (78,41)` returned 8 from the original
engine with `GeneratePath(..., bReuse=true)`, but 4 from a fresh search. The
x64 engine returned 4 in both cases. Endpoints, node distances and known costs
were recorded. All 6,656 loaded plots and the other initial state rows match
between engines; the four-step route traverses passable land in the same area.

This changes a real decision: the city-closeness cutoff is 7. Distance 8 excludes
player 13 from player 15's paranoia calculation; distance 4 includes it. The
score becomes 446 rather than 280 and crosses Alert 2's threshold of 400, raising
floating-defender demand. The guard then stays instead of accepting a contract
and attacking an adjacent enemy, which changes subsequent RNG draws.

`CvMap::calculatePathDistance` now requests a fresh search. It uses the same
existing destination/edge/cost callbacks, wrap rules and invalid-plot argument.
Unit movement path generation is unchanged. The cost is foregoing the EXE's
search reuse for these logical distance queries; do not infer a speed benefit.

The focused witness retained the old return value while additionally testing a
fresh query. That extra query can change the pathfinder cache, so witness runs
are diagnostic evidence, not final campaign controls.

## Evidence and reproduction

### Blockage path and diplomatic border

The first corrected 100-turn pair matches captured states through 627–654 but
diverges at 655. Target-city witnesses agree in all 19 records at 651–655;
the cache is empty on the key calls. The different direct-attack mission comes
through the blockage solver, which still reused the EXE step search. Like
logical distance queries, it now requests a fresh route.

The same routine also read `FAStarNode::m_pPrev` as the previous path tile when
considering a new war. `FAStarNode.h` defines it as an open/closed-list link:
it may refer to an unrelated search node or be null. Walk the route through
`m_pParent` and retain the node just visited, toward the destination. The
diplomacy gate must inspect that forward successor of the reachable tile,
which may be the neutral blocker beside the source. Inspecting the parent
toward the source would miss that case. Neither change modifies unit movement
path generation.

`Test/OpenCiv4Blockage.cpp` executes the actual production routine extracted
from `CvUnitAI.cpp` by the port's CMake target `OpenCiv4Blockage`. Its fixture is
owned source -> neutral blocker -> enemy destination, with null or unrelated
open/closed-list links. It checks transfer of the existing war plan to the real
blocker, no plan for an unrelated node, disabled/forbidden declarations, failed
logical searches and unchanged direct attack when the border is open. A
parent-only intermediate correction is rejected by the neutral-neighbor case.
Paired 100-turn controls complete from port checkpoint `4bfd36a95`, with matching
captured states through 627–654. The remaining fork is not repaired by these
shared corrections: the engines return different valid shortest routes.
Passive witnesses verify node geometry and the actual attack selected. At 655,
x86's route includes an enemy at (61,25), causing an attack move to (58,31);
x64's equally short route misses that tile and falls back to (57,33). A similar
route choice at 653 changes only the direct-attack flag, leaving the same final
tile. No RNG or decision was forced. Full 100-turn parity is not established.
See `step-tie-route-comparison.json`, `witnesses/step-tie` and the full port
comparison record for the evidence and limits. Both 100-turn controls preserve
the player save, and the x64 output reloads and continues successfully.

### Growth arithmetic precision

The next five-turn comparison matched 35,005 missions/movements and 449,122
gameplay RNG draws but exposed one-point food differences. After recalculation,
city 19/16386 used growth 19% on x86 and 20% on x64. Its stored logarithm bits
were `1044034173` versus `1044034179`, producing growth thresholds 1189 and 1196.
On growth, retained food differed by one. Food yields, population consumption,
health, and wastage bits matched.

The normal VC7.1 optimizer substitutes an inexact float reciprocal for division
by 100; its native regression reproduced 20% becoming 19%. A precision guard
alone did not fix that optimization. `PortableGrowthMath` applies VC7.1's local
floating-point consistency setting, explicit float stores and double math-library
calls. On x86 it temporarily uses 53-bit x87 precision and restores the caller's
precision. The modern compiler uses a scoped precise region. This follows the
[compiler's precision and expression-order controls](https://learn.microsoft.com/en-us/cpp/build/reference/fp-specify-floating-point-behavior).

City/player getters and modifier updates share the helper. The saved float field
and class layouts are unchanged. Fractional modifiers retain truncation toward
zero; no epsilon or RNG override is used. Loaded city modifiers are rebuilt by
the existing per-turn recalculation; full save recalculation remains explicit.

`Test/OpenCiv4GrowthMath.cpp` validates integer modifiers, 10.25%/-9.75%
truncation and add/remove cancellation. Its 120,000-operation digest is
`2E0D1DCF` on MSVC 19.44/x64 and on VC7.1/x86 under 24-, 53- and 64-bit precision,
including normal `/O2` plus `/GL`/LTCG. The corrected paired five-turn save test
then matched all captured state rows, actions and gameplay RNG seeds/bounds.
Food witnesses are `codex-x86-food-probe-01` / `codex-x64-food-probe-01`; fixed
controls are `codex-x86-growth-fixed-01` / `codex-x64-growth-fixed-01`.
`witnesses/growth-rounding` retains hash-verified source overrides; the old x64
DLL/PDB pair is sealed under `tested-binaries/a6582b607a00`.

All paths are relative to `Build/OpenCiv4`:

* `tests/codex-x86-safety-probe-01`, `codex-x64-safety-probe-01`: old candidate
  order, identical candidate set, different RNG pruning.
* `tests/codex-x86-path-chain-probe-01`, `codex-x64-path-chain-probe-01`: actual
  eight-step and four-step route chains.
* `tests/codex-x86-fresh-path-probe-01`, `codex-x64-fresh-path-probe-01`: reused
  versus fresh queries, full loaded map/relationship/setup snapshots.
* `fresh-path-witness-comparison.json`: 10,122 before-final-init rows and 3,465
  after-final-init rows agree; later AI states differ as traced above.
* `witnesses/path-reuse`: exact diagnostic source patch, added-file archive,
  source/binary hashes, gameplay manifest and comparison report.

Input save SHA256:
`524226e526cbb99995468edaaa49256763ceb8dd46a2f13bc1063b887f33d22e`.
Use copies; never replace player saves. Inactive large logs may be `.log.gz`;
their original hashes are retained in `compressed-test-logs.jsonl`.

Build/run commands and the completed 100-turn architecture audit are documented in
`DevExtras/OpenCiv4Port.md` and `DevExtras/OpenCiv4Comparison.md` on the x64 branch.
Historical x86 gameplay logs must remain labeled with their old source revision,
recalculation protocol and address-dependent ordering. Reverting these fixes
intentionally restores those behaviors; do not reset or overwrite saved games.
