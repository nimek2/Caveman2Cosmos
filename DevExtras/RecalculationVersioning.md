# Modifier recalculation versioning

Implemented on performanceFinal and routeRev, 2026-11-28.

A save now records two independent facts about its stored modifiers:

* `completedRecalculationVersion`: the repair/rebuild version actually completed.
* `recalculatedAssetCheckSum`: the XML-definition checksum for which those
  modifiers were built.

The existing `m_uiSavegameAssetCheckSum` continues to identify the definitions
of the build which wrote the save. It no longer acknowledges a recalculation.
A normal save writes the completed metadata unchanged, including after No or
closing the popup. The next load therefore still offers any pending rebuild.

## When a rebuild is requested

`CvInitCore::checkVersions()` offers the existing popup when either the completed
repair version differs from `ModifierRecalculation::CURRENT_VERSION`, or the
applied definition checksum differs from the current definition checksum.
Existing active/living/human player eligibility and multiplayer message dispatch
remain unchanged. No full rebuild runs automatically during load or save.

Version 1 covers the preceding food, free-grant, building dependency and yield
repairs. Legacy saves have completed version 0, even if XML is unchanged: their
first successful rebuild performs the one-time repair. New games start current.
Changing XML still requests a rebuild. Ordinary DLL/AI/pathfinding/cache/threading,
compiler, LTO or PGO changes do not increment the repair version.

Maintainers: increment `CURRENT_VERSION` in `Sources/ModifierRecalculationState.h`
only when an existing world's stored modifiers need rebuilding or a persistent
repair must be applied. Do not tie this value to commit IDs, build dates or the
DLL binary hash. Each gameplay branch maintains its own compatible lineage;
this marker does not make performanceFinal saves compatible with routeRev.

## Completion and persistence

Beginning even a manual rebuild invalidates its completed version. Completion
is published only at the end of `CvGame::recalculateModifiers()`, after native
restoration, the Python restoration hook and final cache work, and only when
building dependencies converge and the Python hook succeeds. Interruption,
exceptions, dependency cycles or hook failure leave the repair pending.

Metadata is per `CvInitCore` object and is copied with game setup. New members
are appended to preserve offsets of existing setup fields accessed by the EXE.
Both serialized fields are appended immediately before the InitCore object end:
older sequential tagged readers can consume their known fields and skip this
suffix, while new readers retain defaults for legacy saves without the fields.
Loading and rewriting with an older DLL that drops the fields loses the marker;
a subsequent new DLL then conservatively offers the one-time repair again.

performanceFinal now writes all new ordinary, quick and automatic saves in
Max Compatibility/tagged format. This is necessary to persist optional metadata
without extending the old positional layout. Existing positional saves can
still be read and are upgraded on their next save. routeRev already uses tagged
packed writes; its packed format selection and legacy readers are unchanged.
No XML assets or player saves were edited.

## Internal validation

Verified compiler: Clang 23.1.6. Native tests compile extracted production
functions with the host runtime; these are not full game-DLL or engine tests.

| Branch | Suites | Result |
| --- | --- | --- |
| performanceFinal | Version metadata, food, free grants/dependencies, vicinity, final yields | 5/5 PASS |
| routeRev | Same five, route resource propagation, packed-save regression | 7/7 PASS |

`Test/RecalculationVersionRegression.py` executes actual metadata read/write,
popup eligibility, popup Yes/No/close dispatch and completion code against a
sequential tagged-record fixture. It checks legacy tagged/positional input,
32 repeated No/save/reload cycles, 32 XML-mismatch save/reload cycles, successful
acknowledgement, 32 performance-only reloads, native/Python failure, interrupted
manual rebuilding, version mismatch, independent setup objects and the suffix
layout. Source checks cover shared writer selection, reset/copy, new-game
initialization and acknowledgement after final restoration.

After the final suffix-layout change, the version suite passed again on both
branches and the routeRev packed-save suite passed again. Earlier unchanged
food/building/vicinity/yield/resource suites remained passing.

Raw results are retained in each worktree at
`Build/NativeAIRegression/RecalculationVersionResults.txt`.
No game was launched and no player save was loaded or modified.


## Native engine follow-up on performanceFinal (2026-11-28)

After the internal-only validation, the user authorized a game test. Three
cold launches of a copied compatible Sunlight save (382 cities, T3622) passed:
No -> ordinary save -> load still offers repair; Yes -> full native repair ->
ordinary save -> cold load records completed version 1 without a recalculation
requirement or popup. The test uses the actual native popup handler and normal
engine save/load, with private automation and read-only audit bindings.

All 300 excess building counts across 206 cities were repaired. All 382 city
counts match their owned sets after repair and reload. Stored food and both
RNG seeds are preserved, no turn advances, and all five recorded repaired/
reloaded economic-state snapshots are byte-identical. The original save and
live DLL are unchanged; private runtime files were restored.

Evidence in the shared workspace: `Build/RecalcVersion_2026-11-28/Report.md`,
`results.json`, `attempt02`, and the exact build/source records under `native`.
This engine validation applies only to performanceFinal. routeRev retains its
internal validation; no performanceFinal save was loaded there. Returning the
new save to an original C2C DLL/assets combination was not tested.
