# Live movement preview and retained path trees

## performanceFinal port

This branch carries the viewport topology/refresh changes from `682c90c18`
and the human-control gate from `480d42b62`. It has no Strategic Rivers edge
adapter, so the port preserves its existing movement rules and runs the river
edge regression only on branches that provide that adapter.

The earlier destination-cache change and RouteRev in-game validation described
below are source-branch history, not additional changes or in-game validation
of this port. The port is checked with the native viewport regression and the
existing path-queue reset regression.

## Source-branch history

## Problem

The native interface can draw a red destination circle for a tile which the
subsequent move order can reach. The player's Cleopatra session demonstrated
the disagreement; reloading could clear it. This change was tested offline only.

The GOG BtS 3.19 preview code calls its interface FAStar at EXE 0x4CF0BF and
uses a failed result to draw the red marker (0x4CF101 -> 0x4CF142 -> 0x4CFF80).
For land units it is the path result, rather than the exported direct-entry
wrappers, that selects this fallback. No executable patch is needed.

`pathDestValid` already forces the native FAStar to reset and asks
`CvSelectionGroup::generatePath` for `bReuse=false`. The new DLL path generator
does not use that argument. It can still retain its own frontier, per-plot
`bKnownInvalidNode` flags, validated edges and movement costs. `groupMatches`
keys the turn, membership, flags and specific transport revisions; it does not
cover every live visibility/occupant change. Resetting the native FAStar alone
therefore does not guarantee a fresh preview. Clicking a real movement order
can use a different group/cache identity and obtain a different answer.

## Change

For human preview queries through the current map's `getInterfacePathFinder`,
invalidate the DLL generator and its edge-cost owner before generating the
path. This honors the existing request for a fresh preview. Other finders and
AI preflight keep their existing reuse. The legacy generator is untouched.

This does not change river geometry, diagonals, ford/bridge access, enemy
entry, combat coloring, coordinates, save fields, or engine exports. A truly
blocked destination remains blocked. The invalidation is lazy: resetting the
plot-info store increments its generation and resets its allocation pool;
there is no map-wide invalidation scan. A fresh search still costs work, so
long-distance mouse previews may do more searching than previously cached
ones. No turn-time or visual performance claim is made.

## Internal verification

`Test/InterfacePathPreviewRegression.py` executes the actual destination
callback, group identity and reset functions, actual allocation pool and
plot-info store. A small search boundary supplies graph traversal; it is not
the full game A*. It checks stale negative/positive results after live changes,
the separate edge-cost cache, genuine blocked/ford edges, an enemy terminal,
nonzero world coordinates, invalid/self/immobile destinations and unchanged
non-interface/AI query behavior. Running it against the pre-change callback
fails at the newly reachable destination; the corrected callback passes.

Also passed: `NavigableRiversNative.py`, `RiverRouteReachRegression.py`, and
`PathQueueResetRegression.py`. Full translation-unit syntax validation uses
`NavigableRiversSyntax.py CvGameCoreUtils.cpp`. No game was launched, no player
saves/configuration or installed DLL were changed, and no game DLL was built.

The native EXE inspection and logs are retained in the task workspace's
`work/path-preview505` directory. The player's exact live cache history was
not captured; offline coverage establishes the cache-lifetime defect and its
correction, not a new in-game visual verification.

## Rolling viewport topology and invalidation (2026-11-25)

The EXE interface finder receives renderer-slot coordinates. Initializing it
with the canonical map dimensions and wrap flags disconnects valid edges at
rolling seams such as X=39/0 or Y=25/0 on the current 40x26 viewport. The DLL
can find a canonical path while its EXE drawing adapter rejects that edge.

`CvViewport::setupInterfacePathFinder` now initializes only the interface
finder with the viewport dimensions, wrapping and a matching slot-coordinate
heuristic. Initial map setup and full viewport/transform switches use it;
the canonical/AI finders retain their own configuration. `pathValid` rejects
NULL plots before river checks and requires canonical adjacency for interface
edges, so wrapping the renderer grid cannot connect opposite, distant ends
of the resident window.

Rolling slot replacement immediately resets the interface finder. Cursor and
highlight refresh are deferred until the viewport action has settled and
selection is allowed. Multiple pending resets share one refresh; idle updates
do not redraw or clear the AI path cache. The existing fresh-DLL-tree policy
in `pathDestValid` remains in place.

Cursor/highlight refresh also requires an active human turn, with neither End
Turn, autoplay nor autorun in progress. A request stays pending while AI is in
control and is consumed once human interaction resumes. This check runs only
for pending viewport updates; it adds no work to canonical AI path queries.

`Test/ViewportPathPreviewRegression.py` executes the production coordinate
conversions, edge callback, heuristic and setup/reset/refresh methods. Its
eight-neighbour search is an offline boundary model, not the EXE FAStar. It
covers both directions of X/Y/diagonal seams, artificial resident boundaries,
NULL nodes before river access, open/closed river edges, clipped/full maps,
real world wrapping, resize/reconfiguration, slot reuse and delayed/coalesced
refresh. It also verifies no redraw or reset for AI, inactive human turns,
End Turn, autoplay, autorun or an absent active player, followed by one queued
refresh when human control resumes. Setting `C2C_VIEWPORT_PATH_WORLD_GRID=1` restores the old world-sized
topology as a negative control and fails at the valid X seam.

Validation uses Clang 23.1.6. The existing destination/cache regression,
path-queue reset regression and river-route reach regression also pass.
The isolated x86 DLL build uses RouteRev's committed source snapshot plus
only this fix, compatible legacy CRT/STL inputs, Full LTO and CS-PGO. Local
test artifacts and the private-game harness are retained in the shared
checkout's `Build/ViewportPathDiagnosis_2026-11-25` directory.

The private-game check executes the actual BtS EXE FAStar through a test-only
bridge in the staged DLL. All seven checks pass: X, Y and diagonal slot seams,
a genuinely blocked destination, reopening the same destination, the same
selected unit after rolling replacement, and the same canonical edge after a
forced full recenter. The latter changes its slots from (39,25)/(0,0) to
(20,13)/(21,14). Observers record immediate native invalidation followed by
settled, coalesced cursor refresh. The final run has an empty Python error log;
its callbacks and standard-library imports were checked with real Python 2.4.
The original player save remains byte-identical, and the private process was
closed. No cursor-pixel/visual claim or performance comparison is made by this
scripted test. The bridge and file observers are absent from production code.
