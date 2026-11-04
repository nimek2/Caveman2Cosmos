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

Build/run commands and the ongoing 100-turn architecture audit are documented in
`DevExtras/OpenCiv4Port.md` and `DevExtras/OpenCiv4Comparison.md` on the x64 branch.
Historical x86 gameplay logs must remain labeled with their old source revision,
recalculation protocol and address-dependent ordering. Reverting these fixes
intentionally restores those behaviors; do not reset or overwrite saved games.
