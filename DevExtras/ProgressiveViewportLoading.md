# Progressive center-out rolling viewport loading

> **Historical experiment, withdrawn from production on 2026-11-29.**
> Commit `34c7b32f0999dddf41f018c30461ccb4abd88575` preserves the complete
> progressive loader, groups of three/five, black-strip reset and fixtures.
> The current production code uses the preceding synchronous incoming-strip
> rebuild path. It has no progressive queue or mandatory black-strip reset.
> The 40x26 viewport, 0.8 scrolling on both axes/diagonals, model retirement,
> selected-unit preservation, indicators and minimap fixes remain enabled.
> All measurements below describe their stated historical experimental builds,
> not the production rollback. No new in-game timing result is claimed here.

This follow-up is separate from the committed 48x27 viewport/model-cleanup fix
`29040c19f`. It keeps the same 48x27 scene and immediate removal of outgoing
models, while moving incoming terrain, river/tile art and model setup into
small main-thread jobs. Full minimap jumps retain the existing complete scene
transition; this queue changes rolling strips.

Jobs prioritize visible cells, then look-ahead cells, then background cells.
Within a horizontal strip they alternate around the camera's row:
center, one above, one below, two above, two below, and so on. Vertical strips
use the same ordering around the camera's column. Retained seam geometry waits
for its adjacent missing surfaces, so an old seam cannot consume the budget
before those surfaces are ready.

The render-frame hook shares a 4 ms soft budget across terrain completion and
unpaged model requests. Game-update/direct refresh calls receive a scoped
budget too. The default completes small groups of three (center, then either
side) and yields between groups when the budget is consumed. One native call
cannot be interrupted; completing a group can exceed the budget. The diagnostic
`C2C_ROLLING_PROGRESSIVE_BATCH=1` retains single-cell yielding for comparison.

Outgoing model teardown, slot remapping and the incoming strip's black reset
remain synchronous. Every incoming cell is marked deferred and black before
incremental loading starts, and its unit/city scene objects are explicitly hidden.
Outgoing entities are hidden before removal/destruction, and replacement handles
stay hidden. Hiding also reaches the current native scene object when the unit's
cached hidden flag was already true. Native tree tile art is cleared where needed.
`CvPlot::updateCenterUnit` now rejects deferred surfaces even with paging OFF:
otherwise a visibility refresh could reload a unit before its surface was ready.

The expensive prototype additionally rebuilt every blank texture/tile-art slot
synchronously. Diagnostics split this cost: about 200 ms of a 54-cell reset was
texture rebuilding, versus about 12-17 ms for tile art. The selected fast path
uses native black visibility and explicit model hiding; real surface/height
rebuilding remains in the queue. A held-queue Sunlight test with paging OFF
visually confirmed black/model-free incoming columns AND rows in the center of
the camera, not just the outer margin. `C2C_ROLLING_BLACK_RESET=1` (texture reset)
and `=2` (texture and all tile art) remain diagnostic alternatives; the default
is `=0` (black visibility plus required tree cleanup). Pending native queries
still export TERRAIN_NONE, no feature and no water, so neighbouring rebuilds do
not expose the real pending surface. Completion clears the placeholder before
reading real terrain, and shows its models afterwards. Gameplay fog/revelation
is not changed.

Cold surface requests remain in the existing slot flags. Recycling a slot
cancels its old request before remapping. Seam requests also store their world
coordinates and are rejected if that slot now represents another world plot.
Seams are deduplicated by slot, bounded by the viewport, and cleared on a full
transition. Background cells eventually finish with graphical paging OFF;
this queue does not evict the completed graphics of the resident viewport.

`C2C_ROLLING_PROGRESSIVE=0` selects the retained old rolling path for diagnostics;
the new path is enabled by default. It requires the existing rolling terrain
footprint machinery. No XML, save fields, CvViewport object fields or executable
ABI entries are added by this follow-up.

Internal validation uses Clang 23.1.6: `ProgressiveViewportWorkRegression.py`
tests directional ordering and bounded/recycled seam entries;
`ProgressiveViewportDrainRegression.py` executes the actual production drain
and terrain-completion bodies with a timed renderer, including visible work
budgeting, height/model completion, background eventual progress and dependent
seams. `UnpagedRollingPriorityRegression.py` retains legacy coverage and adds a
visible-work budget case for the progressive mode.
`ProgressiveViewportBlackStripRegression.py` executes the actual strip-reset
lambda on both axes, wrapped slots and batches of 1-4 rows/columns. It verifies
that every incoming cell is black/deferred and model-free, selected diagnostic
modes reset its texture/art, retained cells are untouched, and deeply unexplored
cells stay blank. The drain fixture also checks that the placeholder
flag is cleared before the real surface rebuild. `RollingModelLifecycleRegression.py`
executes the actual outgoing-unit retirement and incoming-model hiding helpers,
including replacement entities, already-hidden flags and dummy/NULL handles.
`ViewportPagingLifecycleRegression.py` also checks the center-unit callback with
deferred surfaces for paging ON/OFF.

The black/model candidate was built from the complete 48x27 build, recompiling
Unity10 (CvPlot.cpp) and Unity16 (CvViewport.cpp), reusing the other 64 verified
objects. It retains Clang 23 x86 legacy ABI, Full LTO and standard/CS-PGO inputs.
Those artifacts are under shared `Build/ProgressiveViewportModels_2026-11-28`;
the first prototype is retained in `Build/ProgressiveViewport_2026-11-28`. The W
crash correction below supersedes that candidate.

The first prototype opened Sunlight fullscreen at 3440x1440 with paging OFF. Its private
observer completed 44 pan/wait/jump stops and returned to the identical viewport,
turn T3622 and both RNG seeds; no Python errors were recorded. The native trace
contains progressive refresh events. Automation then stopped moving the camera
and left the game open for the user's visual evaluation. This is a smoke test,
not an FPS comparison or final visual acceptance. The new approach remains
uncommitted pending that evaluation. A suspicious rock-like model at the rabbit
plot after the return jump was observed and still needs visual/plot-state
verification; the smoke result does not certify that every rendering artifact
is resolved. That first prototype is superseded by the black/model-lifecycle
correction described above. Subsequent tests use the currently available
2240x1400 fullscreen mode; a rejected 3440x1440 launch is excluded. A camera
harness attempt with a fixed target beyond the current resident viewport is
also excluded; the corrected visual probe derives targets from the live edges.

The corrected fast path completed 52 camera-only stops with paging OFF, 42 with
paging ON/single-cell yielding, and 52 with paging ON/three-cell yielding. Every
completed run retained T3622 and both RNG seeds. The three-cell ON/OFF tests
paused the actual native loading queue, moved the camera onto newly admitted
columns and rows, and visually showed black terrain without old unit/city models
in the center. Removing the pause resumed terrain/model loading. No Python
errors were recorded. These checks establish the tested rendering lifecycle;
they are not an exhaustive all-art audit or an FPS benchmark.

Measured native strip-reset medians (including required tree cleanup):

| Reset path | Paging | 54 cells / two columns | 96 cells / two rows |
| --- | --- | ---: | ---: |
| Synchronous blank textures and all tile art | OFF | 215.026 ms | 383.981 ms |
| Black visibility, hidden models, required tree cleanup | OFF | 2.832 ms | 2.119 ms |
| Black visibility, hidden models, required tree cleanup | ON | 2.787 ms | 2.034 ms |

The native queue drain median/P95 was 4.641/5.879 ms for one cell with paging ON;
13.418/16.936 ms for a group of three with paging ON; 13.921/17.709 ms for a group
of three with paging OFF. These are scoped render-job durations, not total frame
times. ON/OFF terrain work is similar here; grouping three raises completion per
yield rather than reducing the underlying work per cell. The held probes add
deliberate black waiting and are not included in any end-to-end speed claim.

The OFF/diagnostic build was `d6e3c19f...`; the final build `97b79a58...` changes
the default reset selection to the tested fast path, retaining the same explicit
reset mode used in the OFF probe. Both ON comparisons used the final DLL. The
final ON/three-cell game was handed over for manual evaluation; its pause file was
removed and the observer stopped moving the camera. The user subsequently
disabled paging in that session and reported a crash while cycling units with W.
The camera-only results above did not cover this action.

## W crash after rolling viewport changes

The user crash and a fresh-load paging-OFF reproduction fault at EXE address
`00498AB6`, reading `00000024`. The native unit indicator accessor accepts a
non-NULL entity, then reads its position from either a model root or a fallback
object. Outgoing models have been released, so both position sources can be
NULL. The accessor checks the entity but omits that last position check. The
fresh OFF reproduction failed on the 29th W request, at the first full jump
after exhausting local groups. Thus a live paging toggle is not required.

Leaving living units with NULL entity handles was tested and rejected: another
EXE reader unconditionally accesses entity flags at `entity+0x1c`, causing a
different crash (`005047CA`). Hidden non-NULL replacement handles remain
necessary; their presence does not keep the old 3D scene model alive.

The correction keeps those handles and installs a small x86 NULL-position guard
in the native indicator accessor. It verifies a unique 40-byte instruction
fingerprint plus the original epilogue in executable sections. The 18-byte
trampoline follows the existing return path when no position exists and executes
the original instructions otherwise. Only process memory is patched; the EXE on
disk remains unchanged. The trampoline references no DLL code and lasts until
process exit. If fingerprint verification or installation fails, progressive
loading stays disabled for that executable.

Before selecting a unit, `prepareUnitSelection` also completes its one pending
terrain slot and prepares its group models. Other pending slots stay black and
queued. Selection during a rolling graphics callback is deferred, and the W
round does not consume a candidate during that reentry. No class fields or
virtual ABI entries were added.

The new candidate recompiles Unity6, Unity8, Unity10 and Unity16 against the
complete 48x27 native base, reusing 62 objects. Unrelated dirty recalculation
edits are excluded from the build. Artifacts, exact source hashes, rejected
variants and native fault observations are retained in shared
`Build/ViewportWCrash_2026-11-28`. Tested DLL SHA-256:
`4af7d6a6771f4f4341cfbeb41b378e9da1dfccb832ea278202cfa566ae2590e0`.

| Sunlight scenario | Camera stops | W selections | W viewport changes | Result |
| --- | ---: | ---: | ---: | --- |
| Paging OFF from load | 42 | 42 | 7 | PASS |
| Paging ON, then OFF in the same session before W | 42 | 42 | 7 | PASS |
| Paging ON throughout camera/W checks | 42 | 42 | 7 | PASS |

All three checks retained the active player's full 1,630-unit snapshot
(IDs/groups, positions, movement points, damage, activities, automation and
mission counts), turn T3622 and both RNG seeds. W exhausted local eligible
groups before leaving the viewport and did not repeat groups within the round.
No native access violation or Python error was recorded. The native guard was
confirmed installed in each run; the feature was not silently bypassed.
These are rendering/selection checks without turns, saves or recalculation,
not an FPS benchmark or an exhaustive all-art audit.

Nine internal native regressions pass, covering the exact trampoline and native
EXE signature, selection readiness, model lifecycle, W round behavior, queue
ordering/draining, strip reset and paging lifecycle. `git diff --check` passes.
The final game was initially left open fullscreen at 2240x1400. After completing the ON
check, paging was switched OFF and the unit/gameplay snapshot checked again;
the debugger was detached and automated camera/W actions stopped. Those sessions
are now closed and their overlays restored. At the user's later request, only
the independent native position guard was committed as `da67f8d53`, with its
own committed-base build and game check; see `ViewportUnitIndicatorFix.md`.
The progressive loader and selection-readiness changes remain uncommitted.
No routeRev files or forum packages were changed.

## Three versus five plots, with slower vertical scrolling

The follow-up retains three plots by default and accepts the diagnostic
`C2C_ROLLING_PROGRESSIVE_BATCH=5`. Its vertical native camera paths now use the
same 0.8 multiplier as the existing horizontal paths. Both components of a
diagonal scroll are scaled by 0.8, preserving its direction and reducing its
speed by 20%. No additional diagonal normalization was introduced.

The separate x86 scroll fixture executes the actual emitted horizontal/vertical
thunks, checks all four instruction fingerprints in the local EXE, verifies
the different native stack vectors and three FPU outputs, and tests both 0.8
and restored 1.0 scales. The native drain fixture also checks five-cell
center-out grouping and eventual completion. All nine existing viewport/
selection regressions and the separate native x86 scroll fixture pass.

Four paired-mode Sunlight runs used the same measurement DLL, input save,
48x27 viewport, 2240x1400 fullscreen, zoom and interpolated camera route with
horizontal, vertical and diagonal legs. These are native frame-update callback
intervals, not DirectX Present/FPS measurements. Loading, stationary phases
and phase transitions are excluded.

| Paging | Group | Median update ms | P95 ms | P99 ms | Updates over 50 ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| OFF | 3 | 36.90 | 51.02 | 63.30 | 5.8% |
| OFF | 5 | 45.36 | 63.73 | 75.35 | 35.1% |
| ON | 3 | 30.20 | 42.02 | 52.47 | 1.3% |
| ON | 5 | 30.64 | 51.72 | 61.22 | 6.5% |

Five plots increased P95 by 24.9% with paging OFF and 23.1% with paging ON.
It reduced the peak queued-terrain count somewhat but occupied the main
thread longer per yield. Three remains the default for smoothness. All four
checks retained the active player's 1,630-unit snapshot, turn, both RNG seeds
and zoom; final queued terrain was zero. No Python errors or crashes occurred.

Artifacts and full methodology are in shared
`Build/ViewportBatchComparison_2026-11-28/Report.md` and `results.json`.
The measurement-only native QPC probe is injected into the private build copy,
not this source tree. An initial incomplete harness trial using quantized
Python UTC timestamps is excluded; final runs use explicit native phase tags.
The tested DLL SHA-256 is
`376fcaf10e0799fdfed6ca6541d1e9a6bc9a55a05220131597b84a315afdf4ca`.
Vertical scrolling, the five-plot option and progressive loading remain
uncommitted. The independent indicator guard is the separate `da67f8d53` commit.

## Whole-strip black reset, 2026-11-29

The user reported old terrain appearing in recycled strips during fast scrolling.
The earlier default reset mode 0 only blackened visibility and retained native
textures. The experiment now resets black textures for the entire incoming row
or column synchronously, before any queued real-terrain job starts. All incoming
occupants are marked deferred and their models hidden before that reset begins;
this is a whole-strip admission barrier, not one black reset per queued plot.

The camera-visible portion additionally resets height, river graphics and tile
art. An invalid camera projection takes this full reset for the whole strip.
The remaining incoming cells receive black texture reset and required tree
cleanup. Retained viewport cells are untouched. Loading real terrain and models
then continues in the existing small center-out groups. No gameplay fog,
revelation, unit state or RNG is changed by the reset.

Mode 1 is now the default; the former diagnostic mode 0 also selects mode 1 so
old preview launch scripts cannot silently retain stale textures. Mode 2 forces
full reset across the entire strip. The stronger reset intentionally supersedes
the earlier fog-only fast path described above and can cost more at admission.
It remains an experiment, outside the published `806ed1482` player/developer ZIPs.

The actual-function strip regression reproduces the unsafe previous default and
checks both axes, wrapped strips, widths 1-4, valid/invalid camera projections,
full visible-area height/river/art clearing, no retained-slot writes, model hiding
and whole-strip blanking before loading. Queue draining/order, paging lifecycle,
model lifecycle and selection readiness regressions also pass. Current artifacts
are under `Build/ViewportBlackStrip_2026-11-29`.

At the user's subsequent request this experiment restores `RollingViewport`
Width/Size and the XML defaults to 40x26. This changes internal viewport array
sizes, so the candidate rebuilds all 66 native translation units together;
objects built with the previous 48x27 layout are not reused. The published
packages remain unchanged until this experiment is accepted and committed.

## Final 40x26 validation and commit scope

The user approved committing black strip admission and the smaller viewport.
The commit includes the required progressive queue, model/selection readiness
guards, center-out groups of three (optional five), and previously requested
0.8 scrolling on both axes/diagonals. Unrelated recalculation-versioning edits
are excluded. This document retains the historical prototype results above;
the final default is 40x26 with mandatory black textures and full reset of the
camera-visible incoming area. Existing forum ZIPs at `806ed1482` are unchanged.

All nine native regressions pass. The final x86 Clang 23.1.6 Full LTO PGO/CS-PGO
build recompiles all 66 translation units. DLL SHA256:
`4ae747609c40192cad9151305a6fd11ab627061fce464850628572f5ac9f92f9`.
An isolated-index replay verifies all 1016 native source inputs against the
staged source plus the audited compiler compatibility patch; only one explanatory
comment differs from the compiled snapshot.

| Final Sunlight test | Viewport | Camera stops | Unit snapshot | Turn / RNG |
| --- | --- | ---: | --- | --- |
| Paging OFF, fullscreen | 40x26 | 52 | 1,630 active-player units unchanged | T3622 and both seeds unchanged |
| Paging ON, fullscreen | 40x26 | 52 | 1,630 active-player units unchanged | T3622 and both seeds unchanged |

The compatible input is original C2C/performanceFinal Sunlight, SHA256
`0e452d94b1bf191f47b3ab323a14bb06af84c37e46dbff68f540a366a57d9e1c`.
Final tests run at 3440x1440 without display-mode changes. Both execute horizontal
and vertical scrolling, queued terrain drains and full minimap jumps without
turns, unit orders, saves, recalculation, crashes or Python errors. Input hashes
and all private runtime files are restored after each completed test.

With the native queue held, OFF visually verifies black incoming columns and
rows in the camera, without stale unit/city models. ON visually verifies held
black columns; its row screenshot occurred after loading resumed and is not
claimed as a held-row capture. The OFF observer waits for explicit inspection
acknowledgements before resuming. Resource icons/labels are independent overlays
and can remain visible over black terrain. The preceding accepted 48x27 OFF
check also visually verified both axes before resizing.

Two attempts are excluded: the first fullscreen start faulted at EXE 0x618f46
before the observer route (root cause unconfirmed); a 40x26 windowed route
completed its state checks but returned white captures, and an attempted
display-mode refresh then raised a native UI exception and exited. Neither
occurred in the final unchanged-mode fullscreen tests. The final runs do not
establish that arbitrary in-session resolution changes are safe.

The reset remains synchronous, so mandatory blank textures add admission cost.
For two incoming columns (52 cells), the final median scoped reset was 175.8 ms
OFF and 174.5 ms ON. For two incoming rows (80 cells), it was 250.2 ms OFF and
256.5 ms ON. These are admission costs, not frame/FPS measurements. A queued
plot is not reset black a second time: completion clears its placeholder before
rebuilding the real surface, river and tile art, then restores visibility/models.
Scoped timings and full provenance are in shared
`Build/ViewportBlackStrip_2026-11-29/results.json` and `Report.md`; they are not
an FPS benchmark. Private observers, raw saves, DLL/PDB and unrelated pending
recalculation code are not committed.

## Withdrawal: synchronous loading restored

At the user's request, the three-cell center-out loader and whole-strip black
reset are withdrawn together. Mandatory blank textures duplicated native
surface work before loading the real terrain and caused visible admission
pauses (historical scoped costs above). The experiment remains reproducible
from commit `34c7b32f0`, including its optional five-cell mode and test fixtures.
The rollback removes the loader and its progressive-only selection hook;
the existing synchronous screen-first path and ordinary graphical paging
remain. This is not a rollback of the 40x26 dimensions, minimap frame, unit
selection/indicator fixes or outgoing-model cleanup. Unrelated pending
recalculation-versioning work is excluded from the commit and release.

Ten internal regressions passed after withdrawal: entity retirement, both-axis
native scroll thunks, unpaged prioritization, paging/model lifecycle, W cycling,
selection retention, unit indicators and their native guard, camera footprint
and minimap water. No new in-game timing benchmark was run for this rollback.
